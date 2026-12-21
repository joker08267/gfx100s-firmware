# GFX100S 2.13 视频读出与 Open Gate 研究

这里收录 [@DearShokaku](https://github.com/DearShokaku) 在 [PR #1](https://github.com/xlxsui/gfx100s-firmware/pull/1) 中贡献的离线分析脚本、研究记录和测试。v34 的用户功能与下载见[项目首页](../../README.md)。

## 从哪里开始

1. [核对读出模式](docs/视频读出与采集缓冲.md)。普通 4K 模式 `0x5B` 的工作区为 3868 × 2176，4:3 候选模式 `0xA1` 为 3882 × 2912。
2. [计算单槽容量](docs/普通取景与4K帧缓冲.md)。按每行 8192 字节计算，2912 行需要 23,855,104 字节。普通 4K 选中槽可用 19,242,880 字节，缺口为 4,612,224 字节。
3. [追踪帧槽交接](docs/就绪槽与录像事件交接.md)和[编码回调](docs/编码回调与YC槽轮转.md)。后续真机验证要把传感器读出、ISP 取行和录像器收到的画面对到同一帧。

## 复现

在**仓库根目录**运行。准备自己的 GFX100S 2.13 原厂 DAT，下面的路径与 [v34 构建](../../docs/v34.md#构建与验证)一致。各专题文档中的示例路径可换成本机文件位置。

```sh
python research/video/scripts/inspect_video_readout.py --dat inputs/2.13/GXUP0004.DAT --mode 0x5B --mode 0xA1
python research/video/scripts/inspect_video_readout.py --dat inputs/2.13/GXUP0004.DAT --movie-scenarios
python research/video/scripts/inspect_video_readout.py --dat inputs/2.13/GXUP0004.DAT --capture-layout
```

两组单元测试均可直接运行。ARM 回放依赖见 [requirements-dev.txt](../../requirements-dev.txt)，涉及 RASC 的实验按专题说明准备 `third_party/rasc-devkit` 或传入 `--rasc-src`。

```sh
python -m unittest discover -s tests -v
python -m unittest discover -s research/video/tests -v
```

[离线脚本](scripts/) · [研究测试](tests/) · [固件构建使用的视频模块](../../scripts/video/)

## 研究文档

### 传感器、取景与采集

- [取景转录像时序与裁切](docs/取景转录像时序与裁切.md)
- [录像预设提交与首帧RAW](docs/录像预设提交与首帧RAW.md)
- [显示退出与传感器预设回读](docs/显示退出与传感器预设回读.md)
- [普通取景与4K帧缓冲](docs/普通取景与4K帧缓冲.md)
- [窗口回读与双槽末行核验](docs/窗口回读与双槽末行核验.md)
- [视频读出与采集缓冲](docs/视频读出与采集缓冲.md)
- [视频读出时序与帧率限制](docs/视频读出时序与帧率限制.md)

### RAW 帧槽与 ISP 处理

- [A1原始帧与录像交接](docs/A1原始帧与录像交接.md)
- [A1录像槽双帧行号核验](docs/A1录像槽双帧行号核验.md)
- [CCDIF异常回报与录像选槽](docs/CCDIF异常回报与录像选槽.md)
- [IIFP地址与同槽参数表](docs/IIFP地址与同槽参数表.md)
- [ISP双段完成与跨轮归还](docs/ISP双段完成与跨轮归还.md)
- [RAW中断与同槽复用](docs/RAW中断与同槽复用.md)
- [RAW主面与四行差值](docs/RAW主面与四行差值.md)
- [全高RAW外框与ISP取行](docs/全高RAW外框与ISP取行.md)
- [就绪槽与录像事件交接](docs/就绪槽与录像事件交接.md)
- [录像任务阻塞与RAW复用](docs/录像任务阻塞与RAW复用.md)
- [录像类别与六槽ISP轮转](docs/录像类别与六槽ISP轮转.md)
- [机内录像ISP分段与工作区](docs/机内录像ISP分段与工作区.md)

### 录像器与编码输入

- [RASC编码器可见高度核验](docs/RASC编码器可见高度核验.md)
- [RECC设备提交与录像槽归还](docs/RECC设备提交与录像槽归还.md)
- [编码器输入与末行核验](docs/编码器输入与末行核验.md)
- [编码回调与YC槽轮转](docs/编码回调与YC槽轮转.md)
- [编码级别与MOV封装](docs/编码级别与MOV封装.md)

### AVC 数据读取与任务调度

- [AVC四核空闲与输入归还](docs/AVC四核空闲与输入归还.md)
- [AVC控制寄存器与源读返回](docs/AVC控制寄存器与源读返回.md)
- [AVC源忙位与四核预取](docs/AVC源忙位与四核预取.md)
- [AVC源控制位与末组汇合](docs/AVC源控制位与末组汇合.md)
- [AVC源读中断与同槽时序](docs/AVC源读中断与同槽时序.md)
- [AVC源队列与末列交接](docs/AVC源队列与末列交接.md)
- [AVC系统控制与主核通知](docs/AVC系统控制与主核通知.md)
- [AVC诊断时钟与输入回单](docs/AVC诊断时钟与输入回单.md)
- [AVC读返回与启动写入追踪](docs/AVC读返回与启动写入追踪.md)
- [AVC输入回单的发送条件](docs/AVC输入回单的发送条件.md)

### AVC 条带、宏块与末行验证

- [AVC切片与末行核验](docs/AVC切片与末行核验.md)
- [AVC列进度与SDMA汇合](docs/AVC列进度与SDMA汇合.md)
- [AVC参数集与MOV尺寸核验](docs/AVC参数集与MOV尺寸核验.md)
- [AVC四条SDMA队列与末行](docs/AVC四条SDMA队列与末行.md)
- [AVC宏块信息与TRF唤醒](docs/AVC宏块信息与TRF唤醒.md)
- [AVC宏块信息归还与列进度](docs/AVC宏块信息归还与列进度.md)
- [AVC末列记录与TRF交接](docs/AVC末列记录与TRF交接.md)
- [AVC末组源地址与同槽复用](docs/AVC末组源地址与同槽复用.md)
- [AVC末行编码与B8状态](docs/AVC末行编码与B8状态.md)
- [AVC条带就绪与源读](docs/AVC条带就绪与源读.md)
- [AVC条带统计与总线采样](docs/AVC条带统计与总线采样.md)
- [AVC组90与91的任务交接](docs/AVC组90与91的任务交接.md)
