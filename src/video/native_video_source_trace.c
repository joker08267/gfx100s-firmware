/* 中文模块说明：分开记录RECC原始图像处理、任务唤醒与RESZ交接，全部沿用RAM日志环。 */
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;

/* 中文结构说明：各阶段独立累计次数、最后时间和最大耗时，保持原处理参数与调度。 */
struct SourceStage { u32 count,tick,maximum; };
volatile struct SourceStage gfx_video_source_stages[8];
static u32 session,recc_active,resz_active;
#ifndef VIDEO_UPSTREAM_TRACE
#define VIDEO_UPSTREAM_TRACE 0
#endif
#ifndef VIDEO_RAW_GATE_TRACE
#define VIDEO_RAW_GATE_TRACE 0
#endif
#ifndef VIDEO_RAW_READY_TRACE
#define VIDEO_RAW_READY_TRACE 0
#endif
#ifndef VIDEO_LIGHT_LOG
#define VIDEO_LIGHT_LOG 0
#endif
#if VIDEO_RAW_GATE_TRACE
/* 中文结构说明：三路完成、原始到达和源池空返分别计数，完整TG参数只保存在RAM。 */
static struct SourceStage raw_gate[7];
static u32 tg_packet[5],tg_packet_tick;

/* 方法说明：记录同一路相邻到达的最大间隔，首八次及每六十次沿用既有采样。 */
static u32 raw_gate_add(u32 index,u32 now) {
    struct SourceStage *s=&raw_gate[index];
    u32 gap=s->count?now-s->tick:0u;
    ++s->count;s->tick=now;
    if (gap>s->maximum) s->maximum=gap;
    return s->count;
}
#endif
#if VIDEO_UPSTREAM_TRACE
/* 中文结构说明：上游三类源帧、取帧入口／出口和归还独立累计，保存最近的时序与SPI准备值。 */
volatile struct SourceStage gfx_video_upstream_stages[6];
static u32 source_acquire_tick;
static u32 tg_upper,tg_lines,tg_tick,tg_caller;
static u32 sensor_values[12],sensor_observed;

/* 方法说明：仅更新对应寄存器的RAM影子，采样时成组发布，保留原SPI构包流程。 */
static void sensor_pair(const u32 *pair) {
    static const u8 keys[12]={1,4,0x12,0x13,0x16,0x17,0x1f,0x20,0x23,0x24,0x2e,0x2f};
    for (u32 i=0;i<12u;++i) if (pair[0]==keys[i]) {
        sensor_values[i]=pair[1];sensor_observed|=1u<<i;break;
    }
}
#endif

/* 方法说明：发布短事件，后台任务沿用原有批量落盘机制。 */
static void event(u32 code,u32 a,u32 b,u32 c,u32 d) {
    ((void (*)(u32,u32,u32,u32,u32))VIDEO_DEFERRED)(code,a,b,c,d);
}

/* 方法说明：轻量版首轮记录完整细节，之后每六十次采样，各阶段持续在RAM累计。 */
static u32 sampled(u32 count) { return count<=(VIDEO_LIGHT_LOG?1u:8u) || count%60u==0u; }

#if VIDEO_UPSTREAM_TRACE
/* 方法说明：把原厂实际写时序入口及SPI准备影子成组记录，全部通过既有RAM环发布。 */
static void upstream_snapshot(u32 count) {
    event(237,session,count,tg_upper|(tg_lines<<16),tg_tick);
    event(238,session,count,tg_caller,sensor_values[0]|(sensor_values[1]<<8)|(sensor_observed<<16));
    for (u32 i=0;i<5u;++i)
        event(239,session,count,i,sensor_values[2u+i*2u]|(sensor_values[3u+i*2u]<<8));
#if VIDEO_RAW_GATE_TRACE
    event(250,session,count,tg_packet[0],tg_packet[1]);
    event(251,session,count,tg_packet[2],tg_packet[3]);
    event(252,session,count,tg_packet[4]|((u32)*(volatile const u8 *)0x0337a421u<<8),tg_packet_tick);
#endif
}

/* 方法说明：低频读取原厂源池的状态、引用和消费者位图，配对发出的缓冲归还请求。 */
static void source_pool_snapshot(u32 count,u32 id) {
    u32 movie=*(volatile const u8 *)0x035058f0u;
    const u32 *pool=(const u32 *)(movie==1u?0x02da5670u:0x02d7d9fcu);
    u32 states=0,references=0,owners=0,total=0;
    event(243,session,count,pool[0],movie);
    for (u32 i=0;i<pool[0];++i) {
        volatile const u8 *entry=(volatile const u8 *)(pool[1]+i*64u);
        if (entry[0x30u]==4u) states|=1u<<i;
        if (entry[0x38u]) references|=1u<<i;
        total+=entry[0x38u];owners|=*(volatile const u32 *)(entry+0x34u);
        if (i==id)
            event(246,session,id,entry[0x30u]|((u32)entry[0x38u]<<8),*(volatile const u32 *)(entry+0x34u));
    }
    event(244,session,count,states,references);
    event(245,session,count,owners,total);
}

