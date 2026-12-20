/* 中文模块说明：记录高速录像控制、VPU回复及原厂SD扇区写入完成，文件写入沿用既有后台日志任务。 */
typedef unsigned int u32;

#ifndef VIDEO_LOG_EMIT
#define VIDEO_LOG_EMIT 0
#endif
#ifndef VIDEO_MODE_STATE
#define VIDEO_MODE_STATE 0x033CF428u
#endif
#ifndef VIDEO_EXTENDED_TRACE
#define VIDEO_EXTENDED_TRACE 0
#endif
#ifndef VIDEO_FRONTEND_CONTROL
#define VIDEO_FRONTEND_CONTROL 0
#endif
#ifndef VIDEO_STAGE_TRACE
#define VIDEO_STAGE_TRACE 0
#endif
#ifndef VIDEO_LIGHT_LOG
#define VIDEO_LIGHT_LOG 0
#endif

/* 中文结构说明：每次GO生成独立编号，汇总提交、完成、写入和错误计数。 */
struct VideoRateTrace {
    u32 session,phase,commands,replies,frames,bitstreams,writes,bytes,errors;
};
__attribute__((section(".bss.video_rate"))) volatile struct VideoRateTrace gfx_video_rate_trace;
volatile u32 gfx_video_rate_error[9];
#if VIDEO_PAUSE_LOG
/* 录像期间保留计数，暂停共享写卡任务及日志生产，停录时恢复原先开启的日志。 */
static u32 resume_log;
#endif
static u32 supplied_frames,supplied_bitstreams,queued_inputs,sd_requests;
#if VIDEO_EXTENDED_TRACE
static u32 resz_configurations;
#endif
#if VIDEO_STAGE_TRACE
static u32 resz_requests,resz_completed,resz_pending,resz_config_tick,resz_start_tick,resz_max_ticks,profile_calls;
#endif

/* 方法说明：中断及临界段只发布既有RAM环，保留相同格式，交给任务上下文后续批量落盘。 */
static void deferred(u32 event,u32 a,u32 b,u32 c,u32 d) {
    if (!*(volatile u32 *)VIDEO_LOG_ACTIVE) return;
    u32 sequence=__atomic_fetch_add((u32 *)VIDEO_LOG_NEXT,1u,__ATOMIC_RELAXED);
    volatile u32 *slot=(volatile u32 *)(VIDEO_LOG_RING+(sequence%512u)*32u);
    __atomic_store_n(slot,0u,__ATOMIC_RELEASE);
    slot[1]=event;slot[2]=*(volatile u32 *)0x0005C104u;slot[3]=0;
    slot[4]=a;slot[5]=b;slot[6]=c;slot[7]=d;
    __atomic_store_n(slot,sequence+1u,__ATOMIC_RELEASE);
}

/* 方法说明：任务沿用原日志唤醒，中断及临界段发布短事件后直接继续原厂处理。 */
static void emit(u32 event,u32 a,u32 b,u32 c,u32 d) {
    u32 flags;__asm__ volatile("mrs %0,cpsr":"=r"(flags));
    if (flags&0x80u) deferred(event,a,b,c,d);
    else ((void (*)(u32,u32,u32,u32,u32))VIDEO_LOG_EMIT)(event,a,b,c,d);
}

/* 方法说明：轻量版保留首轮和每六十次；累计计数每次更新，错误另行记录。 */
static u32 sampled(u32 count) { return count<=(VIDEO_LIGHT_LOG?1u:3u) || count%60u==0u; }

/* 方法说明：模式提交接点只发布RAM事件，原厂模式切换期间保持原调度上下文。 */
void gfx_video_rate_mode_emit(u32 event,u32 a,u32 b,u32 c,u32 d) {
    deferred(event,a,b,c,d);
#if VIDEO_FRONTEND_CONTROL
    /* 中文说明：每次模式转换保留原厂前端任务组与控制编号，直接读取配套RAM表。 */
    const unsigned char *control=(const unsigned char *)(c==5u?0x0492E000u:c==4u?0x0492F000u:0x0274BBB4u)+b*12u;
    deferred(217,a,b,control[8],control[1]);
#endif
}

