# 棋眸 · QiMou

棋眸是一款中国象棋与揭棋分析工具，可跟随游戏或投屏窗口，分析候选着法、保存棋谱和复盘。Mac 和 Windows 版都包含 7 款引擎与本地识别模型。

## 下载 3.4.1

| 平台 | 安装 | 免安装与源码 |
| --- | --- | --- |
| Apple Silicon Mac | [下载 Mac 版](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-v3.4.1-arm64.zip) | [Mac 源码 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-3.4.1-macos-Source.zip) |
| Windows 10 / 11 x64 | [下载安装程序](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-Setup-3.4.1-win64.exe) | [便携版 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-Portable-3.4.1-win64.zip) · [Windows 源码 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-3.4.1-windows-Source.zip) |

[本版说明](https://github.com/dxeledx/QiMou/releases/tag/v3.4.1) · [SHA-256 校验值](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/SHA256SUMS.txt) · [历史版本](https://github.com/dxeledx/QiMou/releases)

## 本版要点

3.4.1 修复了自动走棋在局面没有变化时可能一直等待清晰画面或同步的问题。即使最初几次复核都未成功，后续清晰的新画面也能使尚未落子的那一手恢复。已经投递的手次会保留防重记录。读图超时不会触发盲目重发。

- 实盘评分不再等待所有候选着法。局面变化后，若当前分数还没返回，最近的实盘分会注明「上手」或「前两手」。后台预测不会替代实盘分数。
- 自动走棋和续盘可以分别选择「后台点击」。失焦后继续定向投递，目标窗口需要持续显示画面。若只选中了棋子，确认后只补终点。当三张独立新帧均支持同一原盘且没有选中信号时，允许放慢重试一次。
- 右键点棋盘，选择「棋盘与外观」打开八款主题。棋子材质选「跟随棋盘」可以搭配各自的棋子。

![烟雨江南、玄金夜阑、紫檀嵌铜、霁蓝潮生和桃花春信](docs/five-boards.png)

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

GitHub 在 Release 底部自动生成的 Source code 对应导航标签。要复现安装包请下载上表的专用源码，或使用 [macOS 版本标签](https://github.com/dxeledx/QiMou/tree/v3.4.1-macos) 和 [Windows 版本标签](https://github.com/dxeledx/QiMou/tree/v3.4.1-windows)。[版本索引](platforms.json) 记录两个平台的完整提交号。

棋眸原名 JieqiVision-Mac。界面、引擎及模型的许可和上游来源见 [Mac 分支](https://github.com/dxeledx/QiMou/blob/macos/README.md#上游项目与许可) 与 [Windows 分支](https://github.com/dxeledx/QiMou/blob/windows/README.md#上游项目与许可)。
