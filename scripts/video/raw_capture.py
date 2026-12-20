"""中文模块说明：把原厂捕获完成地址接入源池推进，保留既有高速模式边界。"""
import json
import struct
import subprocess
import zlib
from keystone import Ks,KS_ARCH_ARM,KS_MODE_ARM
from compile import elf_image


class VideoRawCaptureBuild:
    """中文类说明：为完成回调增加地址选槽跳板，沿用原厂锁和源记录。"""

    CODE=0x0086e800
    STATE=0x0492a640

    def run(self,root,cache,profile,all_callbacks=False, compiler='clang'):
        """方法说明：生成独立模块并登记单个原厂推进接点，更新快速加载长度与CRC。"""
        folder=cache/profile;selected=folder/'selected'
        report=json.loads((selected/'build-manifest.json').read_text('utf8'))
        image=bytearray((selected/'ffboot.bin').read_bytes());init=bytearray((selected/'ffinit.bin').read_bytes())
        assembler=Ks(KS_ARCH_ARM,KS_MODE_ARM);site=0x024d4884
        old=bytes(assembler.asm('bl #0x024d34dc',site)[0])
        if image[site:site+4]!=old:raise ValueError('捕获推进接点原指令不同')
        regions=[dict(address=self.CODE,file_bytes=0x800,memory_bytes=0x800,flags=5),
                 dict(address=self.STATE,file_bytes=0,memory_bytes=0x40,flags=6)]
        for region in regions:
            at,n=region['address'],region['memory_bytes']
            if any(image[at:at+n]):raise ValueError('捕获推进代码或状态区已有内容')
            for module in report['modules']:
                for inherited in module.get('regions',[]):
                    if at<inherited['address']+inherited['memory_bytes'] and inherited['address']<at+n:
                        raise ValueError('捕获推进范围与继承模块重叠')
        work=folder/'modules/video-raw-capture';work.mkdir(parents=True,exist_ok=True)
        linker=work/'capture.ld'
        linker.write_text('''/* 中文说明：捕获地址匹配函数、跳板与状态分别使用登记区域。 */
PHDRS { code PT_LOAD FLAGS(5); state PT_LOAD FLAGS(6); }
SECTIONS {
 .text 0x0086E800 : { *(.text*) *(.rodata*) } :code
 .bss 0x0492A640 (NOLOAD) : { *(.bss*) *(COMMON) } :state
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.note*) }
 ASSERT(SIZEOF(.text)<=0x400,"捕获推进函数超过代码槽")
 ASSERT(SIZEOF(.bss)<=0x40,"捕获推进状态超过预留槽")
}''','utf8')
        symbols=report['high_rate']['trace_symbols'];elf=work/'capture.elf'
        subprocess.run([compiler,'--target=armv7-none-eabi','-mcpu=cortex-a7','-marm','-mfloat-abi=soft','-Oz',
            '-ffreestanding','-fno-builtin','-nostdlib','-fuse-ld=lld',
            f'-DVIDEO_TRACE={symbols.get("gfx_video_rate_trace",0)}',f'-DVIDEO_DEFERRED={symbols.get("deferred",0)}',
            '-Wl,-T,'+str(linker),str(root/'src/video/native_video_raw_capture.c'),'-o',str(elf)],
            check=True,capture_output=True)
        raw,segments,functions=elf_image(elf)
        for _,offset,address,_,length,memory,flags,_ in segments:
            image[address:address+memory]=raw[offset:offset+length]+bytes(memory-length)
        save='push {r0-r12,lr}\nmrs r12,cpsr\npush {r12,lr}\n'
        restore='pop {r12,lr}\nmsr cpsr_fs,r12\npop {r0-r12,lr}\n'
        mode=report['high_rate']['mode']['mode_state'];entry=self.CODE+0x400
        assembly=save+f'''ldr r0,={mode}
            ldrb r1,[r0]
            cmp r1,#0x5b
            blo stock
            cmp r1,#0x6b
            bhs stock
            ldrb r1,[r0,#0x86]
            cmp r1,#5
            bne stock
            ldr r2,=0x035178e8
            ldrb r2,[r2,#0x5bc]
            cmp r2,#1
            bne stock
            {'' if all_callbacks else 'cmp r4,#0'+chr(10)+'bne stock'}
            mov r0,r6
            mov r1,r7
            mov r2,r4
            bl #{functions['gfx_video_raw_capture_advance']}
            cmp r0,#0
            beq stock
        '''+restore+'bx lr\nstock:\n'+restore+'b #0x024d34dc'
        body=bytes(assembler.asm(assembly,entry)[0]);image[entry:entry+len(body)]=body
        (work/'capture.S').write_text('/* 中文说明：捕获地址在外层回调r6／r7，跳板恢复原现场。 */\n'+assembly,'utf8')
        replacement=bytes(assembler.asm(f'bl #{entry}',site)[0]);image[site:site+4]=replacement
        report['modules'].append(dict(name='video-raw-capture',regions=regions,symbols=functions,
            hooks=[dict(address=site,entry=entry,old_bytes=old.hex(),new_bytes=replacement.hex(),role='按捕获完成64位地址推进对应源槽')]))
        report['profile']['modules']=[m['name'] for m in report['modules']]
        report['raw_capture']=dict(code=self.CODE,state=self.STATE,site=site,symbols=functions,
            all_callbacks=all_callbacks,
            source_address='原厂捕获完成回调r2／r3，由外层r6／r7保存',
            build_checks=['接点原指令','代码和状态区空白及容量','与继承模块范围'],new_camera_safety_checks=[])
        struct.pack_into('<2I',init,0x4784,len(image),zlib.crc32(image))
        (selected/'ffboot.bin').write_bytes(image);(selected/'ffinit.bin').write_bytes(init)
        for p in [selected/'build-manifest.json',cache/'reports'/(profile+'-build.json')]:
            p.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print(json.dumps(dict(profile=profile,raw_capture_code_bytes=sum(s[4] for s in segments),hooks=1,new_camera_safety_checks=[])))
        return report