#if VIDEO_EXTENDED_TRACE
/* 方法说明：停止及错误入口保存原厂原因和已有RAM上下文，全部发布到事件环。 */
static void capture_recording_state(u32 stage,u32 frame,u32 argument,u32 returned) {
    volatile struct VideoRateTrace *s=&gfx_video_rate_trace;
    if (!s->session) return;
    if (stage==14u) {
        deferred(200,s->session,argument,frame,s->phase);
    } else {
        const unsigned char *context=*(const unsigned char **)(frame+0x7674u);
        deferred(198,s->session,stage,argument,returned);
        if (stage==13u) {
            /* 中文说明：唯一调用方的FP-0x30为接收头，FP-0x24为载荷；保存原厂消息码及原始字。 */
            const u32 *header=(const u32 *)(argument-0x30u);
            const u32 *message=(const u32 *)(argument-0x24u);
            deferred(202,s->session,header[0],header[1],header[2]);
            deferred(203,s->session,message[0],message[1],message[2]);
        }
        for (u32 offset=0x123b0u;offset<0x123e0u;offset+=8u)
            deferred(199,s->session,offset,*(const u32 *)(context+offset),*(const u32 *)(context+offset+4u));
    }
}

/* 方法说明：从SDK拥有的84字节RAM参数记录本会话首份4K缩放配置。 */
static void capture_resz_configuration(u32 pointer,u32 caller) {
    volatile struct VideoRateTrace *s=&gfx_video_rate_trace;
    const u32 *words=(const u32 *)pointer;
    if (!s->session || s->phase!=1u) return;
    if (words[10]+1u<3840u || words[11]+1u!=2160u) return;
#if VIDEO_STAGE_TRACE
    u32 count=++resz_requests;
    resz_pending=1u;resz_config_tick=*(volatile u32 *)0x0005C104u;
    if (sampled(count)) deferred(209,s->session,count,words[5]+1u,caller);
#endif
    if (resz_configurations) return;
    ++resz_configurations;
    deferred(208,s->session,pointer,caller,84);
    for (u32 offset=0;offset<84u;offset+=8u)
        deferred(207,s->session,offset,words[offset/4u],offset+4u<84u?words[offset/4u+1u]:0);
}
#endif