/* 方法说明：让原厂1080P59.94对照也从同一次源帧采样记录完整同步参数。 */
static void timing(u32 count);

/* 方法说明：记录源帧发布、取帧等待及归还，逐帧只累计，首八次和每六十次发布。 */
static void upstream_observe(u32 stage,const u32 *r,u32 now) {
    u32 index=stage-8u;
    if (stage==10u) {
        if (r[0]==0x126du) index=0;
        else if (r[0]==0x126eu) index=1;
        else if (r[0]==0x1270u) index=2;
        else return;
    }
    volatile struct SourceStage *s=&gfx_video_upstream_stages[index];
    u32 elapsed=(stage==12u)?now-source_acquire_tick:0u;
    if (stage==11u) source_acquire_tick=now;
    u32 count=++s->count;s->tick=now;
    if (elapsed>s->maximum) s->maximum=elapsed;
    if (sampled(count)) {
        event(234,session,index,count,stage==12u?r[4]:r[0]);
        if (stage==12u) event(235,session,count,elapsed,r[13]);
        if (stage==10u && index==1u) {
            const u32 *source=*(const u32 * const *)r[1];
            event(240,session,count,source[0],source[2]);
            event(241,session,count,(u32)source,source[3]);
        }
        if (stage==12u) {
            volatile const u8 *recorder=*(volatile const u8 * const *)0x02f3bd2cu;
            event(242,session,count,recorder[0xf49u]|((u32)recorder[0xf4au]<<8)|((u32)recorder[0xf6cu]<<16),
                  *(const u32 *)(r[4]+0x7a04u));
#if VIDEO_RAW_GATE_TRACE
            if (*(volatile const u8 *)VIDEO_MODE>=0x6bu) {
                timing(count);
                if (!VIDEO_LIGHT_LOG || count==1u) upstream_snapshot(count);
            }
#endif
        }
    }
    if (stage==13u && (count<=(VIDEO_LIGHT_LOG?1u:3u) || count%60u==0u)) source_pool_snapshot(count,r[0]);
}

/* 方法说明：在已有RESZ采样及停止事件处发布六类上游累计，便于直接比较生产和消费速率。 */
static void upstream_totals(void) {
    for (u32 i=0;i<6u;++i)
        event(236,session,i,gfx_video_upstream_stages[i].count,gfx_video_upstream_stages[i].maximum);
#if VIDEO_RAW_GATE_TRACE
    for (u32 i=0;i<7u;++i)
        event(249,session,i,raw_gate[i].count,raw_gate[i].maximum);
#endif
#if VIDEO_RAW_READY_TRACE
    const volatile u32 *ready=(const volatile u32 *)0x0492a600u;
    if (ready[6]==session) {
        event(261,session,ready[0],ready[7],ready[8]);
        event(262,session,ready[1],ready[4],ready[5]);
    }
#endif
}
#endif

/* 方法说明：从原厂时序函数的真实RAM对象读取行时序，模式编号单独取驱动缓存。 */
static void timing(u32 count) {
    volatile const u8 *sensor=(volatile const u8 *)0x0337a420u;
    volatile const u16 *rows=(volatile const u16 *)0x02fee60au;
    event(221,session,count,sensor[2]|(u32)sensor[3]<<8,
          rows[0]|(u32)rows[6]<<16);
    event(222,session,count,rows[1]|(u32)rows[2]<<16,rows[3]|(u32)rows[5]<<16);
}

