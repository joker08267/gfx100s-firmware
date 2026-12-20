"""中文模块说明：按录像帧率选择完整原厂快速读出组，保留普通帧率的原配置。"""

import json
from pathlib import Path
import struct
import zlib

from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM


class NativeVideoReadoutBuild:
    """中文类说明：在原厂模式提交入口分派高速请求，并复用后台轻量日志记录模式转换。"""

    CODE = 0x0088E000
    CAPACITY = 0x400
    SITE = 0x02375AB4

    def run(self, baseline: Path, output: Path, modules: list, application_minor=0x13, record_log=True, preserve_native_preview=False) -> dict:
        """方法说明：增加50／59.94菜单允许项及完整模式分派，输出独立SD派生映像。"""
        boot = bytearray((baseline/'ffboot.bin').read_bytes())
        init = bytearray((baseline/'ffinit.bin').read_bytes())
        site=0x0237598C if application_minor==0x12 else self.SITE
        mode_state=0x033CF428 if application_minor==0x12 else 0x033CF4E8
        original = bytes.fromhex('f04b2de91cb08de2')
        if boot[site:site+8] != original:
            raise ValueError('录像模式提交入口与所选原厂应用指令不同')
        if any(boot[self.CODE:self.CODE+self.CAPACITY]):
            raise ValueError('录像模式代码槽已有内容')
        for module in modules:
            for region in module.get('regions', []):
                if self.CODE < region['address']+region['memory_bytes'] and region['address'] < self.CODE+self.CAPACITY:
                    raise ValueError('录像模式代码槽与已选模块重叠')
        log = next((m.get('symbols',{}).get('gfx_sd_log_emit') for m in modules
                    if m.get('symbols',{}).get('gfx_sd_log_emit')), None) if record_log else None
        active = next((m.get('symbols',{}).get('gfx_sdlog_active') for m in modules
                       if m.get('symbols',{}).get('gfx_sdlog_active')), None)
        # 中文说明：模式数据和传感器寄存器表全部保留原厂字节，只分派高帧率提交。
        asm = f'''
            push {{r0-r5,r12,lr}}
            mrs r5, cpsr
            ldrb r1, [r0]
            mov r2, r1
            ldr r12, ={mode_state}
            ldrb r3, [r12, #0x86]
            cmp r3, #5
            bne normalize50
            cmp r1, #0x6f
            moveq r2, #0x5b
            cmp r1, #0x70
            moveq r2, #0x5f
            b normalized
        normalize50:
            cmp r3, #4
            bne normalized
            cmp r1, #0x71
            moveq r2, #0x5c
        normalized:
        '''
        if preserve_native_preview:
            # 中文说明：快速逻辑模式用于原厂预览；正式4K录像由原厂自行切换到4K身份。
            asm = asm[:asm.index('            cmp r3, #5')]
        asm += 'strb r2, [r0]\n'
        if log:
            # 中文说明：模式变化和该模式首次实际转换各记一次；普通重复提交不触发后台日志。
            asm += f'''
                ldr r0, ={active}
                ldr r0, [r0]
                cmp r0, #0
                beq done
                orr r4, r2, r3, lsl #8
                ldr r0, ={self.CODE+self.CAPACITY-4}
                ldr r12, [r0]
                uxth r0, r12
                cmp r4, r0
                bne changed
                cmp r1, r2
                beq done
                tst r12, #0x10000
                bne done
            changed:
                cmp r1, r2
                orrne r4, r4, #0x10000
                ldr r0, ={self.CODE+self.CAPACITY-4}
                str r4, [r0]
                sub sp, sp, #8
                str r12, [sp]
                mov r0, #120
                ldr r12, ={log}
                blx r12
                add sp, sp, #8
            '''
        asm += f'''
        done:
            msr cpsr_fs, r5
            pop {{r0-r5,r12,lr}}
            push {{r4-r9,fp,lr}}
            add fp, sp, #0x1c
            b #{site+8}
        '''
        assembler = Ks(KS_ARCH_ARM, KS_MODE_ARM)
        code = bytes(assembler.asm(asm, self.CODE)[0])
        if len(code)>self.CAPACITY-4:
            raise ValueError('录像分派代码超过独立1KiB槽')
        boot[self.CODE:self.CODE+len(code)] = code
        branch = struct.pack('<2I',0xE51FF004,self.CODE)
        boot[site:site+8] = branch
        patches = [dict(address=site,before=original.hex(),after=branch.hex(),role='按帧率提交完整原厂快速组'),
                   dict(address=self.CODE,before=bytes(len(code)).hex(),after=code.hex(),role='录像分派和转换日志')]
        for col, old, new in ((9,2,4),(10,3,5)):
            address=0x01418764+44+col*4
            before=struct.pack('<I',old);after=struct.pack('<I',new)
            if boot[address:address+4]!=before:
                raise ValueError('视频允许项与所选原厂应用原值不同')
            boot[address:address+4]=after
            patches.append(dict(address=address,before=before.hex(),after=after.hex(),role=f'UHD帧率允许项{new}'))
        manifest=json.loads((baseline/'build-manifest.json').read_text('utf8'))
        crc=manifest.get('ffinit_crc_offset',0x4788);struct.pack_into('<I',init,crc,zlib.crc32(boot))
        output.mkdir(parents=True,exist_ok=True)
        (output/'ffboot.bin').write_bytes(boot);(output/'ffinit.bin').write_bytes(init)
        (output/'video-native-readout.S').write_text('/* 中文说明：按帧率分派原厂模式，普通帧率沿原路。 */\n'+asm,'utf8')
        report=dict(model='GFX100S',firmware=f'2.{application_minor:02x}',baseline=str(baseline),output=str(output),
                    ffinit_crc_offset=crc,patches=patches,log_event=120,log_function=log,log_active=active,
                    mode_state=mode_state,site=site,application_minor_bcd=hex(application_minor),complete_modes=False,
                    preserve_native_preview=preserve_native_preview,
                    regions=[dict(address=self.CODE,memory_bytes=self.CAPACITY,file_bytes=self.CAPACITY,role='按帧率分派原厂读出')],
                    hooks=[dict(address=p['address'],old_bytes=p['before'],new_bytes=p['after'],role=p['role']) for p in patches],
                    new_camera_safety_checks=[],build_checks=['所选原厂应用模式提交入口原指令','1KiB代码空白、容量及模块范围','两个帧率允许项原值'])
        (output/'build-manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
        return report
