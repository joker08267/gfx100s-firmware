"""中文模块说明：从原厂 DAT 和已移植脸眼配方重建 v25 高帧率 SD 包。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from eye_v25 import install_eye
from gfx_sd.image import FirmwareImage
from gfx_sd.loader import SdLoader
from gfx_sd.packing import PackedImage
from video.high_rate import HighRateVideoBuild
from video.raw_capture import VideoRawCaptureBuild
from video.raw_geometry import HighRateRawGeometryBuild
from video.raw_ready import VideoRawReadyBuild
from video.raw_reference import VideoRawReferenceBuild
from video.raw_windows import VideoRawWindowsBuild
from video.source_trace import VideoSourceTraceBuild


def prepare_baseline(dat, native_dat, cache, compiler):
    """方法说明：还原 2.13 启动区、2.12 应用及已验证的脸眼和胶片接入。"""
    config = json.loads((ROOT / 'configs/gfx100s-2.13.json').read_text('utf8'))
    assets = ROOT / 'assets/v25'
    recipe = json.loads((assets / 'baseline.json').read_text('utf8'))
    native_config = dict(config, firmware='2.12', source_bytes=recipe['native_dat_bytes'],
                         source_sha256=recipe['native_dat_sha256'])
    firmware = FirmwareImage(dat, config)
    native = FirmwareImage(native_dat, native_config)
    image = firmware.ram()
    regions = [row for row in config['regions'] if row['address'] not in recipe['retain_213_addresses']]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for address, data in pool.map(native.extract, regions):
            image[address:address + len(data)] = data
    image.extend(bytes(recipe['ram_bytes'] - len(image)))
    with gzip.open(assets / 'baseline-edits.json.gz', 'rt', encoding='utf8') as stream:
        for address, editable_bytes in json.load(stream):
            data = bytes.fromhex(editable_bytes)
            image[address:address + len(data)] = data
    install_eye(ROOT, cache, compiler, image)
    loader = SdLoader(ROOT, config)
    baseline = cache / 'baseline' / 'selected'
    baseline.mkdir(parents=True)
    (baseline / 'ffboot.bin').write_bytes(image)
    (baseline / 'ffinit.bin').write_bytes(loader.build(firmware.data, image))
    manifest = dict(profile=recipe['profile'], modules=recipe['modules'],
                    application_minor_bcd=recipe['application_minor_bcd'], ffinit_crc_offset=0x4788)
    (cache / 'reports').mkdir()
    report = json.dumps(manifest, ensure_ascii=False, indent=2)
    (baseline / 'build-manifest.json').write_text(report, 'utf8')
    (cache / 'reports/baseline-build.json').write_text(report, 'utf8')
    return loader


def build(dat, native_dat, output, compiler, *, revision="v25", apply_features=None):
    """方法说明：编译录像模块，组合快速读出、源槽交接和 RAW 区域并生成两个 BIN。"""
    output = output.resolve()
    with TemporaryDirectory(prefix='gfx100s-v25-') as workspace:
        cache = Path(workspace)
        loader = prepare_baseline(dat, native_dat, cache, compiler)
        HighRateVideoBuild().run(ROOT, cache, 'baseline', 'readout',
                                 preserve_native_preview=True, extended_trace=True,
                                 frontend_control=True, stock_image_profiles=True,
                                 stage_trace=True, lightweight_trace=True,
                                 pause_record_log=True, compiler=compiler)
        profile = 'v25'
        HighRateRawGeometryBuild().run(ROOT, cache, 'readout', profile)
        VideoSourceTraceBuild().run(ROOT, cache, profile, upstream=True, raw_gate=True,
                                    ready_trace=True, lightweight_trace=True, compiler=compiler)
        VideoRawReadyBuild().run(ROOT, cache, profile, ring_allocation=True, compiler=compiler)
        VideoRawReferenceBuild().run(ROOT, cache, profile, pin_transfer=True)
        VideoRawCaptureBuild().run(ROOT, cache, profile, all_callbacks=True, compiler=compiler)
        VideoRawWindowsBuild().run(ROOT, cache, profile)

        selected = cache / profile / 'selected'
        boot = (selected / 'ffboot.bin').read_bytes()
        if apply_features:
            boot = apply_features(ROOT, cache, compiler, boot)
        init = bytearray((selected / 'ffinit.bin').read_bytes())
        # 中文说明：沿用 v25 已验证的快速读卡和还原工作区。
        struct.pack_into('<I', init, 0x478C, 0x0A300000)
        init, boot, stage = PackedImage(ROOT).pack(init, boot)
        init = loader.fast(init, stage)
        output.mkdir(parents=True, exist_ok=True)
        (output / 'FFINIT.BIN').write_bytes(init)
        (output / 'FFBOOT.BIN').write_bytes(boot)
    print(json.dumps(dict(version=revision, output=str(output), FFINIT=len(init), FFBOOT=len(boot)),
                     ensure_ascii=False))


def main(revision="v25", apply_features=None):
    """方法说明：从命令行读取两个原厂固件版本及 ARM Clang 路径。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dat', required=True, type=Path, help='GFX100S 2.13 原厂 DAT')
    parser.add_argument('--native-dat', required=True, type=Path, help='GFX100S 2.12 原厂 DAT')
    parser.add_argument('--output', type=Path, default=ROOT / 'sd' / revision)
    parser.add_argument('--clang', default='clang', help='支持 ARMv7 和 LLD 的 Clang')
    args = parser.parse_args()
    build(args.dat, args.native_dat, args.output, args.clang, revision=revision, apply_features=apply_features)


if __name__ == '__main__':
    main()