/* 方法说明：读取原指令执行前保存的寄存器，按实际RECC与RESZ边界记录延迟。 */
void gfx_video_source_observe(u32 stage,const u32 *registers) {
    volatile const u32 *trace=(volatile const u32 *)VIDEO_TRACE;
    volatile const u8 *application=(volatile const u8 *)VIDEO_MODE;
#if VIDEO_UPSTREAM_TRACE
    /* 中文说明：两处准备接点也在GO前保存最近值，不触发日志任务或读取设备寄存器。 */
    if (stage==14u || stage==15u) {
        if (application[0]<0x5bu || application[0]>=0x7au || application[0x86u]<4u || application[0x86u]>5u) return;
        const u32 *argument=(const u32 *)registers[0];
        if (stage==14u) {
            tg_upper=argument[0];tg_lines=argument[1];tg_tick=*(volatile u32 *)0x0005c104u;tg_caller=registers[13];
        } else sensor_pair(argument);
        return;
    }
#endif
#if VIDEO_RAW_GATE_TRACE
    if (stage==18u) {
        const u32 *p=(const u32 *)registers[0];
        for (u32 i=0;i<4u;++i) tg_packet[i]=p[i];
        tg_packet[4]=((const u8 *)p)[16];
        tg_packet_tick=*(volatile const u32 *)0x0005c104u;
        return;
    }
#endif
    if ((trace[1]!=1u && !((stage==8u || stage==9u) && trace[1]==2u)) || application[0]<0x5bu || application[0]>=(VIDEO_RAW_GATE_TRACE?0x7au:0x6bu)) return;
    if (session!=trace[0]) {
        session=trace[0];recc_active=resz_active=0;
        for (u32 i=0;i<8u;++i) {
            gfx_video_source_stages[i].count=0;
            gfx_video_source_stages[i].tick=0;
            gfx_video_source_stages[i].maximum=0;
        }
#if VIDEO_UPSTREAM_TRACE
        source_acquire_tick=0;
        for (u32 i=0;i<6u;++i) {
            gfx_video_upstream_stages[i].count=0;gfx_video_upstream_stages[i].tick=0;gfx_video_upstream_stages[i].maximum=0;
        }
#endif
#if VIDEO_RAW_GATE_TRACE
        for (u32 i=0;i<7u;++i) raw_gate[i].count=raw_gate[i].tick=raw_gate[i].maximum=0;
#endif
    }
#if VIDEO_RAW_GATE_TRACE
    if (stage==16u) {
        u32 now=*(volatile const u32 *)0x0005c104u;
        for (u32 i=0;i<3u;++i) if (registers[0]&(1u<<i)) {
            u32 count=raw_gate_add(i,now);
            if (sampled(count)) event(247,session,i,count,*(volatile const u8 *)0x03517edcu|((registers[0]&7u)<<8));
        }
        return;
    }
    if (stage==17u) {
        u32 count=raw_gate_add(3u,*(volatile const u32 *)0x0005c104u);
        if (sampled(count)) event(248,session,count,registers[13],*(volatile const u32 *)0x03517eacu);
        return;
    }
    if (stage==19u) {
        if (registers[0]==255u) {
            u32 count=raw_gate_add(4u,*(volatile const u32 *)0x0005c104u);
            if (sampled(count)) event(253,session,count,registers[0],*(volatile const u8 *)0x03517edcu);
        }
        return;
    }
    if (stage==20u) {
        u32 now=*(volatile const u32 *)0x0005c104u;
        u32 count=raw_gate_add(5u,now);
        u32 flags=(*(volatile const u32 *)0x03517ea4u&0xffffffu)|((u32)*(volatile const u8 *)0x03517edcu<<24);
        if (sampled(count)) event(254,session,count,registers[0],flags);
        if (registers[0]==255u) {
            count=raw_gate_add(6u,now);
            if (sampled(count)) event(255,session,count,registers[0],flags);
        }
        return;
    }
#endif
#if VIDEO_UPSTREAM_TRACE
    if (stage>=10u) {upstream_observe(stage,registers,*(volatile u32 *)0x0005c104u);return;}
#endif
    if (stage==8u || stage==9u) {
        event(stage==8u?232u:233u,session,registers[13],registers[0],trace[1]);
        for (u32 i=0;i<8u;++i)
            event(229,session,i,gfx_video_source_stages[i].count,gfx_video_source_stages[i].maximum);
#if VIDEO_UPSTREAM_TRACE
        upstream_totals();
#endif
        return;
    }
    if (stage==0u || stage==5u) {
        const u8 *frame=(const u8 *)registers[0];
        if (!frame || frame[0x8ccu]!=0x2cu) return;
        if (stage==0u) recc_active=1u; else resz_active=1u;
    } else if (stage<5u ? !recc_active : !resz_active) return;
    u32 now=*(volatile u32 *)0x0005c104u;
    volatile struct SourceStage *current=&gfx_video_source_stages[stage];
    u32 elapsed=(stage==0u || stage==5u)?0u:now-gfx_video_source_stages[stage-1u].tick;
    u32 count=++current->count;current->tick=now;
    if (elapsed>current->maximum) current->maximum=elapsed;
    if (sampled(count)) event(225,session,stage,count,elapsed);
    if (stage==0u && sampled(count)) {
        const u8 *frame=(const u8 *)registers[0];
        event(226,session,count,registers[0],frame[0x8e2u]|(u32)frame[0x8e3u]<<8);
        timing(count);
#if VIDEO_UPSTREAM_TRACE
        if (!VIDEO_LIGHT_LOG || count==1u) upstream_snapshot(count);
#endif
    }
    if (stage==1u && sampled(count)) {
        const u32 *request=(const u32 *)registers[6];
        event(227,session,count,request[0],request[6]);
    }
    if (stage==5u && sampled(count)) {
        const u32 *source=(const u32 *)registers[2];
        const u32 *target=(const u32 *)registers[3];
        event(230,session,count,source[2],target[2]);
    }
    if (stage==3u && sampled(count))
        event(228,session,count,*(const u32 *)(registers[11]-0x28u),registers[0]);
    if (stage==4u) recc_active=0;
    if (stage==7u) {
        resz_active=0;
        if (sampled(count))
            for (u32 i=0;i<8u;++i)
                event(229,session,i,gfx_video_source_stages[i].count,gfx_video_source_stages[i].maximum);
#if VIDEO_UPSTREAM_TRACE
        if (sampled(count)) upstream_totals();
#endif
    }
}
