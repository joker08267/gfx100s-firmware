/* 中文模块说明：4K59.94P使用原厂完成回调的64位捕获地址推进对应源槽。 */
typedef unsigned int u32;
typedef unsigned char u8;
#ifndef VIDEO_TRACE
#define VIDEO_TRACE 0
#endif
#ifndef VIDEO_DEFERRED
#define VIDEO_DEFERRED 0
#endif

/* 中文结构说明：完成次数、匹配次数、未匹配次数、源ID、地址低高字、会话及两类通知计数。 */
volatile u32 gfx_video_raw_capture_state[10];

/* 方法说明：在原厂互斥8内按完成地址选槽，保持退休、剩余引用和下一槽推进规则。 */
u32 gfx_video_raw_capture_advance(u32 low,u32 high,u32 completion) {
    volatile u32 *s=gfx_video_raw_capture_state;
#if VIDEO_TRACE
    u32 session=*(const u32 *)VIDEO_TRACE;
    if (s[6]!=session) {
        for (u32 i=0;i<10u;++i) s[i]=0;
        s[6]=session;
    }
#endif
    ((void (*)(u32))0x01328ee4u)(8u);
    u32 *pool;
    ((void (*)(u32 **))0x024d02c0u)(&pool);
    u32 id=255u;
    for (u32 i=0;i<pool[0];++i) {
        const u32 *entry=(const u32 *)(pool[1]+i*64u);
        if (entry[0]==low && entry[1]==high) { id=i;break; }
    }
    if (id!=255u) {
        u32 previous=((u32 (*)(u32 *,u32))0x024d01f8u)(pool,3u);
        if (previous!=255u && previous!=id) {
            const u8 *entry=(const u8 *)(pool[1]+previous*64u);
            u32 held=*(const u32 *)(entry+0x34u)|entry[0x38u];
            ((void (*)(u32 *,u32,u32))0x024d0260u)(pool,held?4u:0u,previous);
        }
        ((void (*)(u32 *,u32,u32))0x024d0260u)(pool,3u,id);
        u32 next=((u32 (*)(u32 *,u32))0x024d01f8u)(pool,1u);
        if (next!=255u) ((void (*)(u32 *,u32,u32))0x024d0260u)(pool,2u,next);
    }
    ((void (*)(u32))0x01328f1cu)(8u);
    u32 count=++s[0];
    if (id!=255u) ++s[1];else ++s[2];
    s[3]=id;s[4]=low;s[5]=high;
    ++s[completion?8u:7u];s[9]=completion;
#if VIDEO_TRACE && VIDEO_DEFERRED
    if (count<=8u || count%60u==0u) {
        void (*emit)(u32,u32,u32,u32,u32)=(void *)VIDEO_DEFERRED;
        emit(266u,s[6],count,id,s[2]);
        emit(267u,s[6],count,low,high);
        emit(268u,s[6],count,completion,*(volatile const u32 *)0x01a47298u);
        emit(269u,s[6],count,s[7],s[8]);
        if (count<=2u) {
            /* 中文说明：读取驱动保留的启动配置，下一帧请求使用独立地址更新对象。 */
            const u32 *cfg=(const u32 *)(0x02d91ec0u+0x1c8u);
            emit(270u,s[6],count,cfg[6],cfg[7]);
            emit(271u,s[6],count,cfg[8],cfg[11]);
            emit(272u,s[6],count,cfg[20],cfg[21]);
            emit(273u,s[6],count,cfg[22],cfg[12]);
        }
    }
#endif
    return id!=255u;
}
