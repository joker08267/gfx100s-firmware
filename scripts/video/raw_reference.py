"""中文模块说明：仅在4K59.94P发布源帧前登记引用，沿用原厂缓冲池和归还规则。"""
import json
import struct
import zlib
from keystone import Ks,KS_ARCH_ARM,KS_MODE_ARM


class VideoRawReferenceBuild:
    """中文类说明：固定被发布的源ID，先增加引用再调用原厂通知回调。"""

    SITE=0x024d8310
    CODE=0x0086d800
    CAPACITY=0x400

    def run(self,root,cache,profile,pin_transfer=False):
        """方法说明：向派生应用加入单个发布接点，普通帧率继续原厂指令序列。"""
        selected=cache/profile/'selected'
        report=json.loads((selected/'build-manifest.json').read_text('utf8'))
        image=bytearray((selected/'ffboot.bin').read_bytes());init=bytearray((selected/'ffinit.bin').read_bytes())
        original=struct.pack('<2I',0xe59f4060,0xe59415c4)
        if image[self.SITE:self.SITE+8]!=original:raise ValueError('RAW发布接点与原厂指令不同')
        if any(image[self.CODE:self.CODE+self.CAPACITY]):raise ValueError('RAW引用代码槽已有内容')
        for module in report['modules']:
            for region in module.get('regions',[]):
                if self.CODE<region['address']+region['memory_bytes'] and region['address']<self.CODE+self.CAPACITY:
                    raise ValueError('RAW引用代码槽与已有模块重叠')
        mode=report['high_rate']['mode']['mode_state']
        assembly=f'''push {{r0-r3,r12,lr}}
            mrs r12,cpsr
            push {{r12,lr}}
            ldr r0,={mode}
            ldrb r1,[r0]
            cmp r1,#0x5b
            blo stock
            cmp r1,#0x6b
            bhs stock
            ldrb r1,[r0,#0x86]
            cmp r1,#5
            bne stock
            pop {{r12,lr}}
            msr cpsr_fs,r12
            pop {{r0-r3,r12,lr}}
            ldr r4,=0x035178e8
            ldr r6,[r4,#0x5c4]
            sub r0,fp,#0x80
            bl #0x024d02c0
            ldr r7,[fp,#-0x80]
            ldr r8,[r7]
            cmp r6,r8
            ldrlo r3,[r7,#4]
            addlo r3,r3,r6,lsl #6
            ldrblo r2,[r3,#0x38]
            addlo r2,r2,#1
            strblo r2,[r3,#0x38]
            mov r1,r6
            mov r0,#0
            blx r5
            mov r4,r6
            cmp r4,r8
            sub r0,fp,#0x80
            b #0x024d834c
        stock:
            pop {{r12,lr}}
            msr cpsr_fs,r12
            pop {{r0-r3,r12,lr}}
            ldr r4,=0x035178e8
            ldr r1,[r4,#0x5c4]
            b #0x024d8318'''
        if pin_transfer:
            # 中文说明：下游引用登记后，把临时消费者5移交给原厂录像消费者4。
            function=report['raw_ready']['symbols']['gfx_video_raw_unpin']
            assembly=assembly.replace('''            mov r1,r6
            mov r0,#0''',f'''            mov r0,r6
            mov r1,#1
            bl #{function}
            mov r1,r6
            mov r0,#0''')
        code=bytes(Ks(KS_ARCH_ARM,KS_MODE_ARM).asm(assembly,self.CODE)[0])
        if len(code)>self.CAPACITY:raise ValueError('RAW引用代码超过登记代码槽')
        image[self.CODE:self.CODE+len(code)]=code
        replacement=struct.pack('<2I',0xe51ff004,self.CODE);image[self.SITE:self.SITE+8]=replacement
        module=dict(name='video-raw-reference-order',regions=[dict(address=self.CODE,file_bytes=len(code),memory_bytes=self.CAPACITY,flags=5)],
                    hooks=[dict(address=self.SITE,entry=self.CODE,old_bytes=original.hex(),new_bytes=replacement.hex(),role='60P源帧先登记引用后通知')])
        report['modules'].append(module);report['profile']['modules']=[m['name'] for m in report['modules']]
        report['raw_reference_order']=dict(mode_state=mode,source_state=0x35178e8,site=self.SITE,code=self.CODE,
            scope='4K逻辑模式0x5B至0x6A且帧率枚举5',change='先登记被发布源ID的引用，再通知下游',
            pin_transfer=pin_transfer,
            build_checks=['原厂接点两条指令','代码槽空白及容量','代码槽与继承模块范围'],new_camera_safety_checks=[])
        struct.pack_into('<2I',init,0x4784,len(image),zlib.crc32(image))
        (selected/'ffboot.bin').write_bytes(image);(selected/'ffinit.bin').write_bytes(init)
        (selected/'video-raw-reference.S').write_text('/* 中文说明：仅60P调整引用登记与通知顺序。 */\n'+assembly,'utf8')
        for path in [selected/'build-manifest.json',cache/'reports'/(profile+'-build.json')]:
            path.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print(json.dumps(dict(profile=profile,raw_reference_code_bytes=len(code),site=hex(self.SITE),new_camera_safety_checks=[])))
        return report