/* 方法说明：在原厂函数前后记录控制结果，原参数、编码流程和存储返回值继续由原厂处理。 */
void gfx_video_rate_observe(u32 stage,u32 value,u32 a,u32 b) {
    volatile struct VideoRateTrace *s=&gfx_video_rate_trace;
#if VIDEO_EXTENDED_TRACE
    if (stage==16u) {capture_resz_configuration(value,b);return;}
#if VIDEO_STAGE_TRACE
    /* 中文说明：只记录本会话前三次图像参数查询的实参，避免逐帧打印参数表。 */
    if (stage==19u) {
        if (s->session && s->phase==1u && profile_calls<3u) {
            ++profile_calls;deferred(219,s->session,value,a,b);
        }
        return;
    }
    /* 中文说明：在原提交指令前与原完成回调入口计时，全部沿用RAM环抽样规则。 */
    if (stage==17u || stage==18u) {
        if (s->session && s->phase==1u && resz_pending) {
            u32 now=*(volatile u32 *)0x0005C104u;
            if (stage==17u) {
                resz_start_tick=now;
                if (sampled(resz_requests)) deferred(213,s->session,resz_requests,now-resz_config_tick,resz_completed);
            } else {
                u32 count=++resz_completed,elapsed=now-resz_start_tick;
                if (elapsed>resz_max_ticks) resz_max_ticks=elapsed;
                if (sampled(count)) deferred(210,s->session,count,elapsed,resz_requests);
                resz_pending=0;
            }
        }
        return;
    }
#endif
    if (stage>=12u) {capture_recording_state(stage,value,a,b);return;}
#endif
    if (stage==0u) {
        if (value==1001u) {
#if VIDEO_PAUSE_LOG
            if (*(volatile u32 *)VIDEO_LOG_ACTIVE) {
                resume_log=1;
                *(volatile u32 *)VIDEO_LOG_ACTIVE=0;
            }
#endif
            if (s->session) deferred(194,s->session,s->writes,s->bytes,s->phase);
            ++s->session;s->phase=1;s->commands=s->replies=s->frames=s->bitstreams=0;
            s->writes=s->bytes=s->errors=0;
            supplied_frames=supplied_bitstreams=queued_inputs=sd_requests=0;
#if VIDEO_EXTENDED_TRACE
            resz_configurations=0;
#if VIDEO_STAGE_TRACE
            resz_requests=resz_completed=resz_pending=resz_max_ticks=profile_calls=0;
#endif
#endif
        }
        if (value==1002u) s->phase=2;
        ++s->commands;
        /* 中文说明：原厂GO提交前只访问RAM；硬件寄存器交给原厂按初始化顺序访问。 */
        deferred(170,s->session,value,a,b);
#if VIDEO_EXTENDED_TRACE
        if ((value==1009u || value==1010u) && a==8u) {
            const u32 *parameter=(const u32 *)b;
            deferred(204,s->session,value,parameter[0],parameter[1]);
        }
#endif
        volatile const unsigned char *mode=(volatile const unsigned char *)VIDEO_MODE_STATE;
        deferred(177,s->session,mode[0],mode[0x86],0);
        if (value==1001u || value==1002u) deferred(183,s->session,value,s->phase,0);
    } else if (stage==1u) {
        /* 中文说明：原厂控制发送为void路径，保存原始R0供对照，不据此累计错误。 */
        emit(171,s->session,a,value,s->commands);
    } else if (stage==2u && value) {
        ++s->replies;
        const u32 *packet=(const u32 *)a;
        if (value==2011u || value==2006u || value==2005u || value==2010u || value==2003u || value==2001u) {
            if (sampled(s->replies) || value==2011u || value==2010u)
                emit(172,s->session,value,packet[0],packet[1]);
            if (value==2011u && !packet[0]) {
                s->phase=3;
#if VIDEO_PAUSE_LOG
                if (resume_log) {
                    resume_log=0;
                    *(volatile u32 *)VIDEO_LOG_ACTIVE=1;
                    deferred(212,s->session,queued_inputs,s->frames,s->bitstreams);
                }
#endif
                deferred(193,s->session,s->writes,s->bytes,s->errors);
#if VIDEO_STAGE_TRACE
                deferred(211,s->session,resz_requests,resz_completed,resz_max_ticks);
#endif
                emit(178,s->session,s->frames,s->bitstreams,s->errors);
            }
            if (value==2010u) ++s->errors;
        }
    } else if (stage==3u) {
        /* 中文说明：此通道补充空闲缓冲，真实完成通过两条取回函数分别记录。 */
        if (b==3001u || b==3002u) {
            u32 count=b==3001u?++supplied_frames:++supplied_bitstreams;
            if (sampled(count)) emit(173,s->session,b,count,value);

        }
#if VIDEO_EXTENDED_TRACE
    } else if (stage==11u && a==3003u) {
        /* 中文说明：MVE的3003通道传递真正的Q16帧率及码率控制参数。 */
        const u32 *parameter=(const u32 *)value;
        if (parameter[0]==9u || parameter[0]==10u)
            deferred(205,s->session,parameter[0],parameter[1],b);
        if (parameter[0]==10u) deferred(206,s->session,10u,parameter[2],0);
#endif
    } else if (stage==11u && a==3001u) {
        /* 中文说明：真实输入队列提交前固定读取帧包布局，保持原厂同步及缓存行为。 */
        u32 count=++queued_inputs;
        if (sampled(count)) {
            const u32 *packet=(const u32 *)value;
            deferred(184,s->session,count,packet[7],packet[16]);
            deferred(185,s->session,packet[6],packet[13],packet[4]);
#if VIDEO_STAGE_TRACE
            deferred(212,s->session,count,s->frames,s->bitstreams);
#endif
        }
    } else if (stage==5u || stage==6u) {
        const u32 *packet=(const u32 *)a;
        u32 count=stage==5u?++s->frames:++s->bitstreams;
        if (sampled(count)) emit(stage==5u?180:181,s->session,count,packet[0],packet[4]);
    } else if (stage==8u) {
        /* 中文说明：先保存原厂错误入口现场，再由原厂决定错误处理和停机流程。 */
        if (s->session && value>=2u) ++s->errors;
        u32 core,flags;__asm__ volatile("mrc p15,0,%0,c0,c0,5":"=r"(core));
        __asm__ volatile("mrs %0,cpsr":"=r"(flags));
        gfx_video_rate_error[0]=s->session;gfx_video_rate_error[1]=value;gfx_video_rate_error[2]=a;
        gfx_video_rate_error[3]=b;gfx_video_rate_error[4]=core&3u;gfx_video_rate_error[5]=flags;
        gfx_video_rate_error[6]=*(volatile u32 *)0x0005C104u;gfx_video_rate_error[7]=s->phase;
        deferred(186,s->session,value,a,b);
    }
}

