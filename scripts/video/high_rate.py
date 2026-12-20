"""中文模块说明：在已通过录像的原生功能应用上加入独立高速分派和录像生命周期日志。"""
from copy import deepcopy
import json
from pathlib import Path
import struct
import subprocess
import zlib
import numpy as np
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from compile import elf_image
from .native_readout import NativeVideoReadoutBuild
from .cleanup import VideoLegacyCleanup


class HighRateVideoBuild:
    """中文类说明：复用原厂快速读出组与既有日志ABI，按独立模块生成可选应用源。"""

    def run(self, root, cache, source='ra-fc-xp4-af3-preprocess-native-runtime-v1', name=None, video_log=True, preserve_native_preview=False, extended_trace=False, frontend_control=False, stock_image_profiles=False, stage_trace=False, lightweight_trace=False, pause_record_log=False, compiler='clang'):
        """方法说明：组合59.94／50配置分派、独立表与录像观察接点，保留普通帧率表。"""
        name=name or 'ra-fc-xp4-af3-video-clean-native-runtime-v7'
        parent=cache/source/'selected'
        report=deepcopy(json.loads((cache/'reports'/(source+'-build.json')).read_text('utf8')))
        output=cache/name;selected=output/'selected';selected.mkdir(parents=True,exist_ok=True)
        parent=VideoLegacyCleanup().prepare(parent,output/'clean-baseline',report)
        source_image=(parent/'ffboot.bin').read_bytes()
        mode=NativeVideoReadoutBuild().run(parent,output/'modules/video-native-readout',report['modules'],
            application_minor=int(report.get('application_minor_bcd','0x13'),16),record_log=video_log,
            preserve_native_preview=preserve_native_preview)
        image=bytearray((Path(mode['output'])/'ffboot.bin').read_bytes())
        init=bytearray((Path(mode['output'])/'ffinit.bin').read_bytes())
        assembler=Ks(KS_ARCH_ARM,KS_MODE_ARM);decoder=Cs(CS_ARCH_ARM,CS_MODE_ARM)
        regions=[];hooks=[];symbols={}
        if video_log:
            folder=output/'modules/video-rate-trace';folder.mkdir(parents=True,exist_ok=True)
            linker=folder/'video-rate-trace.ld'
            linker.write_text('''/* 中文说明：独立录像代码与36字节计数状态。 */
    PHDRS { code PT_LOAD FLAGS(5); state PT_LOAD FLAGS(6); }
    SECTIONS {
     .text 0x0088E400 : { *(.text*) *(.rodata*) } :code
     .bss 0x0492A000 (NOLOAD) : { *(.bss*) *(COMMON) } :state
     /DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.note*) }
     ASSERT(SIZEOF(.text)<=0xC00,"录像日志代码越过跳板页")
     ASSERT(SIZEOF(.bss)<=0x1000,"录像计数越过独立状态页")
    }''','utf8')
            logger=next(m['symbols']['gfx_sd_log_emit'] for m in report['modules'] if 'gfx_sd_log_emit' in m.get('symbols',{}))
            log_init=next(m['symbols']['gfx_sd_log_init'] for m in report['modules'] if 'gfx_sd_log_init' in m.get('symbols',{}))
            log_symbols=next(m['symbols'] for m in report['modules'] if 'gfx_sdlog_ring' in m.get('symbols',{}))
            elf=folder/'video-rate-trace.elf'
            command=[compiler,'--target=armv7-none-eabi','-mcpu=cortex-a7','-marm','-mfloat-abi=soft','-Oz',
                '-ffreestanding','-fno-builtin','-nostdlib','-fuse-ld=lld',f'-DVIDEO_LOG_EMIT={logger}',
                f'-DVIDEO_MODE_STATE={mode["mode_state"]}','-Wl,-T,'+str(linker),
                str(root/'src/video/native_video_rate_trace.c'),'-o',str(elf)]
            command[1:1]=[f'-DVIDEO_LOG_RING={log_symbols["gfx_sdlog_ring"]}',
                f'-DVIDEO_LOG_NEXT={log_symbols["gfx_sdlog_next"]}',f'-DVIDEO_LOG_ACTIVE={log_symbols["gfx_sdlog_active"]}']
            if extended_trace:command[1:1]=['-DVIDEO_EXTENDED_TRACE=1']
            if frontend_control:command[1:1]=['-DVIDEO_FRONTEND_CONTROL=1']
            if stage_trace:command[1:1]=['-DVIDEO_STAGE_TRACE=1']
            if lightweight_trace:command[1:1]=['-DVIDEO_LIGHT_LOG=1']
            if pause_record_log: command[1:1]=['-DVIDEO_PAUSE_LOG=1']
            subprocess.run(command,check=True,capture_output=True)
            raw,segments,symbols=elf_image(elf)
            for _,offset,address,_,size,memory,flags,_ in segments:
                image[address:address+memory]=raw[offset:offset+size]+bytes(memory-size)
                regions.append(dict(address=address,file_bytes=size,memory_bytes=memory,flags=flags))
            # 中文说明：模式提交的日志入口换成纯RAM发布，沿用原厂函数与相同五参数ABI。
            mode_code=mode['regions'][0]
            start,size=mode_code['address'],mode_code['memory_bytes']
            mode_bytes=bytes(image[start:start+size])
            mode_bytes=mode_bytes.replace(struct.pack('<I',logger),struct.pack('<I',symbols['gfx_video_rate_mode_emit']))
            image[start:start+size]=mode_bytes
            mode['mode_log_function']=symbols['gfx_video_rate_mode_emit']
            for patch in mode['patches']:
                if patch['address']==start:
                    patch['after']=mode_bytes[:len(bytes.fromhex(patch['after']))].hex()
            for hook in mode['hooks']:
                if hook['address']==start:
                    hook['new_bytes']=mode_bytes[:len(bytes.fromhex(hook['new_bytes']))].hex()
            for index,(site,entry_stage,return_stage,role) in enumerate([
                    (0x01205218,0,1,'MVE控制发送与返回'),(0x01205324,None,2,'MVE回复与停止确认'),
                    (0x0120552C,None,3,'VPU空闲缓冲供给'),
                    (0x0120565C,None,5,'VPU输入帧归还'),(0x01205750,None,6,'VPU编码码流完成'),
                    (0x012C6A60,8,9,'原厂错误等级、编号与调用方')]):
                entry=0x0088F000+index*0x200;before=bytes(image[site:site+8])
                original='\n'.join(f'{x.mnemonic} {x.op_str}' for x in decoder.disasm(before,site))
                assembly='push {r3-r9,lr}\nmov r4,r0\nmov r5,r1\nmov r6,r2\nmov r7,lr\n'
                if entry_stage is not None:
                    if entry_stage==8:
                        assembly+=f'mov r3,r11\nmov r2,r7\nbl #{symbols["gfx_video_rate_error_capture"]}\n'
                    else:
                        assembly+=f'mov r3,r2\nmov r2,r1\nmov r1,r0\nmov r0,#{entry_stage}\nbl #{symbols["gfx_video_rate_observe"]}\n'
                assembly+=f'''mov r0,r4
                    mov r1,r5
                    mov r2,r6
                    ldr r3,[sp]
                    adr lr,returned
                    {original}
                    b #{site+8}
                returned:
                    mov r8,r0
                    mov r3,r5
                    mov r2,r4
                    mov r1,r0
                    mov r0,#{return_stage}
                    bl #{symbols['gfx_video_rate_observe']}
                    mov r0,r8
                    pop {{r3-r9,pc}}
                '''
                code=bytes(assembler.asm(assembly,entry)[0]);image[entry:entry+len(code)]=code
                replacement=struct.pack('<2I',0xe51ff004,entry);image[site:site+8]=replacement
                hooks.append(dict(address=site,old_bytes=before.hex(),new_bytes=replacement.hex(),entry=entry,role=role))
                (folder/(f'{site:08x}.S')).write_text('/* 中文说明：保留调用现场和原返回值，按原函数前后发出日志。 */\n'+assembly,'utf8')
            # 中文说明：输入包在原厂缓冲入口直接读取，固定字数发布RAM日志，覆盖高速3001通道。
            site=0x012053fc;entry=0x0089d000;before=bytes(image[site:site+8])
            original='\n'.join(f'{x.mnemonic} {x.op_str}' for x in decoder.disasm(before,site))
            assembly=f'''push {{r0-r3,r12,lr}}
                mov r3,r2
                mov r2,r1
                mov r1,r0
                mov r0,#11
                bl #{symbols['gfx_video_rate_observe']}
                pop {{r0-r3,r12,lr}}
                {original}
                b #{site+8}
            '''
            code=bytes(assembler.asm(assembly,entry)[0]);image[entry:entry+len(code)]=code
            replacement=struct.pack('<2I',0xe51ff004,entry);image[site:site+8]=replacement
            hooks.append(dict(address=site,old_bytes=before.hex(),new_bytes=replacement.hex(),entry=entry,role='实际VPU输入帧包提交'))
            regions.append(dict(address=entry,file_bytes=0x100,memory_bytes=0x100,flags=5))
            # 中文说明：v8观察两条SD分支上方的共同写入口，转发四寄存器＋两栈字；v7保留旧接口。
            site=0x011ec234 if preserve_native_preview else 0x011eba60
            entry=0x0089d100;before=bytes(image[site:site+8])
            original='\n'.join(f'{x.mnemonic} {x.op_str}' for x in decoder.disasm(before,site))
            assembly=f'''push {{r4-r11,lr}}
                sub sp,sp,#52
                add r4,sp,#88
                ldr r5,[r4]
                str r5,[sp]
                str r5,[sp,#40]
                ldr r5,[r4,#4]
                str r5,[sp,#4]
                str r5,[sp,#44]
                {"mov r5,#1" if preserve_native_preview else "ldr r5,[r4,#8]"}
                str r5,[sp,#8]
                str r5,[sp,#24]
                add r4,sp,#12
                stmia r4,{{r0-r2}}
                ldr r5,={symbols['gfx_video_rate_trace']}
                ldr r5,[r5]
                str r5,[sp,#28]
                ldr r5,=0x5c104
                ldr r5,[r5]
                str r5,[sp,#32]
                mov r6,r3
                mov r0,r4
                bl #{symbols['gfx_video_rate_sd_start']}
                ldmia r4,{{r0-r2}}
                mov r3,r6
                adr lr,sd_returned
                {original}
                b #{site+8}
            sd_returned:
                str r0,[sp,#36]
                mov r4,r0
                add r0,sp,#12
                bl #{symbols['gfx_video_rate_sd_done']}
                mov r0,r4
                add sp,sp,#52
                pop {{r4-r11,pc}}
            '''
            code=bytes(assembler.asm(assembly,entry)[0]);image[entry:entry+len(code)]=code
            replacement=struct.pack('<2I',0xe51ff004,entry);image[site:site+8]=replacement
            hooks.append(dict(address=site,old_bytes=before.hex(),new_bytes=replacement.hex(),entry=entry,role='SD实际扇区写入开始与完成'))
            sd_io=dict(site=site,stack_words=2 if preserve_native_preview else 3,
                original_push_words=8 if preserve_native_preview else 9,
                scope='common-sd-write' if preserve_native_preview else 'legacy-controller-transfer')
            regions[-1]['file_bytes']=0x200;regions[-1]['memory_bytes']=0x200
            if extended_trace:
                # 中文说明：观察调用独立保存全寄存器和条件码；原函数使用原来的SP、LR和参数。
                observations=[
                    (0x0233ba34,0x0088fc00,14,'原厂录像停止返回尾部'),
                    (0x0233b9c8,0x0088fd00,13,'原厂录像停止原因'),
                    (0x0233a534,0x0088fe00,15,'原厂录像错误状态通知'),
                    (0x012902ac,0x0088ff00,16,'首份4K缩放SDK RAM配置')]
                if stage_trace:observations.extend([
                    (0x022b7f98,0x0088f100,17,'4K缩放硬件提交前计时'),
                    (0x022b6be0,0x0088f300,18,'4K缩放完成回调计时'),
                    (0x021d5e74,0x0088f500,19,'图像参数查询实际编号与格式')])
                for site,entry,stage,role in observations:
                    before=bytes(image[site:site+8])
                    original='\n'.join(f'{x.mnemonic} {x.op_str}' for x in decoder.disasm(before,site))
                    value='mov r1,r4' if stage==14 else 'ldr r1,[sp,#8]'
                    argument='mov r2,fp' if stage==13 else 'ldr r2,[sp,#8]' if stage==14 else 'ldr r2,[sp,#12]'
                    if stage==19:argument+='\nldr r3,[sp,#16]\norr r2,r2,r3,lsl #8'
                    assembly=f'''push {{r0-r12,lr}}
                        mrs r12,cpsr
                        push {{r12,lr}}
                        mov r0,#{stage}
                        {value}
                        {argument}
                        mov r3,lr
                        bl #{symbols['gfx_video_rate_observe']}
                        pop {{r12,lr}}
                        msr cpsr_fs,r12
                        pop {{r0-r12,lr}}
                        {original}'''
                    if stage!=14:assembly+=f'\nb #{site+8}'
                    code=bytes(assembler.asm(assembly,entry)[0])
                    image[entry:entry+len(code)]=code
                    replacement=struct.pack('<2I',0xe51ff004,entry);image[site:site+8]=replacement
                    hooks.append(dict(address=site,old_bytes=before.hex(),new_bytes=replacement.hex(),entry=entry,
                        role=role,trace_stage=stage,wrapper_bytes=len(code),original_context=True))
            # 中文说明：录像格式初始化先启动既有日志任务，默认视频开机也保留GO之前的事件。
            init_site=0x01205840;before=bytes(image[init_site:init_site+8])
            original_init='\n'.join(f'{x.mnemonic} {x.op_str}' for x in decoder.disasm(before,init_site))
            entry=0x0088FF80
            code=bytes(assembler.asm(f'''push {{r0-r12,lr}}
                mrs r0,cpsr
                push {{r0,r1}}
                bl #{log_init}
                pop {{r0,r1}}
                msr cpsr_fs,r0
                pop {{r0-r12,lr}}
                {original_init}
                b #{init_site+8}
            ''',entry)[0]);image[entry:entry+len(code)]=code
            replacement=struct.pack('<2I',0xe51ff004,entry);image[init_site:init_site+8]=replacement
            hooks.append(dict(address=init_site,old_bytes=before.hex(),new_bytes=replacement.hex(),entry=entry,role='录像格式初始化启动既有日志任务'))
            regions.append(dict(address=0x0088F000,file_bytes=0x1000,memory_bytes=0x1000,flags=5))
        trace_regions=regions;trace_hooks=hooks
        regions=[];hooks=[]
        # 中文说明：独立克隆只替换高速几何、时序和传感器描述；保留4K处理分类与原厂模式身份。
        tables=[];query_hooks=[];slot=0
        original_image=bytes(image)
        selections=[(0x028DE98C,0x0492B000,256*12),(0x0283EE98,0x0492BC00,256*4)]
        if frontend_control:selections.append((0x0274BBB4,0x0492E000,256*12))
        for base,target,size in selections:
            for rate in [5,4]:
                data=bytearray(original_image[base:base+size])
                # 中文说明：保留快速模式自身的初始化分类；提交入口统一成4K身份后再选择这些独立行。
                for stock in range(0x5b,0x6b):
                    geometry=original_image[0x028DE98C+stock*12+1]
                    fast=(0x70 if geometry==5 else 0x6f) if rate==5 else 0x71
                    if base==0x0274BBB4:
                        # 中文说明：前端任务、模式组和启动标志与快速传感器组配套；4K处理分类仍由另一张表保留。
                        data[stock*12:stock*12+12]=data[fast*12:fast*12+12]
                        if stock_image_profiles:
                            # 中文说明：任务、启动标志和组2沿用已恢复供帧的版本，图像参数编号恢复原厂4K值。
                            data[stock*12+1]=original_image[base+stock*12+1]
                    elif size==256*12:
                        for field in [1,6]:data[stock*12+field]=data[fast*12+field]
                    else:data[stock*4:stock*4+4]=data[fast*4:fast*4+4]
                destination=target+(0x1000 if rate==4 else 0)
                image[destination:destination+size]=data
                regions.append(dict(address=destination,file_bytes=size,memory_bytes=size,flags=6))
                tables.append(dict(original=base,clone=destination,rate=rate,bytes=size))
            words=np.frombuffer(original_image,dtype='<u4')
            indices=np.flatnonzero(((words&0x0ff00000)==0x03000000)&
                ((((words>>16)&15)*4096+(words&4095))==(base&65535)))
            for index in indices:
                at=int(index)*4
                if not 0x01f29000<=at<0x028ed000:continue
                ins=list(decoder.disasm(original_image[at:at+8],at))
                if len(ins)!=2 or not ins[1].mnemonic.startswith('movt') or ins[1].op_str!=ins[0].op_str.split(',')[0]+f', #0x{base>>16:x}':continue
                condition=int(words[int(index)])>>28
                if int(words[int(index)+1])>>28!=condition:continue
                register=ins[0].op_str.split(',')[0];temps=[r for r in ['r0','r1','r2'] if r!=register][:2]
                first,second=temps;entry=0x0086A000+slot*0x80;slot+=1
                # 中文说明：带条件的MOVW／MOVT只在原条件满足时替换，保持超范围查询的原分支现场。
                inverses=['ne','eq','cc','cs','pl','mi','vc','vs','ls','hi','lt','ge','le','gt']
                prefix=f'b{inverses[condition]} #{at+8}\n' if condition<14 else ''
                assembly=prefix+f'''push {{{first},{second}}}
                    mrs {first},cpsr
                    push {{{first},{second}}}
                    ldr {second},={mode['mode_state']+0x86}
                    ldrb {second},[{second}]
                    ldr {register},={base}
                    cmp {second},#4
                    ldreq {register},={target+0x1000}
                    cmp {second},#5
                    ldreq {register},={target}
                    pop {{{first},{second}}}
                    msr cpsr_fs,{first}
                    pop {{{first},{second}}}
                    b #{at+8}
                '''
                code=bytes(assembler.asm(assembly,entry)[0]);image[entry:entry+len(code)]=code
                replacement=struct.pack('<2I',0xe51ff004,entry);image[at:at+8]=replacement
                query_hooks.append(dict(address=at,old_bytes=original_image[at:at+8].hex(),new_bytes=replacement.hex(),
                    entry=entry,register=register,original_table=base,clone_table=target,clone_50=target+0x1000,
                    condition=condition,role='按帧率选择独立读出配置表'))
        regions.append(dict(address=0x0086A000,file_bytes=slot*0x80,memory_bytes=slot*0x80,flags=5))
        hooks+=query_hooks
        retired_video_hooks=report.get('legacy_video_cleanup',[])
        for region in regions+trace_regions:
            at,size=region['address'],region['memory_bytes']
            if any(source_image[at:at+size]):raise ValueError(f'录像扩展区已有内容：{at:08X}')
            for module in report['modules']:
                for prior in module.get('regions',[]):
                    if at<prior['address']+prior['memory_bytes'] and prior['address']<at+size:
                        raise ValueError(f'录像扩展区与{module["name"]}重叠')
        ordered=sorted(regions+trace_regions,key=lambda r:r['address'])
        if any(a['address']+a['memory_bytes']>b['address'] for a,b in zip(ordered,ordered[1:])):
            raise ValueError('录像扩展区内部装载范围重叠')
        report['modules'].extend([dict(name='video-native-readout',regions=mode['regions'],hooks=mode['hooks']),
            dict(name='video-readout-tables',regions=regions,hooks=hooks)])
        if video_log:report['modules'].append(dict(name='video-rate-trace',regions=trace_regions,hooks=trace_hooks,symbols=symbols))
        struct.pack_into('<2I',init,0x4784,len(image),zlib.crc32(image))
        report.update(output=str(output/'sd'),source_profile=source,ffinit_crc_offset=0x4788,
            high_rate=dict(mode=mode,trace_symbols=symbols,events=list(range(170,220 if stage_trace else 218 if frontend_control else 209 if extended_trace else 195)),video_log=video_log,
                readout_kind='4k-processing-fast-frontend',
                tables=tables,query_hooks=query_hooks,retired_video_hooks=retired_video_hooks,
                sd_io=sd_io if video_log else None,extended_trace=extended_trace,
                observation_style='entry-and-tail' if extended_trace else 'baseline',frontend_control=frontend_control,
                stock_image_profiles=stock_image_profiles,stage_trace=stage_trace,lightweight_trace=lightweight_trace,pause_record_log=pause_record_log),new_camera_safety_checks=[],
            video_build_checks=['新增代码与状态区空白','新增区域与继承模块无重叠','新增区域内部无重叠'])
        report['diagnostic_only']=False
        report['profile'].update(name=name,description='原生完整功能＋4K59.94／50独立模式分派'+('与录像日志' if video_log else ''),
            modules=[m['name'] for m in report['modules']])
        (selected/'ffboot.bin').write_bytes(image);(selected/'ffinit.bin').write_bytes(init)
        for path in [selected/'build-manifest.json',cache/'reports'/(name+'-build.json')]:
            path.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print(json.dumps(dict(profile=name,trace_symbols=symbols,mode_state=hex(mode['mode_state']),
            hooks=len(hooks),regions=regions,new_camera_safety_checks=[]),ensure_ascii=False))
        return report
