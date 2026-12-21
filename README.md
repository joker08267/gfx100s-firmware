# GFX100S：人眼对焦优化与 4K 59.94P／50P

给初代 **FUJIFILM GFX100S（原厂固件 2.13）** 优化原厂人脸／人眼检测并加入 4K 59.94P／50P 视频，同时保留 REALA ACE、FORTE CHROME。从 SD 卡启动后即可使用。

**[七牛 CDN 下载 v34（HTTP）](http://cdn.xlxs.top/gfx100s/firmware/gfx100s-2.13-full-v34.zip)** · **[GitHub 下载（HTTPS）](https://github.com/xlxsui/gfx100s-firmware/raw/refs/heads/main/firmware/gfx100s-2.13-full-v34.zip)** · [v34 测试结果](docs/v34.md)

v34 完整版约 11.16 MiB，包含 RA／FC、脸眼优化、4K 59.94P／50P 和快速启动。新增第四窗眼点辅助找脸和换人重捕。离线跟踪状态下快速换图命中从 15/24 提升至 23/24，视频中断从 27 次增加到 32 次。

ZIP 的 SHA-256 为 `d7db342b79324826fa1b98db020d3db8741cb43f7a578eae31c51ba47aec308b`。

**SD扩展启动只使用exFAT格式的SD卡。** FAT32已有菜单自行翻页、进入菜单卡死的反馈，改为exFAT并重新复制同一包的两个BIN后恢复正常。格式化前请备份卡内文件，操作见[SD卡准备](docs/SD卡准备.md)。

## 装上后有什么变化？

| 功能 | 使用时的变化 |
| --- | --- |
| **REALA ACE（RA）** | 在胶片模拟菜单里直接选择；接入菜单／Q 图标、说明、肩屏、取景及回放等显示入口 |
| **FORTE CHROME（FC）** | 新增另一种胶片风格，接入拍摄成像、菜单／Q、肩屏、取景与回放；成像使用本项目拟合的曲线、矩阵和 LUT |
| **人脸全图优化＋AF三窗** | 优化原厂 XP4 检测输入，在 AF 点附近分三档裁切放大补搜，再回映原图坐标 |
| **4K 59.94P／50P** | 加入高帧率视频路径；v23 已有真机录像，v25 暂停录像诊断写卡并通过 3,920 帧模拟器回归 |
| **更容易找回缺失的眼睛** | 调整脸内搜索范围，一只眼没有找到时追加局部搜索；固定样本中找到的眼点由 288 个增加到 313 个 |
| **减少眼搜索计算量** | 复用旋转和坐标计算，零滚转时直接采样；同组 ARM 指令量减少约 66.6% |
| **沿用相机的检测设置** | 继续使用原厂人脸／人眼开关、自动选眼、左眼／右眼优先，以及原厂 AF 与镜头控制 |
| **SD 快速启动** | 使用 FujiMod Fast 加载；已有本机约十几秒进入取景的反馈 |

FC 的 Q 图标已调整为与原厂同位置对齐，见[前后对照](docs/FC图标尺寸修复.md)。

RA／FC 的显示接入、成像对照与接续事项见[功能与测试状态](docs/功能与测试状态.md)。

## 眼睛搜索提升了多少？

对同一组 **200 张照片、347 只可见睁眼**，固定输入和脸框，执行原厂与优化后的 ARM 眼搜索代码：

| 对比项 | 原厂 | 完整版 | 变化 |
| --- | ---: | ---: | ---: |
| 找到眼点数／347 | 288 | **313** | **增加 25 个** |
| 参考眼落入 AF 区域数／347 | 247 | **262** | **增加 15 个** |
| 整组 ARM 指令量 | 139.55 百万 | **46.63 百万** | **减少约 66.6%** |
| 局部双眼搜索中位耗时 | 0.306 ms | **0.053 ms** | **每次节省 0.253 ms，减少 82.7%** |
| 局部双眼搜索 P95 耗时 | 0.402 ms | **0.099 ms** | **节省 0.303 ms，减少 75.4%** |

找到眼点数统计算法返回坐标的眼位；“参考眼落入 AF 区域”进一步统计对焦小框是否覆盖人工标注的眼位。耗时在电脑 QEMU Cortex-A7 环境测量，范围为给定脸框后的双眼搜索核；相机整轮 AF 还包含找脸、调度与镜头动作。

主要收益来自**缺眼补搜**和**快速采样**，另加入轻量整数模型辅助挑选眼睛候选。原厂 XP4 检测器继续工作，新增全图输入优化与 AF 三窗补搜；眼搜索优化处理脸框内的眼睛。详细方法、分组及逐案结果见[眼搜索优化](docs/眼搜索优化.md)。

## 怎么使用？

1. 在相机中确认机型为 **GFX100S**、原厂固件为 **2.13**，下载上面的完整版压缩包。
2. 相机关机、读写灯熄灭后取卡。将SD卡格式化为 **exFAT**（格式化前先备份卡内文件），将压缩包里的 **`FFINIT.BIN` 和 `FFBOOT.BIN` 两个文件复制到卡根目录**。
3. 将卡放入已实测成功的测试卡槽。**同时按住后拨轮（向内按下）和 AF-ON，再开机，出现画面后松开。**
4. 打开“图像画质设置 → 胶片模拟”，即可选择 **REALA ACE** 或 **FORTE CHROME**。按原厂菜单开启人脸／人眼检测即可使用眼搜索优化。视频菜单可选择 4K 59.94P／50P。
5. 结束后关机。下次普通开机使用机内安装的原厂固件；再次使用扩展功能时重复组合键启动。

完整版会在 SD 卡写入 AF 诊断日志。反馈问题时，请注明 **v34**、操作步骤、问题表现及相关日志。

```mermaid
flowchart LR
    card["复制两个 BIN 到 exFAT 卡根目录"] --> boot["后拨轮向内＋AF-ON 开机"]
    boot --> full["进入完整版"]
    full --> film["菜单选择 RA／FC"]
    full --> eye["原厂检测设置＋脸眼优化"]
    full --> video["4K 59.94P／50P"]
    full --> shutdown["关机"]
    shutdown --> normal["普通开机：机内原厂固件"]
    classDef files fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef action fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef feature fill:#dcfce7,stroke:#16a34a,color:#14532d
    class card files
    class boot,shutdown action
    class full,film,eye,video,normal feature
```

蓝色：SD 文件；黄色：操作；绿色：功能与启动结果。

## 源码与构建

通过 [v34 构建入口](scripts/build_v34.py) 从原厂 DAT 重建。详见 [v34 构建与测试](docs/v34.md) 和 [XP4 算法仓库](https://github.com/xlxsui/fuji-xp4-face)。

### 历史构建入口

旧版 0.1.2-preview 构建使用 **Python 3.10 或更新版本**。把 GFX100S 2.13 原厂 `GXUP0004.DAT` 放入 `inputs/`，在项目目录运行：

```powershell
python scripts/build.py --dat inputs/GXUP0004.DAT
python scripts/package.py
```

默认启用全部功能和 Fast 加载，双文件输出在 `sd/ra-fc-eye/`，完整版压缩包输出在 `dist/`。普通构建使用 Python 标准库。开发用模块开关、ARM／C 源码修改和测试命令见[构建说明](docs/构建说明.md)。

源码包含 RA／FC 界面与成像接点、原厂眼搜索优化 C 代码、SD 加载和打包工具。来源与许可见 [UPSTREAM.md](UPSTREAM.md)、[资源来源](assets/README.md)及 [LICENSE](LICENSE)；版本变化见 [CHANGELOG.md](CHANGELOG.md)。
