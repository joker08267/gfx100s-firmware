"""中文模块说明：为快速半高RAW读出提供独立处理几何，沿用原厂图像处理与编码链。"""
from copy import deepcopy
import json
import struct
import zlib
from keystone import Ks,KS_ARCH_ARM,KS_MODE_ARM


class HighRateRawGeometryBuild:
    """中文类说明：按视频模式和帧率选用半高元数据，普通帧率继续读取原始表。"""

    def run(self,root,cache,parent='ra-fc-xp4-af3-video-clean-native-runtime-v7',name='ra-fc-xp4-af3-video-native-runtime-v7'):
        """方法说明：生成独立电脑候选，两个参数入口与288字节元数据各自登记。"""
        source=cache/parent/'selected';out=cache/name/'selected';out.mkdir(parents=True,exist_ok=True)
        report=deepcopy(json.loads((cache/'reports'/(parent+'-build.json')).read_text('utf8')))
        image=bytearray((source/'ffboot.bin').read_bytes());init=bytearray((source/'ffinit.bin').read_bytes())
        code=0x86d000;data=0x492d000;row=bytearray(image[0x2736868+2*0x120:0x2736868+3*0x120]);fields=[]
        vertical=[0x14,0x2c,0x34,0x3c,0x44,0x4c,0x54,0x5c,0x64,0x6c,0x74,0x7c,0x84,0x8c,0x94,0x9c,
                  0xa4,0xac,0xbc,0xc4,0xcc,0xd4,0xdc,0xe4,0xec,0xf4,0xfc,0x104,0x10c,0x114]
        for offset in vertical:
            old=struct.unpack_from('<I',row,offset)[0];new=old//2
            struct.pack_into('<I',row,offset,new);fields.append(dict(offset=hex(offset),old=old,new=new))
        state=report['high_rate']['mode']['mode_state'];assembler=Ks(KS_ARCH_ARM,KS_MODE_ARM)
        pointer=f'''push {{r1,r2}}
            mrs r1,cpsr
            push {{r1,r2}}
            ldr r3,=0x2736868
            cmp r0,#2
            bne done
            ldr r2,={state}
            ldrb r1,[r2]
            cmp r1,#0x5b
            blo done
            cmp r1,#0x6b
            bhs done
            ldrb r2,[r2,#0x86]
            cmp r2,#4
            ldreq r3,={data-0x240}
            cmp r2,#5
            ldreq r3,={data-0x240}
        done:
            pop {{r1,r2}}
            msr cpsr_fs,r1
            pop {{r1,r2}}
            b #0x2295cac'''
        height=f'''cmp r0,#4
            bne stock
            ldr r2,={state}
            ldrb r3,[r2]
            cmp r3,#0x5b
            blo stock
            cmp r3,#0x6b
            bhs stock
            ldrb r3,[r2,#0x86]
            cmp r3,#4
            beq fast
            cmp r3,#5
            bne stock
        fast:
            cmp r1,#0
            moveq r0,#556
            movne r0,#546
            bx lr
        stock:
            sub r0,r0,#1
            cmp r0,#6
            b #0x22acb3c'''
        regions=[dict(address=code,file_bytes=0x400,memory_bytes=0x400,flags=5),dict(address=data,file_bytes=len(row),memory_bytes=len(row),flags=6)]
        for region in regions:
            start=region['address'];end=start+region['memory_bytes']
            if any(image[start:end]):raise ValueError('扩展区已有内容')
            for m in report['modules']:
                for r in m.get('regions',[]):
                    if start<r['address']+r['memory_bytes'] and r['address']<end:raise ValueError('扩展区与已有模块重叠')
        hooks=[]
        for site,entry,asm,role in [(0x2295ca4,code,pointer,'快速RAW处理几何选择'),(0x22acb34,code+0x200,height,'快速RAW两条高度')]:
            original=bytes(image[site:site+8]);body=bytes(assembler.asm(asm,entry)[0]);image[entry:entry+len(body)]=body
            replacement=struct.pack('<2I',0xe51ff004,entry);image[site:site+8]=replacement
            hooks.append(dict(address=site,entry=entry,old_bytes=original.hex(),new_bytes=replacement.hex(),role=role))
        image[data:data+len(row)]=row
        report['modules'].append(dict(name='video-highrate-raw-geometry',regions=regions,hooks=hooks))
        report.update(source_profile=parent,output=str(out.parent/'sd'),raw_geometry=dict(table=data,code=code,fields=fields,
            frame_height=1088,first_rows=556,second_rows=546,mode_state=state),new_camera_safety_checks=[],
            raw_geometry_build_checks=['扩展代码与数据区空白','扩展区与继承模块无重叠'])
        report['profile'].update(name=name,modules=[m['name'] for m in report['modules']]);struct.pack_into('<2I',init,0x4784,len(image),zlib.crc32(image))
        for p,b in [(out/'ffboot.bin',image),(out/'ffinit.bin',init)]:p.write_bytes(b)
        for p in [out/'build-manifest.json',cache/'reports'/(name+'-build.json')]:p.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print(json.dumps(dict(profile=name,fields=fields,hooks=hooks,new_camera_safety_checks=[]),ensure_ascii=False));return report
