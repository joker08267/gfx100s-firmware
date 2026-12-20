/* 中文模块说明：4K59.94P按bit4取得并登记消费者的源ID整理RAW，完成推进点只记录生产节拍。 */
typedef unsigned int u32;
typedef unsigned char u8;
#ifndef VIDEO_TRACE
#define VIDEO_TRACE 0
#endif
#ifndef VIDEO_DEFERRED
#define VIDEO_DEFERRED 0
#endif

/* 中文结构说明：完成次数、元数据调用、查询登记次数、源ID、耗时、会话、旧入口及bit4调用计数。 */
volatile u32 gfx_video_raw_ready_state[12];

/* 方法说明：在原厂源池互斥内转交或撤销临时消费者5，沿用原厂位图清除与空闲判定。 */
void gfx_video_raw_unpin(u32 id,u32 transfer) {
    ((void (*)(u32))0x01328ee4u)(8u);
    u32 *pool;
    ((void (*)(u32 **))0x024d02c0u)(&pool);
    if (transfer) ((void (*)(u32 *,u32,u32))0x024d0288u)(pool,4u,id);
    ((void (*)(u32 *,u32,u32))0x024d0344u)(pool,5u,id);
    ((void (*)(u32))0x01328f1cu)(8u);
}

/* 方法说明：按现有录像会话更新静态计数，运行中的计数继续保留。 */
static volatile u32 *state(void) {
    volatile u32 *s=gfx_video_raw_ready_state;
#if VIDEO_TRACE
    const u32 *trace=(const u32 *)VIDEO_TRACE;
    if (s[6]!=trace[0]) {
        for (u32 i=0;i<12u;++i) s[i]=0;
        s[6]=trace[0];
    }
#endif
    return s;
}

/* 方法说明：在原厂分配锁内避开仍有读者的环形槽，从同一池选择完全空闲的下一写入槽。 */
u32 gfx_video_raw_allocate(const u32 *pool,u32 requested) {
    volatile u32 *s=state();
    const u8 *entries=(const u8 *)pool[1];
    u32 selected=requested,occupied=0u;
    if (requested<pool[0]) {
        const u8 *entry=entries+requested*64u;
        occupied=*(const u32 *)(entry+0x34u)|entry[0x38u];
        if (occupied) {
            for (u32 i=0;i<pool[0];++i) {
                entry=entries+i*64u;
                if (!entry[0x30u] && !entry[0x38u] && !*(const u32 *)(entry+0x34u)) {
                    selected=i;break;
                }
            }
            if (selected!=requested) ++s[10];
            else ++s[11];
        }
    }
    u32 count=++s[9];
#if VIDEO_TRACE && VIDEO_DEFERRED
    if (count<=8u || count%60u==0u) {
        void (*emit)(u32,u32,u32,u32,u32)=(void *)VIDEO_DEFERRED;
        emit(264u,s[6],count,requested|(selected<<16),occupied);
        emit(265u,s[6],count,s[10],s[11]);
    }
#endif
    return selected;
}

/* 方法说明：下帧DMA重新提交后记录原厂完成推进次数，供真机配对源池与bit4节拍。 */
void gfx_video_raw_ready(void) {
    volatile u32 *s=state();
    u32 count=++s[0];
#if VIDEO_TRACE && VIDEO_DEFERRED
    if (count<=8u || count%60u==0u)
        ((void (*)(u32,u32,u32,u32,u32))VIDEO_DEFERRED)(263u,s[6],count,*(volatile const u8 *)0x03517edcu,s[3]);
#endif
}

/* 方法说明：跳板使用已登记消费者的固定源ID进入原厂元数据构造，跳过第二次源池选择。 */
extern void gfx_video_raw_from_id(u32 id);

/* 方法说明：按bit4的同一个源ID构造元数据，返回1表示本次bit1已汇合发布。 */
u32 gfx_video_raw_complete(u32 id,u32 before) {
    volatile u32 *s=state();
    u32 count=++s[1];
    ++s[2];s[3]=id;
    u32 start=*(volatile const u32 *)0x0005c104u;
    gfx_video_raw_from_id(id);
    u32 elapsed=*(volatile const u32 *)0x0005c104u-start;
    if (elapsed>s[4]) s[4]=elapsed;
    s[5]+=elapsed;
#if VIDEO_TRACE && VIDEO_DEFERRED
    if (count<=8u || count%60u==0u) {
        void (*emit)(u32,u32,u32,u32,u32)=(void *)VIDEO_DEFERRED;
        emit(259u,s[6],count,before,id);
        const u32 *descriptor=*(const u32 * const *)(0x03517eb4u+id*4u);
        emit(260u,s[6],count,descriptor[2],descriptor[3]);
    }
#endif
    return before==6u && !*(volatile const u8 *)0x03517edcu;
}
