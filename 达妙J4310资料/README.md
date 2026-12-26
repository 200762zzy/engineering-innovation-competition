# 达妙 DM-J4310-2EC V1.2（24 V）资料入口

> 用途：在本机或仓库右侧文件树中直接打开资料；具体参数与核对过程见[参数与调试流水](../文档/22-达妙DM-J4310-2EC-V1.2参数与调试流水.md)。整理于 2026-12-26。尚未读取电机实物或上机测试。

## 先看什么

| 需求 | 本仓库文件 | 上游原版 |
| --- | --- | --- |
| 核对 24 V 版规格、接线、协议、保护 | [V1.2 使用说明书 V1.4 便览版](入库资料/DM-J4310-2EC-V1.2-使用说明书V1.4-便览版.pdf) | [达妙型号仓库原版，45 页](https://github.com/dmBots/DM-J4310-2EC/blob/master/manual/DM-J4310-2EC%20V1.2%20%E5%87%8F%E9%80%9F%E7%94%B5%E6%9C%BA%E4%BD%BF%E7%94%A8%E8%AF%B4%E6%98%8E%E4%B9%A6%20V1.4%202026-09-14.pdf) |
| 第一次接线调试 | [电机首次调试便览版](入库资料/电机首次调试-便览版.pdf) | [达妙入门原版](https://github.com/dmBots/damiao-document/blob/master/1.%20%E7%94%B5%E6%9C%BA%E4%B8%8A%E6%89%8B%E6%B5%81%E7%A8%8B(%E4%B8%80)-%E7%94%B5%E6%9C%BA%E7%9A%84%E7%AE%80%E5%8D%95%E8%B0%83%E8%AF%95.pdf) |
| 调试助手和控制协议 | [协议说明 V1.4](入库资料/调试助手-驱动控制协议V1.4.pdf) | [达妙通用文档仓库](https://github.com/dmBots/damiao-document) |
| DMTool 上位机界面、设备连接、固件管理 | [DMTool 专用中文说明书 V1.1 便览版，50 页](入库资料/DMTool-上位机使用说明书V1.1-便览版.pdf) | [达妙 DMTool 仓库原版](https://github.com/dmBots/motor-debugging-tool/blob/master/DM-USB2FDCAN%20%E4%B8%8A%E4%BD%8D%E6%9C%BA%20%E4%BD%BF%E7%94%A8%E8%AF%B4%E6%98%8E%E4%B9%A6V1.1%202026-12-01%20.pdf) |
| MIT 控制 | [MIT 模式说明](入库资料/MIT模式说明.pdf) | [达妙通用文档仓库](https://github.com/dmBots/damiao-document) |
| CAN 通信排障 | [CAN 波形测试](入库资料/CAN总线波形测试.pdf)、[DM4310 CAN 测试报告](入库资料/DM4310-CAN测试报告.pdf) | [达妙通用文档仓库](https://github.com/dmBots/damiao-document) |
| 安装孔位 | [二维安装图](入库资料/DM-J4310-2EC-2D-20261130.PDF) | [达妙型号仓库](https://github.com/dmBots/DM-J4310-2EC) |
| 性能与温升趋势 | [扭矩效率](入库资料/V1.2-扭矩效率.png)、[速度效率](入库资料/V1.2-速度效率.png)、[温升](入库资料/V1.2-温升.png)、[3.5 N·m 温升](入库资料/V1.2-温升-3.5Nm.png) | [达妙型号仓库](https://github.com/dmBots/DM-J4310-2EC) |

上位机软件见[达妙 DMTool 发布仓库](https://github.com/dmBots/motor-debugging-tool)，二次开发例程见[达妙 motor-sdk](https://github.com/dmBots/motor-sdk)。已下载 **Linux x86_64 DMTool 2.2.4.0** 到本机 `本机软件/`，并解压出 AppImage；程序包约 51 MB，未入 Git。Windows/macOS 或其他架构的程序包按上游仓库选择下载。大型 STEP 模型未纳入本仓库。

**本机 Ubuntu 启动入口**：[启动DMTool-Ubuntu.sh](启动DMTool-Ubuntu.sh)。在项目根目录执行 `bash 达妙J4310资料/启动DMTool-Ubuntu.sh`。本机直接运行 AppImage 报缺少 `libfuse.so.2`，即使仅在用户目录放入 FUSE 2 库，挂载仍报 `Operation not permitted`；启动脚本使用官方 AppImage 解包后的 `AppRun`，并设 `QT_QPA_PLATFORM=xcb`。2026-12-26 已看到“DM调试工具”窗口，但**未连接 USB-CAN 适配器或电机**。不要运行同目录的 `arch_lib_install.sh`，那是 Arch Linux 的 `pacman` 脚本，不适合本机 Ubuntu。FUSE 说明见 [AppImageKit 官方文档](https://github.com/AppImage/AppImageKit/wiki/FUSE)。

## 本机原版与版本说明

`本机原版/` 保存三份超过 10 MB 的官方原版 PDF，供本机查看；`本机软件/` 保存 DMTool Linux 程序包及解压后的 AppImage。这两个目录不入 Git。`入库资料/` 中对应的三份“便览版”由原版经 Ghostscript `/ebook` 处理，页数未变，便于 GitHub 查看；**需要放大核对细线、图纸或正式留档时，以官方原版为准**。其他入库 PDF、图和曲线均按上游文件字节复制，没有改写。

厂家手册按 **V1.2** 命名，部分经销商把对应驱动板称为 **V4**。这份资料只摘取手册的 **24 V 列**，不套用 V1.1 或 48 V 版参数。二维安装图的文件日期是 2026-11-30，实物孔位及批次仍须在加工前核对。

## 文件校验（字节数 / SHA-256）

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| V1.2 使用说明书 V1.4 便览版 | 4,868,402 | `0c2c0700b34e206bd8459dcb7df9685237462793488702c39d212d05c0a68ae6` |
| 电机首次调试便览版 | 3,222,734 | `f9131e7c71fdb2110ee741c3d51e09d1b8b6ca90b509bc5d2055a33366fee06a` |
| DMTool 上位机使用说明书 V1.1 便览版 | 4,792,433 | `0876a935198b00b35e2f5e8431d5344e2c87cf88b2ffce7f544fa51244fa1524` |
| 调试助手协议 V1.4 | 7,183,838 | `58011c48d3737a3a5ce8d791738d5afb9522c2a96d3adde336555e0667b1bfb1` |
| MIT 模式说明 | 654,250 | `594f787d2f54dec0a021c8e32fcb7d3964a02993b40090fe638600d33930ec26` |
| CAN 总线波形测试 | 2,444,149 | `2c0690c0b1c1d083b909b4e626710e03a69defcd6d6d4aed69e770867f1e8a69` |
| DM4310 CAN 测试报告 | 182,478 | `9714135d6f871932720a50a303f0596f22a732557ecc869d887237c11e09ab6d` |
| 二维安装图 | 133,620 | `312bda707da3dc217306da4d1f5a5fd7b2d661be295dd0ed2d3d4b94ce4e4a81` |
| V1.2 扭矩效率曲线 | 80,139 | `b5b8a0edb8fa9837c83d89d6fe263f208ccccfbe8236b1ca6a798511de59542f` |
| V1.2 速度效率曲线 | 77,809 | `8eb6789f0b527c8b04254df58b759dbbd4c87cf42bbb66f628431fb5351580e4` |
| V1.2 温升曲线 | 35,067 | `bb65aa2049ed5ef617070a59f7dd2b8146f5fd22826e2b856e81b9359d409278` |
| V1.2 3.5 N·m 温升曲线 | 35,615 | `2c3bb34fa5034990b760b95a2faacf152174acdf1c24061198d148e04d84dda7` |

本机原版：V1.2 手册 12,860,969 字节，SHA-256 `fecb6892ffde779906533131bdb02e27035656b95aa9750e6552dee8a68aebb8`；首次调试 10,955,266 字节，SHA-256 `c99636311b01967ff6443a6f1e8de4f89333d33ed53bf7051b6a7d9913d6ae50`；DMTool 中文说明书 20,191,876 字节，SHA-256 `82df2a19f66e10e06c4676102b8428d5f77e4f6ba5a0f90bcda1818d7fc7788b`。本机 DMTool Linux x86_64 程序包 51,372,886 字节，SHA-256 `24b3d97029769f10c5c807d8940c3aa8d568e21d3c0c624ec99fbe9920db7772`。
