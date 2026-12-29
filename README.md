<p align="center">
  <img src="docs/icon.png" width="104" alt="棋眸图标">
</p>
<h1 align="center">棋眸 · QiMou</h1>
<p align="center"><strong>macOS 和 Windows 上的中国象棋与揭棋分析工具</strong></p>
<p align="center">
  <a href="https://github.com/dxeledx/QiMou/releases/latest">下载最新版</a> ·
  <a href="#快速上手">快速上手</a> ·
  <a href="#功能">功能</a> ·
  <a href="#从源码构建">从源码构建</a> ·
  <a href="https://github.com/dxeledx/QiMou/issues">反馈问题</a>
</p>

棋眸可以从一张截图、一段棋谱或一个实时窗口还原棋局。你可以在棋盘上试走不同的应法，比较引擎给出的后续变化，也可以在对局结束后，沿着评分曲线找出值得重练的那一步。

![当头炮对屏风马，棋眸在棋盘上标出候选走法，右侧显示皮卡鱼分析和已走过的六手棋](docs/analysis.png)

## 下载安装

发行包包含 7 款引擎和本地识别模型。解压或安装后即可使用，无需另装 Python、Node.js 或配置引擎路径。

| 平台 | 下载 v3.4.1 | 使用要求 |
| --- | --- | --- |
| macOS · Apple Silicon | [应用程序 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-v3.4.1-arm64.zip) | macOS 14.4 及以上。窗口操作需要 macOS 15.2 及以上 |
| Windows · x64 | [安装版 EXE](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-Setup-3.4.1-win64.exe) · [便携版 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-Portable-3.4.1-win64.zip) | Windows 10 或 11，需 WebView2 和 Visual C++ x64 运行库 |

Mac 用户将解压出的 `棋眸.app` 拖入「应用程序」。Windows 便携版请完整解压，保留 `_internal` 文件夹，再运行 `QiMou.exe`。

