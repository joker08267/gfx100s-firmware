"""中文模块说明：编译 v25 原厂眼搜索补搜、快速重采样与候选排序。"""

import json
import struct
import subprocess

from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM

from compile import elf_image


def link_eye(root, work, compiler, name, address, end, entry):
    """方法说明：在已登记的地址链接眼搜索组件并取得代码和符号。"""
    linker = work / f'{name}.ld'
    linker.write_text(f"""PHDRS {{ code PT_LOAD FLAGS(7); }}
SECTIONS {{
 .text {address:#x} : {{ *(.text*) *(.rodata*) *(.data*) *(.bss*) }} :code
 /DISCARD/ : {{ *(.ARM.exidx*) *(.comment*) *(.note*) }}
 ASSERT(ADDR(.text) + SIZEOF(.text) <= {end:#x}, "eye module exceeds reserved slot")
}}
""", 'utf8')
    elf = work / f'{name}.elf'
    source = root / 'src/eye_search' / f'{name}.c'
    subprocess.run([compiler, '--target=armv7-none-eabi', '-mcpu=cortex-a7', '-marm',
                    '-mfloat-abi=soft', '-O2', '-ffreestanding', '-fno-builtin',
                    '-nostdlib', '-fuse-ld=lld', '-DGFX100S_V25', f'-Wl,-T,{linker}',
                    f'-Wl,-e,{entry}', str(source), '-o', str(elf)], check=True)
    return elf_image(elf)


def install_eye(root, work, compiler, image):
    """方法说明：从源码生成眼搜索模块、写入排序模型并接回原厂眼结果调用位置。"""
    for name, start, end, entry in (
        ('native_eye_window36', 0x00898000, 0x00898400, 'gfx_native_eye_missing_retry'),
        ('native_eye_flow', 0x00899000, 0x0089D000, 'gfx_eye_resample'),
    ):
        data, segments, symbols = link_eye(root, work, compiler, name, start, end, entry)
        for _, offset, address, _, size, *_ in segments:
            image[address:address + size] = data[offset:offset + size]
        if name == 'native_eye_window36':
            retry = symbols[entry]
        else:
            model = json.loads((root / 'configs/eye-ranker.json').read_text('utf8'))
            model_bytes = bytes.fromhex(model['binary_hex'])
            address = symbols['gfx_eye_rank_model']
            image[address:address + len(model_bytes)] = model_bytes

    # 中文说明：补搜插在原厂返回前，保留原现场和已有眼点。
    bridge = 0x00898400
    asm = f"""
        push {{r0-r12, lr}}
        mrs r0, cpsr
        push {{r0, r1}}
        sub sp, sp, #8
        mov r0, r6
        mov r1, r8
        mov r2, r5
        mov r3, r7
        str r4, [sp]
        ldr r12, [sp, #28]
        str r12, [sp, #4]
        ldr r12, ={retry}
        blx r12
        add sp, sp, #8
        pop {{r0, r1}}
        msr cpsr_fs, r0
        pop {{r0-r12, lr}}
        mov r0, r3
        sub sp, fp, #0x1c
        b #0x025A7A18
    """
    code = bytes(Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(asm, bridge)[0])
    image[bridge:bridge + len(code)] = code
    struct.pack_into('<I', image, 0x025A796C, 0xE3A03024)
    struct.pack_into('<2I', image, 0x025A7A10, 0xE51FF004, bridge)
    for site, name in ((0x025A779C, 'gfx_eye_resample'), (0x025A7858, 'gfx_eye_select')):
        branch = 0xEB000000 | (((symbols[name] - site - 8) // 4) & 0xFFFFFF)
        struct.pack_into('<I', image, site, branch)
