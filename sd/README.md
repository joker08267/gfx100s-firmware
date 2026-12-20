# SD 构建输出

当前 v25 源码输出在 `v25/`。从原厂 DAT 重建的命令见 [v25 交接](../docs/v25交接.md)。

以下为历史 0.1.2-preview 构建。

默认完整版输出在 `ra-fc-eye/`，包含 RA、FC、眼搜索优化、AF 日志和快速加载。把其中 `FFINIT.BIN` 与 `FFBOOT.BIN` 复制到 **exFAT** 卡根目录，启动步骤见项目 README。

`manifest.json` 记录版本与实际模块。开发时指定其他配置会输出到对应子目录；对外下载统一提供完整版。