> Mac 公开包使用临时签名，未经 Apple 公证。Windows 公开包未签名。请从本仓库的 [Releases](https://github.com/dxeledx/QiMou/releases) 下载，可对照 [SHA-256 校验值](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/SHA256SUMS.txt) 检查文件。

## 快速上手

1. 在左上角选择「象棋」或「揭棋」。直接拖动棋子开始打谱，或从「选择窗口」旁的菜单打开棋盘图片。
2. 确认棋盘方向和行棋方，点击「开始分析」。在「候选着法」中选择路数，点开一条候选查看后续变化。正分表示我方占优，分数不等同于胜率。
3. 打开「复盘」，点击「全局复盘」。选中评分曲线上的一个点，即可回到对应局面，试走另一条分支。

<details>
<summary><strong>试一题 · 红先，如何一步将死？</strong></summary>

选择「象棋」，点击右上角「更多工具 → 输入 FEN」，粘贴下方局面并点击「载入局面」。想自己找答案，可以先关掉「自动分析」。

```text
3k3C1/8P/5a3/8R/9/9/9/9/9/4K4 w - - 0 1
```

<details>
<summary>查看答案</summary>

**车一平六**（`i6d6`）。红车平到黑将所在的直线，封住进路。黑将若向中路平移，就会与红帅照面。

</details>
</details>

## 功能

| 工作台 | 可以做什么 |
| --- | --- |
| **分析** | 对比多路候选、限定搜索范围、切换引擎，或让两个引擎并排分析同一局面 |
| **连线** | 识别截图、游戏窗口或手机投屏，自动跟随走子并记录棋谱。可手动框选棋盘，保存常用窗口的识别设置 |
| **复盘** | 查看局势曲线、定位失分着法，保存变着、批注与箭头。支持 FEN、PGN、完整 JSON 和部分 XQF 主线 |
| **练习** | 解一步杀、重练错着、与电脑对弈，或在摆棋模式中自建残局 |

揭棋有独立的暗子池。每次翻明棋子后，棋眸会更新剩余候选数量。若被吃的暗子身份不明，棋眸会把它单独记为「未知」，之后可以补录。复盘时还要考虑翻子结果对评分的影响。

| 揭棋与暗子池 | 全局复盘 |
| :---: | :---: |
| [![揭棋工作台，右侧按红黑双方列出剩余暗子](docs/jieqi.png)](docs/jieqi.png) | [![点击局势曲线，回到关键着法之前的局面](docs/review.png)](docs/review.png) |

<details>
<summary><strong>内置引擎、棋库与棋盘外观</strong></summary>

- **象棋**采用皮卡鱼主线、皮卡鱼正式版、Fairy-Stockfish 和象眼。**揭棋**采用皮卡鱼揭棋、AB JChess 和 JQE。两个棋种分别保存引擎选择。
- 在「参数与外观」中设置线程、置换表内存和候选路数。独立分析持续搜索，自动走棋可选择精确步时、最长用时、固定深度或分阶段用时。
- 开局库支持 XQB 1、SQLite、JSON、JSONL、CSV、TSV、文本及 EPD 单着记录，也可以从棋谱制库。
- 右键棋盘进入「棋盘与外观」，可预览 8 款主题。下图展示其中 5 款。

![烟雨江南、玄金夜阑、紫檀嵌铜、霁蓝潮生和桃花春信](docs/five-boards.png)

</details>

## 窗口权限与隐私

- 只做本地打谱、引擎分析或复盘时，无需共享窗口。连线时只选择要跟随的窗口，并保持它未最小化。部分客户端在后台会停止绘制或拒收输入。
- 实时跟随时默认开启本机采样，棋盘裁图和识别记录保存在本地，可在「连线」里关闭。云库默认不自动查询，手动查询或启用自动查询后才会向所选服务发送局面。
- 自动走棋和自动续盘可分别开启，仅限规则允许引擎辅助的场合。Mac 自动操作需要相应的系统控制权限。紧急停止两项操作可按 Mac 的 <kbd>⌃</kbd> + <kbd>⌥</kbd> + <kbd>.</kbd> 或 Windows 的 <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>.</kbd>。

## 从源码构建

`main` 分支维护项目介绍和[版本索引](platforms.json)。两个平台有独立的源码分支。请选择目标平台克隆，或下载对应源码包。发行页底部由 GitHub 自动生成的 Source code 对应 `main`。

| 平台 | 开发分支 | 构建指南 | v3.4.1 源码 |
| --- | --- | --- | --- |
| macOS | [macos](https://github.com/dxeledx/QiMou/tree/macos) | [准备环境与编译](https://github.com/dxeledx/QiMou/blob/macos/README.md#从源码构建) | [下载 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-3.4.1-macos-Source.zip) |
| Windows | [windows](https://github.com/dxeledx/QiMou/tree/windows) | [构建、测试与打包](https://github.com/dxeledx/QiMou/blob/windows/README.md#windows-构建) | [下载 ZIP](https://github.com/dxeledx/QiMou/releases/download/v3.4.1/QiMou-3.4.1-windows-Source.zip) |

```bash
# macOS
git clone --branch macos --single-branch https://github.com/dxeledx/QiMou.git QiMou-macOS

# Windows
git clone --branch windows --single-branch https://github.com/dxeledx/QiMou.git QiMou-Windows
```

## 参与项目

欢迎通过 [Issues](https://github.com/dxeledx/QiMou/issues) 报告问题或提出建议。请附上系统版本、棋眸版本、棋种、复现步骤和预期结果。识别问题可附裁剪后的棋盘截图，请先移除昵称、头像等个人信息。

提交代码时，请把 Pull Request 发到对应的 `macos` 或 `windows` 分支。涉及两端的改动请分别测试。首页和版本索引的修改提交到 `main`。

## 致谢与许可

棋眸原名 JieqiVision-Mac，界面基于 [JieqiBox](https://github.com/Velithia/JieqiBox)，集成了皮卡鱼等引擎及多个棋盘识别模型。感谢上游作者和本项目的所有[贡献者](https://github.com/dxeledx/QiMou/graphs/contributors)。

界面、引擎、模型和评估权重各有许可条件。详见 [macOS 上游项目与许可](https://github.com/dxeledx/QiMou/blob/macos/README.md#上游项目与许可) 和 [Windows 上游项目与许可](https://github.com/dxeledx/QiMou/blob/windows/README.md#上游项目与许可)。
