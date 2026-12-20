"""中文模块说明：固定60P的bit4源ID，在原厂锁内登记消费者，再以同一ID整理和发布。"""
import json
import struct
import subprocess
import zlib
from keystone import Ks,KS_ARCH_ARM,KS_MODE_ARM
from compile import elf_image


class VideoRawReadyBuild:
    """中文类说明：源ID登记、bit4整理和旧异步入口使用同一个4K59.94P分支，推进点只作观察。"""

    CODE=0x0086dc00
    STATE=0x0492a600
    EXTERNAL=(0x024cd3b8,0x024cd404,0x024cd450,0x024cd498,0x024cd4e0)

    def run(self,root,cache,profile,ring_allocation=False, compiler='clang'):
        """方法说明：生成独立完成点模块，保留普通规格及原厂源池的引用和归还规则。"""
        folder=cache/profile;selected=folder/'selected'
        report=json.loads((selected/'build-manifest.json').read_text('utf8'))
        image=bytearray((selected/'ffboot.bin').read_bytes());init=bytearray((selected/'ffinit.bin').read_bytes())
        assembler=Ks(KS_ARCH_ARM,KS_MODE_ARM)
        expected={0x024d4934:struct.pack('<2I',0xe24bd010,0xe8bd88d0),
                  0x024d8764:struct.pack('<2I',0xe5d335f4,0xe3530000),
                  0x024d3b18:struct.pack('<2I',0xe1a04000,0xe3a00008),
                  0x024d3524:struct.pack('<2I',0xe5933034,0xe3530000),
                  0x024d8308:struct.pack('<2I',0xe3550000,0x0a00000e)}
        expected.update({at:bytes(assembler.asm('bl #0x024d837c',at)[0]) for at in self.EXTERNAL})
        if ring_allocation:expected[0x024d0b10]=struct.pack('<2I',0xe51b3010,0xe5932004)
        if any(image[at:at+len(old)]!=old for at,old in expected.items()):raise ValueError('RAW完成接点原指令不同')
        regions=[dict(address=self.CODE,file_bytes=0xc00,memory_bytes=0xc00,flags=5),
                 dict(address=self.STATE,file_bytes=0,memory_bytes=0x40,flags=6)]
        for region in regions:
            at,n=region['address'],region['memory_bytes']
            if any(image[at:at+n]):raise ValueError('RAW完成区已有内容')
            for module in report['modules']:
                for old in module.get('regions',[]):
                    if at<old['address']+old['memory_bytes'] and old['address']<at+n:raise ValueError('RAW完成区与已有模块重叠')
        work=folder/'modules/video-raw-ready';work.mkdir(parents=True,exist_ok=True)
        linker=work/'ready.ld'
        linker.write_text('''/* 中文说明：C函数、跳板和静态计数各自占用登记槽。 */
PHDRS { code PT_LOAD FLAGS(5); state PT_LOAD FLAGS(6); }
SECTIONS {
 .text 0x0086DC00 : { *(.text*) *(.rodata*) } :code
 .bss 0x0492A600 (NOLOAD) : { *(.bss*) *(COMMON) } :state
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.note*) }
 ASSERT(SIZEOF(.text)<=0x400,"RAW完成函数超过代码槽")
 ASSERT(SIZEOF(.bss)<=0x40,"RAW完成计数超过状态槽")
}''','utf8')
        symbols=report['high_rate']['trace_symbols'];elf=work/'ready.elf'
        subprocess.run([compiler,'--target=armv7-none-eabi','-mcpu=cortex-a7','-marm','-mfloat-abi=soft','-Oz',
            '-ffreestanding','-fno-builtin','-nostdlib','-fuse-ld=lld',f'-Wl,--defsym=gfx_video_raw_from_id={self.CODE+0x700}',f'-DVIDEO_TRACE={symbols.get("gfx_video_rate_trace",0)}',
            f'-DVIDEO_DEFERRED={symbols.get("deferred",0)}','-Wl,-T,'+str(linker),
            str(root/'src/video/native_video_raw_ready.c'),'-o',str(elf)],check=True,capture_output=True)
        raw,segments,functions=elf_image(elf)
        for _,offset,address,_,length,memory,flags,_ in segments:image[address:address+memory]=raw[offset:offset+length]+bytes(memory-length)
        mode=report['high_rate']['mode']['mode_state']
        save='push {r0-r12,lr}\nmrs r12,cpsr\npush {r12,lr}\n'
        restore='pop {r12,lr}\nmsr cpsr_fs,r12\npop {r0-r12,lr}\n'
        scope=f'''ldr r0,={mode}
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
        '''
        wrappers={
            self.CODE+0x400:save+scope+f'bl #{functions["gfx_video_raw_ready"]}\nstock:\n'+restore+'sub sp,fp,#0x10\npop {r4,r6,r7,fp,pc}',
            self.CODE+0x500:save+scope+f'''ldr r1,={self.STATE}
                ldr r2,[r1,#32]
                add r2,r2,#1
                str r2,[r1,#32]
                ldr r0,[sp,#8]
                ldr r1,=0x03517edc
                ldrb r1,[r1]
                bl #{functions['gfx_video_raw_complete']}
                cmp r0,#0
                bne completed
            '''+restore+'b #0x024d8778\ncompleted:\n'+restore+'b #0x024d878c\nstock:\n'+restore+'ldrb r3,[r3,#0x5f4]\ncmp r3,#0\nb #0x024d876c',
            self.CODE+0x600:save+scope+f'''ldr r0,={self.STATE}
                ldr r1,[r0,#28]
                add r1,r1,#1
                str r1,[r0,#28]
            '''+restore+'bx lr\nstock:\n'+restore+'b #0x024d837c',
            self.CODE+0x700:'''ldr r3,=0x035178e8
                ldrb r3,[r3,#0x5bc]
                cmp r3,#0
                bxeq lr
                push {r4-r10,fp,lr}
                add fp,sp,#0x20
                sub sp,sp,#0x9c
                b #0x024d839c''',
            self.CODE+0x800:save+scope+'''ldr r0,[sp,#8]
                cmp r0,#255
                beq stock
                ldr r1,[fp]
                ldr r2,=0x024d8758
                cmp r1,r2
                bne stock
                ldr r1,[fp,#-0x10]
                ldr r1,[r1,#4]
                add r1,r1,r0,lsl #6
                ldr r2,[r1,#0x34]
                orr r2,r2,#0x20
                str r2,[r1,#0x34]
            stock:
            '''+restore+'mov r4,r0\nmov r0,#8\nb #0x024d3b20',
            self.CODE+0x900:save+scope+restore+'''ldrb r2,[r3,#0x38]
                ldr r3,[r3,#0x34]
                orr r3,r3,r2
                cmp r3,#0
                b #0x024d352c
            stock:
            '''+restore+'ldr r3,[r3,#0x34]\ncmp r3,#0\nb #0x024d352c',
            self.CODE+0xa00:save+scope[:scope.index('            ldr r2,=0x035178e8')]+'''cmp r5,#0
                bne stock
                ldr r0,=0x03517eac
                ldr r0,[r0]
                mov r1,#0
            '''+f'bl #{functions["gfx_video_raw_unpin"]}\n'+restore+'b #0x024d834c\nstock:\n'+restore+'cmp r5,#0\nbeq #0x024d834c\nb #0x024d8310'}
        if ring_allocation:
            wrappers[self.CODE+0xb00]=save+scope+f'''mov r0,r5
                mov r1,r4
                bl #{functions['gfx_video_raw_allocate']}
                str r0,[sp,#24]
            stock:
            '''+restore+'ldr r3,[fp,#-0x10]\nldr r2,[r3,#4]\nb #0x024d0b18'
        for at,assembly in wrappers.items():
            body=bytes(assembler.asm(assembly,at)[0])
            if len(body)>0x100:raise ValueError('RAW完成跳板超过代码槽')
            image[at:at+len(body)]=body;(work/f'{at:08x}.S').write_text('/* 中文说明：完成点与原分支均恢复寄存器、栈和条件码。 */\n'+assembly,'utf8')
        hooks=[]
        for at,old in expected.items():
            entry=self.CODE+(0x400 if at==0x024d4934 else 0x500 if at==0x024d8764 else
                             0x800 if at==0x024d3b18 else 0x900 if at==0x024d3524 else
                             0xa00 if at==0x024d8308 else 0xb00 if at==0x024d0b10 else 0x600)
            replacement=bytes(assembler.asm(f'bl #{entry}',at)[0]) if at in self.EXTERNAL else struct.pack('<2I',0xe51ff004,entry)
            image[at:at+len(old)]=replacement
            hooks.append(dict(address=at,entry=entry,old_bytes=old.hex(),new_bytes=replacement.hex(),role='bit4源ID锁内登记及固定ID整理／完成推进观察／旧异步入口分流'))
        report['modules'].append(dict(name='video-raw-ready',regions=regions,symbols=functions,hooks=hooks))
        report['profile']['modules']=[m['name'] for m in report['modules']]
        report['raw_ready']=dict(state=self.STATE,code=self.CODE,scope='4K逻辑模式且帧率枚举5',
            ready_site=0x024d4934,producer_advance=0x024d34dc,external_calls=list(self.EXTERNAL),
            claim_site=0x024d3b18,retire_site=0x024d3524,no_callback_site=0x024d8308,fixed_id_entry=self.CODE+0x700,symbols=functions,
            change='bit4锁内登记临时消费者5并固定ID整理，发布登记下游引用后清临时位，无回调时撤销临时位；推进保留已有引用',
            ring_allocation=ring_allocation,allocation_site=0x024d0b10 if ring_allocation else 0,
            build_checks=['接点原指令','代码和状态区空白及容量','与继承模块范围'],new_camera_safety_checks=[])
        struct.pack_into('<2I',init,0x4784,len(image),zlib.crc32(image))
        (selected/'ffboot.bin').write_bytes(image);(selected/'ffinit.bin').write_bytes(init)
        for p in [selected/'build-manifest.json',cache/'reports'/(profile+'-build.json')]:p.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print(json.dumps(dict(profile=profile,raw_ready_code_bytes=sum(s[4] for s in segments),hooks=len(hooks),new_camera_safety_checks=[])))
        return report
