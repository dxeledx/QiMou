# 棋眸 · QiMou

棋眸是一款中国象棋与揭棋分析工具，可跟随游戏或投屏窗口，分析候选着法、保存棋谱和复盘。Mac 和 Windows 版都包含 7 款引擎与本地识别模型。

## 下载 3.3.0

| 平台 | 安装 | 免安装与源码 |
| --- | --- | --- |
| Apple Silicon Mac | [下载 Mac 版](https://github.com/dxeledx/QiMou/releases/download/v3.3.0/QiMou-v3.3.0-arm64.zip) | [Mac 源码 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.3.0/QiMou-3.3.0-macos-Source.zip) |
| Windows 10 / 11 x64 | [下载安装程序](https://github.com/dxeledx/QiMou/releases/download/v3.3.0/QiMou-Setup-3.3.0-win64.exe) | [便携版 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.3.0/QiMou-Portable-3.3.0-win64.zip) · [Windows 源码 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.3.0/QiMou-3.3.0-windows-Source.zip) |

[本版说明](https://github.com/dxeledx/QiMou/releases/tag/v3.3.0) · [SHA-256 校验值](https://github.com/dxeledx/QiMou/releases/download/v3.3.0/SHA256SUMS.txt) · [历史版本](https://github.com/dxeledx/QiMou/releases)

## 本版要点

- 未连接也可以预开自动走棋，确认实时窗口、棋盘和轮次后再执行。随时可以关闭，图片和本地棋谱不会触发外部点击。
- 普通象棋在当前棋谱分支中主动避免单方长将循环。保留正常连续将军和将杀。
- Windows 和 Mac 使用统一的分析、连线、复盘、练习布局，支持后台预测、双引擎对比、换色双局赛、局面库和开局库。

在「连线」中可分别选择走棋与续盘的点击方式。默认使用后台点击。请保持目标窗口打开且未最小化。只在允许引擎辅助的场合开启自动操作。部分第三方客户端不接受后台输入。

[查看 Windows 工作台截图](https://github.com/dxeledx/QiMou/blob/windows/docs/windows-studio.png)

## 选择源码分支

从 3.2.1 开始，`main` 是下载与开发导航。两个平台的代码、工具链和依赖清单各自维护，可以单独克隆、编译和测试。

- **[macos](https://github.com/dxeledx/QiMou/tree/macos)** 提供 AppKit、WebKit 与 ScreenCaptureKit 工程。查看 [Mac 使用与构建指南](https://github.com/dxeledx/QiMou/blob/macos/README.md)。
- **[windows](https://github.com/dxeledx/QiMou/tree/windows)** 提供 Win32、WebView2 与 PowerShell 构建工具。查看 [Windows 使用与构建指南](https://github.com/dxeledx/QiMou/blob/windows/README.md)。

```bash
git clone --branch macos --single-branch https://github.com/dxeledx/QiMou.git QiMou-macOS
git clone --branch windows --single-branch https://github.com/dxeledx/QiMou.git QiMou-Windows
```

提交 PR 时，请将目标分支选为对应的 `macos` 或 `windows`。涉及两个平台的改动请分别验证和提交。导航页与版本索引的更新可提交到 `main`。

## 源码与许可证

GitHub 在 Release 底部自动生成的 Source code 对应导航标签。要复现安装包请下载上表的专用源码，或使用 [macOS 版本标签](https://github.com/dxeledx/QiMou/tree/v3.3.0-macos) 和 [Windows 版本标签](https://github.com/dxeledx/QiMou/tree/v3.3.0-windows)。[版本索引](platforms.json) 记录两个平台的完整提交号。

棋眸原名 JieqiVision-Mac。界面、引擎及模型的许可和上游来源见 [Mac 分支](https://github.com/dxeledx/QiMou/blob/macos/README.md#上游项目与许可) 与 [Windows 分支](https://github.com/dxeledx/QiMou/blob/windows/README.md#上游项目与许可)。
