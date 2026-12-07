# 塔侧 SpireSide

塔侧是《杀戮尖塔 2》的 Windows 外置中文助手。进入普通单人局后，置顶面板会显示 AlphaDefect 推荐的出牌、目标，以及路线、奖励和商店选择。面板通过客户端日志、只读存档和窗口识别跟随实际操作。模拟与推理在独立进程中进行，无需安装 Mod 或修改游戏、存档。

## 安装与启动

1. 准备 Windows 10/11 x64、Git for Windows，以及 Steam 正版《杀戮尖塔 2》。当前适配 **v0.114.0 和简体中文界面**。首次安装需要联网访问 GitHub、PyPI 和 Microsoft 下载服务。
2. 将本仓库克隆到可写目录。双击 **启动助手.cmd**。已有 Python 3.12 x64（含 tkinter）时直接使用；否则启动器通过 Windows 程序包管理器 winget 安装。如果电脑没有 winget，请先安装 Python 3.12 x64 和 Python Launcher。
3. 使用当前版本开一局普通单人游戏。助手从日志中读取最新开局的角色、进阶和种子；面板关闭后可再次双击启动，或使用 **恢复本局.cmd**。首次使用也可以先安装自检，再打开游戏。

从仓库根目录运行：

```bat
SpireSide.cmd --check
SpireSide.cmd
```

第一条安装并自检，之后退出；第二条安装或复用环境并打开面板。自检包括六个角色的权重校验、推理，以及用模拟开局日志启动真实面板。首次需下载约 2.93 GB 权重及配套文件，另需 Python 包、.NET 9 SDK、模拟器源码和编译空间。建议预留至少 10 GB。安装器从 Steam 库定位游戏，从本机安装目录复制程序集、提取本地化文本并编译对应模拟器。

## 数据位置与排障

首次安装会提示输入安装目录，按回车接受默认位置。选择会保存在当前 Windows 用户的设置中。已安装后双击启动助手直接打开建议面板，只有首次安装或显式修复才运行安装流程。默认目录为 `%LOCALAPPDATA%\SpireSide`。模型、虚拟环境、SDK、模拟器和助手记录均放在此处。需要指定磁盘或游戏路径时，可在命令提示符中运行以下命令（将示例替换为自己的路径）。

```bat
set "SPIRESIDE_HOME=X:\Games\SpireSideData"
set "SPIRESIDE_GAME=X:\SteamLibrary\steamapps\common\Slay the Spire 2"
SpireSide.cmd --check
```

- **下载中断或校验失败**：重新运行原命令。已下载且 SHA-256 正确的权重会复用，未完成文件不会作为模型加载。要主动重建并复核安装，可运行 `SpireSide.cmd --repair --check`。
- **找不到开局记录**：确认已进入普通单人局，并且本次开局行仍在当前客户端日志中。游戏版本不匹配时，安装器会在构建前报告。
- **待核对**：先确认游戏语言和实际界面。识别受缩放、分辨率和遮挡影响。默认面板只提供建议；仓库中的 `pilot.py` 和 `campaign.py` 是独立的开发实测工具，需要测试台账和识别模板，一键启动入口不会运行它们。
- **卸载**：关闭助手，移除源码目录及选定的 SpireSide 数据目录。数据目录包含本地回放和助手记录，有保留需要时请先备份。

## 模型来源、引用与致谢

**全部模型权重均来自 AlphaDefect 作者公开发布的 GitHub Releases。** 安装器按项目锁定的发布清单下载 weights-v1 至 weights-v7 和 teacher-pool-v1 中的 44 份训练权重，以及 4 个清单与校验文件。每个文件都有固定下载地址和 SHA-256。运行时按角色选择指定检查点；全量下载也保留其余公开检查点供研究复现。[上游发布页](https://github.com/hmty-CHEN/AlphaDefect-Public/releases) · [下载清单](install/weights.json) · [角色与检查点对应关系](coach.py)

感谢 **Qiyue Chen、Taian Yu、Junpei Komiyama、Haobo Huang** 公开论文、策略网络、推理代码与评测环境，使本地中文助手得以实现。研究引用为 *AlphaDefect: Expert-Level AI for Slay the Spire 2*（2026），arXiv:2611.31076。本项目的界面适配和游戏实测独立于论文评测。[论文](https://arxiv.org/abs/2611.31076) · [作者仓库](https://github.com/hmty-CHEN/AlphaDefect-Public)

安装器使用上游固定提交 `51b6ccba61d181740a040be0d76874a8f72ad544` 的 v0.114.0 适配源码，并应用本项目的同步补丁。上游自有代码及权重适用其 MIT 许可；其他材料依上游 NOTICE 所列条款使用。感谢 **Mega Crit** 制作《杀戮尖塔 2》。游戏及其资源归各权利人所有，本项目不分发游戏程序集、素材或存档，与 Mega Crit 及 AlphaDefect 作者无官方隶属关系。[上游许可副本](install/AlphaDefect-LICENSE.txt) · [第三方材料说明](https://github.com/hmty-CHEN/AlphaDefect-Public/blob/51b6ccba61d181740a040be0d76874a8f72ad544/NOTICE.md)
