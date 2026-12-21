# 固件下载

**[七牛 CDN 下载 v34（HTTP）](http://cdn.xlxs.top/gfx100s/firmware/gfx100s-2.13-full-v34.zip)** · **[GitHub 下载（HTTPS）](https://github.com/xlxsui/gfx100s-firmware/raw/refs/heads/main/firmware/gfx100s-2.13-full-v34.zip)** · [v34 测试结果](../docs/v34.md)

v34 完整版约 11.16 MiB，包含 RA／FC、脸眼优化、4K 59.94P／50P 和快速启动。与原厂策略对比，电脑离线回放中 340 张照片检出 **203 → 321 张**，快速换图命中 **3/24 → 21/24**，38 段有脸视频命中 **17 → 34 段**。

ZIP 的 SHA-256 为 `d7db342b79324826fa1b98db020d3db8741cb43f7a578eae31c51ba47aec308b`。

解压后把 `FFINIT.BIN` 和 `FFBOOT.BIN` 一起复制到 **exFAT** 卡根目录。按住后拨轮向内＋AF-ON 开机。详见[使用方法](../README.md)与[v34 测试](../docs/v34.md)。

[历史版 v25](gfx100s-2.13-full-v25.zip)。历史版 v24 可从 [GitHub](gfx100s-2.13-full-v24.zip) 或[七牛 CDN](http://cdn.xlxs.top/gfx100s/firmware/gfx100s-2.13-full-v24.zip)下载。
