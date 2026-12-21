"""中文模块说明：复用 v25 录像和眼搜索，编译并装入 v34 的 XP4 检测调度。"""
import json
import subprocess

from build_v25 import main
from compile import elf_image


def install_detection(root, cache, compiler, boot):
    """根据 v34 固定布局重建两个 ARM 代码段，迁移原厂引用并应用接点和启动日志差分。"""
    assets = root / 'assets/v34'
    source = root / 'src/face_detection'
    config = json.loads((assets / 'gfx100s-2.13-runtime.json').read_text('utf8'))
    layout = json.loads((assets / 'layout.json').read_text('utf8'))
    flags = [compiler, '--target=armv7-none-eabi', '-mcpu=cortex-a7', '-marm', '-mfloat-abi=soft',
             '-ffreestanding', '-fno-builtin', '-fno-stack-protector']
    flags.extend('-D' + item for item in config['defines'])
    runtime = cache / 'af3-runtime.o'
    subprocess.run([*flags, '-Os', '-c', source / 'native_xp4_af3_runtime.c', '-o', runtime], check=True)
    sources = [source / f'native_xp4_{name}.c' for name in ('af3', '170', 'af3_live', 'af3_geometry')]
    elf = cache / 'af3.elf'
    subprocess.run([*flags, '-O2', '-nostdlib', '-fuse-ld=lld', '-Wl,-T,' + str(assets / 'af3.ld'),
                    '-Wl,-e,gfx_af3_native_init', *sources, runtime, '-o', elf], check=True)
    raw, segments, _ = elf_image(elf)
    image = bytearray(boot)
    for _, offset, address, _, size, *_ in segments:
        if size:
            image[address:address + size] = raw[offset:offset + size]
    for address, original, updated in layout['relocations']:
        if image[address:address + 4] != bytes.fromhex(original):
            raise ValueError(f'原厂引用位置变化，请重新定位 0x{address:08X}')
        image[address:address + 4] = bytes.fromhex(updated)
    for address, value in layout['edits']:
        data = bytes.fromhex(value)
        image[address:address + len(data)] = data
    return image


if __name__ == '__main__':
    main('v34', install_detection)
