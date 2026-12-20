"""中文模块说明：补齐快速60P模式缺失的RAW双区域，复用原厂50P捕获布局。"""
import json
import struct
import zlib
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM


class VideoRawWindowsBuild:
    """中文类说明：为4K59.94P单独选用带有第7、8行的原厂捕获区域表。"""

    CODE = 0x0086f000
    DATA = 0x0492d200
    TABLE = 0x0275b1ec
    SITE = 0x0239aae4

    def run(self, root, cache, profile):
        """方法说明：按60P读出起始行生成区域，保留50P及普通视频的原表。"""
        selected = cache / profile / 'selected'
        report = json.loads((selected / 'build-manifest.json').read_text('utf8'))
        image = bytearray((selected / 'ffboot.bin').read_bytes())
        init = bytearray((selected / 'ffinit.bin').read_bytes())
        assembler = Ks(KS_ARCH_ARM, KS_MODE_ARM)
        original = bytes(assembler.asm('movw ip,#0xb1ec;movt ip,#0x275', self.SITE)[0])
        if image[self.SITE:self.SITE + 8] != original:
            raise ValueError('RAW区域表入口原指令不同')
        table = bytearray(image[self.TABLE:self.TABLE + 33 * 32])
        reference = list(struct.unpack_from('<8I', table, 9 * 32))
        rows = []
        for index in (7, 8):
            sensor = struct.unpack_from('<29H', image, 0x0275b60c + index * 58)
            row = reference.copy()
            # 中文说明：首区域覆盖顶部原始行，第二区域承接1108行图像；50P原布局在380行衔接。
            row[2] = sensor[7] - row[1]
            row[5] = sensor[7]
            row[6] = sensor[9]
            struct.pack_into('<8I', table, index * 32, *row)
            rows.append(dict(index=index, before=[0] * 8, after=row,
                             sensor_height=sensor[1], image_start=sensor[7], image_height=sensor[9]))
        state = report['high_rate']['mode']['mode_state']
        assembly = f'''push {{r1,r2}}
            mrs r1,cpsr
            push {{r1,r2}}
            ldr ip,={self.TABLE}
            cmp r0,#0x5b
            blo original
            cmp r0,#0x6b
            bhs original
            ldr r2,={state}
            ldrb r2,[r2,#0x86]
            cmp r2,#5
            ldreq ip,={self.DATA}
        original:
            pop {{r1,r2}}
            msr cpsr_fs,r1
            pop {{r1,r2}}
            b #{self.SITE + 8}'''
        code = bytes(assembler.asm(assembly, self.CODE)[0])
        regions = [dict(address=self.CODE, file_bytes=len(code), memory_bytes=0x100, flags=5),
                   dict(address=self.DATA, file_bytes=len(table), memory_bytes=len(table), flags=6)]
        for region in regions:
            at, size = region['address'], region['memory_bytes']
            if any(image[at:at + size]):
                raise ValueError('RAW区域代码或表槽已有内容')
            for module in report['modules']:
                for inherited in module.get('regions', []):
                    if at < inherited['address'] + inherited['memory_bytes'] and inherited['address'] < at + size:
                        raise ValueError('RAW区域模块与继承模块重叠')
        replacement = struct.pack('<2I', 0xe51ff004, self.CODE)
        image[self.SITE:self.SITE + 8] = replacement
        image[self.CODE:self.CODE + len(code)] = code
        image[self.DATA:self.DATA + len(table)] = table
        report['modules'].append(dict(name='video-raw-windows', regions=regions, hooks=[
            dict(address=self.SITE, entry=self.CODE, old_bytes=original.hex(),
                 new_bytes=replacement.hex(), role='4K60P补齐RAW双区域表')]))
        report['profile']['modules'] = [m['name'] for m in report['modules']]
        report['raw_windows'] = dict(code=self.CODE, table=self.DATA, original_table=self.TABLE, rows=rows,
                                     reference_row=9, scope='4K逻辑模式且帧率枚举5',
                                     build_checks=['接点原指令', '代码和数据槽空白', '与继承模块范围'],
                                     new_camera_safety_checks=[])
        struct.pack_into('<2I', init, 0x4784, len(image), zlib.crc32(image))
        (selected / 'ffboot.bin').write_bytes(image)
        (selected / 'ffinit.bin').write_bytes(init)
        for path in (selected / 'build-manifest.json', cache / 'reports' / (profile + '-build.json')):
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf8')
        print(json.dumps(dict(profile=profile, raw_windows=rows, new_camera_safety_checks=[])))
        return report