/* 方法说明：保存原厂错误入口的调用方帧指针，电脑据此继续追SDK错误的上一层来源。 */
void gfx_video_rate_error_capture(u32 level,u32 code,u32 caller,u32 frame) {
    gfx_video_rate_error[8]=frame;
    gfx_video_rate_observe(8u,level,code,caller);
    deferred(187,gfx_video_rate_trace.session,frame,caller,code);
}

/* 中文说明：SD控制器完成日志记录实际扇区传输，原厂读写与等待顺序继续执行。 */

/* 方法说明：构建器标记共同写入口，兼容旧控制器方向参数，发布本次编码会话的写入开始。 */
void gfx_video_rate_sd_start(u32 *request) {
    volatile struct VideoRateTrace *s=&gfx_video_rate_trace;
    if (request[3]!=1u || !request[4]) {request[4]=0;return;}
    request[9]=__atomic_add_fetch(&sd_requests,1u,__ATOMIC_RELAXED);
    if ((!VIDEO_LIGHT_LOG && request[2]>=64u) || sampled(request[9]))
        deferred(190,request[4],request[0],request[1],request[2]);
}

/* 方法说明：记录原厂实际写入返回及100Hz耗时，累计完成字节；写入上下文保存在本次调用栈。 */
void gfx_video_rate_sd_done(const u32 *request) {
    if (!request[4]) return;
    volatile struct VideoRateTrace *s=&gfx_video_rate_trace;
    u32 count=0,bytes=0;
    /* 中文说明：跨模式时仍记录原会话完成，累计值只写入对应的当前会话。 */
    if (request[4]==s->session) {
        count=__atomic_add_fetch((u32 *)&s->writes,1u,__ATOMIC_RELAXED);
        if (!request[6]) __atomic_fetch_add((u32 *)&s->bytes,request[2]*512u,__ATOMIC_RELAXED);
        else __atomic_fetch_add((u32 *)&s->errors,1u,__ATOMIC_RELAXED);
        bytes=s->bytes;
    }
    u32 elapsed=*(volatile u32 *)0x0005C104u-request[5];
    if ((!VIDEO_LIGHT_LOG && request[2]>=64u) || sampled(request[9]) || request[6] || elapsed>=10u) {
        deferred(191,request[4],request[0],request[2],request[6]);
        deferred(192,request[4],count,bytes,elapsed);
    }
}
