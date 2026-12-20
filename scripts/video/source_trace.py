"""中文模块说明：加入原始图像生产与缩放交接的轻量观察，保留v12功能配置。"""
import json
import struct
import subprocess
import zlib
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from compile import elf_image


class VideoSourceTraceBuild:
    """中文类说明：在原指令前保存现场并观察，恢复原SP／LR后继续处理。"""

    def run(self,root,cache,profile,upstream=False,raw_gate=False,ready_trace=False,lightweight_trace=False, compiler='clang'):
        """方法说明：编译处理阶段与停止接点，可加入上游取帧和原厂时序构包观察。"""
        folder=cache/profile
        selected=folder/'selected'
        report=json.loads((selected/'build-manifest.json').read_text('utf8'))
        if not report['high_rate']['video_log']:return report
        image=bytearray((selected/'ffboot.bin').read_bytes())
        init=bytearray((selected/'ffinit.bin').read_bytes())
        symbols=report['high_rate']['trace_symbols']
        work=folder/'modules/video-source-trace';work.mkdir(parents=True,exist_ok=True)
        linker=work/'source-trace.ld'
        linker.write_text(('''/* 中文说明：录像代码槽与既有录像状态页中的空闲段。 */
PHDRS { code PT_LOAD FLAGS(5); state PT_LOAD FLAGS(6); }
SECTIONS {
 .text 0x0089D400 : { *(.text*) *(.rodata*) } :code
 .bss 0x0492A200 (NOLOAD) : { *(.bss*) *(COMMON) } :state
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.note*) }
 ASSERT(SIZEOF(.text)<=0x800,"供帧观察代码越过跳板边界")
 ASSERT(SIZEOF(.bss)<=0x400,"供帧观察状态越过录像状态页")
}''').replace('<=0x800','<=0x1000' if raw_gate else '<=0xC00' if upstream else '<=0x800'),'utf8')
        elf=work/'source-trace.elf'
        subprocess.run([compiler,'--target=armv7-none-eabi','-mcpu=cortex-a7','-marm',
            '-mfloat-abi=soft','-Oz','-ffreestanding','-fno-builtin','-nostdlib','-fuse-ld=lld',
            f'-DVIDEO_DEFERRED={symbols["deferred"]}',f'-DVIDEO_TRACE={symbols["gfx_video_rate_trace"]}',
            f'-DVIDEO_MODE={report["high_rate"]["mode"]["mode_state"]}',
            f'-DVIDEO_UPSTREAM_TRACE={int(upstream)}',
            f'-DVIDEO_RAW_GATE_TRACE={int(raw_gate)}',
            f'-DVIDEO_RAW_READY_TRACE={int(ready_trace)}',
            f'-DVIDEO_LIGHT_LOG={int(lightweight_trace)}',
            '-Wl,-T,'+str(linker),str(root/'src/video/native_video_source_trace.c'),
            '-o',str(elf)],check=True,capture_output=True)
        raw,segments,functions=elf_image(elf)
        span=0x1c00 if upstream else 0x1200
        regions=[dict(address=0x89d400,file_bytes=span,memory_bytes=span,flags=5),
                 dict(address=0x492a200,file_bytes=0,memory_bytes=0x400,flags=6)]
        # 中文说明：沿用模块范围核对，观察代码与继承功能分别占用独立区段。
        for region in regions:
            a,n=region['address'],region['memory_bytes']
            if any(image[a:a+n]):raise ValueError('供帧观察区已有内容')
            for module in report['modules']:
                for prior in module.get('regions',[]):
                    if a<prior['address']+prior['memory_bytes'] and prior['address']<a+n:
                        raise ValueError('供帧观察区与继承模块重叠')
        for _,offset,address,_,length,memory,flags,_ in segments:
            image[address:address+memory]=raw[offset:offset+length]+bytes(memory-length)
        assembler=Ks(KS_ARCH_ARM,KS_MODE_ARM);decoder=Cs(CS_ARCH_ARM,CS_MODE_ARM)
        sites=[(0x22b7a90,'RECC处理进入'),(0x22b7c20,'RECC硬件提交前'),
               (0x22b6bac,'RECC完成回调'),(0x22b7c44,'RECC等待返回'),
               (0x22b7d54,'RECC处理退出'),(0x22b7eb4,'RESZ处理进入'),
               (0x22b7fbc,'RESZ等待返回'),(0x22b8080,'RESZ处理退出'),
               (0x2333990,'原厂结束流发起方'),(0x232fde0,'原厂停止标志写入方')]
        if upstream:
            sites.extend([(0x232e250,'RAW源帧消息发布'),(0x23323ec,'录像帧上下文申请进入'),
                          (0x23324d0,'录像帧上下文申请返回'),(0x239e0bc,'录像RAW源缓冲归还请求'),
                          (0x11b5d3c,'原厂TG帧周期写入参数'),(0x24f6e38,'传感器SPI寄存器准备值')])
        if raw_gate:
            sites.extend([(0x24d8208,'RAW三路完成汇合'),(0x24d837c,'RAW原始到达入口'),
                          (0x2393418,'完整TG同步参数'),(0x24d839c,'RAW源池获取结果'),
                          (0x24d8758,'bit4分支源池获取结果')])
        hooks=[]
        for stage,(site,role) in enumerate(sites):
            entry=((0x89e400 if raw_gate else 0x89e000)+stage*0x80) if upstream else (0x89dc00+stage*0x100)
            before=bytes(image[site:site+8])
            original='\n'.join(f'{x.mnemonic} {x.op_str}' for x in decoder.disasm(before,site))
            if site in (0x24d8208,0x24d837c):
                # 中文说明：原首条LDR使用PC字面量，跳板改为相同绝对值后继续原加载。
                immediate=struct.unpack_from('<I',before)[0]&0xfff
                literal=struct.unpack_from('<I',image,site+8+immediate)[0]
                original=f'ldr r3,={literal}\nldrb r3,[r3,#0x5bc]'
            assembly=f'''push {{r0-r12,lr}}
                mrs r12,cpsr
                push {{r12,lr}}
                mov r0,#{stage}
                add r1,sp,#8
                bl #{functions['gfx_video_source_observe']}
                pop {{r12,lr}}
                msr cpsr_fs,r12
                pop {{r0-r12,lr}}
                {original}
                b #{site+8}'''
            body=bytes(assembler.asm(assembly,entry)[0]);image[entry:entry+len(body)]=body
            replacement=struct.pack('<2I',0xe51ff004,entry);image[site:site+8]=replacement
            hooks.append(dict(address=site,entry=entry,stage=stage,role=role,
                old_bytes=before.hex(),new_bytes=replacement.hex(),wrapper_bytes=len(body)))
        report['modules'].append(dict(name='video-source-trace',regions=regions,hooks=hooks,symbols=functions))
        report['source_trace']=dict(hooks=hooks,symbols=functions,events=[221,222,225,226,227,228,229,230,232,233]+(list(range(234,247)) if upstream else []),
            upstream=upstream,raw_gate=raw_gate,ready_trace=ready_trace,lightweight_trace=lightweight_trace,
            pool_observation=upstream,
            timing_base=0x2fee5d8,functional_baseline='v12',sensor_identity_mapping=False)
        if raw_gate:report['source_trace']['events']+=list(range(247,256))
        if ready_trace:report['source_trace']['events']+=list(range(259,264))
        struct.pack_into('<2I',init,0x4784,len(image),zlib.crc32(image))
        (selected/'ffboot.bin').write_bytes(image);(selected/'ffinit.bin').write_bytes(init)
        for path in [selected/'build-manifest.json',cache/'reports'/(profile+'-build.json')]:
            path.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print(json.dumps(dict(source_trace=profile,code_bytes=sum(s[4] for s in segments),
            hooks=len(hooks),state_bytes=sum(s[5] for s in segments if s[6]==6),new_camera_safety_checks=[])))
        return report
