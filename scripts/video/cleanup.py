"""中文模块说明：从功能基线移除旧录像像素诊断，保留脸眼日志和功能模块。"""
import json
import struct
import zlib
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM


class VideoLegacyCleanup:
    """中文类说明：撤销旧录像接点、后台快照回调及专用代码状态区。"""

    def prepare(self, source, output, report):
        """方法说明：生成独立干净基线，原功能源继续保留供历史对照。"""
        image=bytearray((source/'ffboot.bin').read_bytes())
        init=bytearray((source/'ffinit.bin').read_bytes())
        removed=[];assembler=Ks(KS_ARCH_ARM,KS_MODE_ARM)
        for module in report['modules']:
            if module['name']!='native-af-diagnostics':continue
            retained=[]
            for hook in module.get('hooks',[]):
                at=hook['address']
                if at in [0x1205840,0x12053fc]:
                    old=bytes.fromhex(hook['old_bytes']);image[at:at+len(old)]=old
                    entry=hook.get('entry')
                    if entry:image[entry:entry+0x100]=bytes(0x100)
                    removed.append(dict(kind='hook',address=at))
                elif hook.get('id')==33:
                    # 中文说明：恢复后台日志任务原本的睡眠函数，取消旧VD快照文件处理。
                    image[at:at+8]=bytes(assembler.asm('movw r0,#0x1a2c\nmovt r0,#5',at)[0])
                    removed.append(dict(kind='writer-callback',address=at))
                else:retained.append(hook)
            module['hooks']=retained
            kept=[]
            for region in module.get('regions',[]):
                at=region['address'];size=region['memory_bytes']
                if at in [0x89d000,0x4920000]:
                    image[at:at+size]=bytes(size);removed.append(dict(kind='region',address=at,bytes=size))
                else:
                    if at==0x896000:
                        last=max(h.get('entry',at)+0x100 for h in retained if h.get('entry'))
                        region=dict(region,file_bytes=last-at,memory_bytes=last-at)
                    kept.append(region)
            module['regions']=kept
            module['retired_video_diagnostics']=True
        report['legacy_video_cleanup']=removed
        output.mkdir(parents=True,exist_ok=True)
        struct.pack_into('<2I',init,0x4784,len(image),zlib.crc32(image))
        (output/'ffboot.bin').write_bytes(image);(output/'ffinit.bin').write_bytes(init)
        (output/'build-manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        return output
