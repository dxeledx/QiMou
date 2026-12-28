# 棋眸 QiMou 3.4.1 · Windows

本分支独立构建 Windows 10 / 11 x64 版本。其他平台请看[项目导航](https://github.com/dxeledx/QiMou)。

## Windows 10 / 11 x64

从 [最新发布页](https://github.com/dxeledx/QiMou/releases/latest) 下载 Windows 安装程序或便携 ZIP。便携版请完整解压，保留同级的 _internal 文件夹，打开 QiMou.exe。也可按下方步骤从源码构建。社区贡献者 [JairHan 发布的 Windows 2.1.3 安装版与便携版](https://github.com/JairHan/JieqiVision-Mac/releases/tag/v2.1.3-win.1) 是单独维护的历史版本。

Windows 版需要 Microsoft Edge WebView2 Runtime 和 Visual C++ x64 运行库。安装版与便携版均已包含引擎和识别模型，无需安装 Python 或 Node.js。安装包未签名，Windows 可能提示“未知发布者”。

![棋眸 Windows 工作台的跟随面板和走棋用时](docs/windows-studio.png)

上图为本地练习棋盘示例。暂时没有连接窗口时，也能从顶部鼠标图标或「连线 → 跟随」预开自动走棋。

## 3.4.1 连线修复

- 自动走棋在首次复核失败后继续监听原窗口。连续两张独立、清晰且与原局一致的新画面可以唤醒尚未点击的那一手。恢复通知缺失时，画面也能使原绑定重新就绪。重复帧、缓存、换局和方向变化均不能代替新证据。
- 已发出两点但未读到结果时，仍只跟踪原手。若首轮读图错过恢复时机，新鲜实盘可在有限时间内补一次核验。两帧确认原子仍被选中时只补终点。未选中且原盘不变时，须通过三帧和原生指纹检查才允许一次慢速重试。连续失败逐步降低核验频率。不会因等待超时直接重发着法。
- 只读取帧有独立超时。期间不会暂停或重置走棋用时。出现结算、窗口关闭、授权失效或无法取得可靠画面时，不会把点击投给其他窗口。

## 评分、棋盘与后台操作

- 实盘分数不再等待全部候选着法。跟随、分析、底栏和悬浮窗口使用同一份我方评分。后台预测不改实盘分。刚走完棋或快速连走两手时，最近的有效评分标为「上手」或「前两手」。尚无可信结果时显示「计算中」或「待分析」，不把未知局面当成均势。
- 从「参数与外观 → 棋盘」或棋盘右键菜单进入。选择烟雨江南、玄金夜阑、紫檀嵌铜、霁蓝潮生、桃花春信或原有三款，按住预览可查看当前棋局，点「应用设置」保存。棋子材质选「跟随棋盘」可使用配套棋子。五款新主题均用原创矢量图形绘制。
- 「自动走棋」和「自动续盘」各自选择「后台点击」即可在其他窗口工作。选择前台兼容方式后，失焦时也会定向到原窗口。系统控件方式仍需独立的前台控件。请保持窗口未最小化且持续出图。拒收后台事件的客户端仍可能需要切回前台。
- 桌面自动走棋以读回的真实棋局为准。仅选中原子时，两张独立新帧一致才补一次终点。两点已发出但没有选中信号时，约两秒后须有三张独立画面与原局面一致、90 格指纹稳定、轮次和引擎任务未变，才能放慢重试一次。缓存、过期、其他手次和被遮挡的棋局不能触发重试。重试仍无回应时保留防重和跟随。续盘按钮每轮只点一次。

### 在 Windows 上分析第一盘棋

1. **选择棋种。** 在左上角切换「象棋」或「揭棋」。要自己摆局面，点「摆棋」并指定行棋方。
2. **导入棋盘。** 按 `Ctrl+I` 粘贴截图，或按 `Ctrl+O` 打开图片。要连续跟随对局，按 `Ctrl+L` 选择游戏或投屏窗口。
3. **核对后分析。** 检查棋盘朝向和轮到哪方走，再点「开始分析」。右侧显示推荐着法和后续变化，正分表示我方占优。独立拆棋持续分析。托管时可启用后台思考。
4. **保存和复盘。** 在「棋谱」中保存对局，在「复盘」中点选评分曲线，回到失分较多的一手试走其他变化。

### Windows 窗口采集与隐私

Windows 桌面采集只读取所选窗口。连接后打开「连线 → 跟随」，「自动走棋」和「自动续盘」右侧各有一个点击方式选择框。可分别选择并在运行中切换，不会清空续盘计数。走棋可在未连接时预开，识别成功并确定轮次后才会自动操作。任意时刻可取消。预开不跨应用重启保存。

| 方式 | 点击目标 |
| --- | --- |
| 后台点击 | 默认。在所选窗口内查找接收点击的子控件，可在其他应用工作。 |
| 窗口直送 | 直接把消息送到主窗口，适合由主窗口处理输入的棋盘。 |
| 前台兼容 | 前台要求目标无遮挡。失焦后改用所选窗口内的后台点击。 |
| 系统控件 | 只对前台所选窗口中可识别的独立 Win32 按钮发送按下操作。画布请使用后台点击。 |
| 安卓触控 | 需将 adb.exe 加入 PATH，手动选择已授权手机并让游戏保持在手机前台。触控前检查设备画面和活动窗口。 |

默认方式不移动系统鼠标，不主动切换前台应用。请勿最小化目标。若客户端拒绝后台消息、停更视频或硬件加速导致黑屏，程序可能需要等待。仅在规则允许的场合开启。

要续盘，请在结算页点「截图选点」，选择独有的「下一局」等免费练习按钮，试识别后保存，再打开「自动续盘」。支持按出现顺序或按编号点击，最多 6 个目标。默认持续检测，认输、超时也能触发。连续两次确认后才执行，每轮同一目标最多一次。换局后两个开关保持开启，轮次未知时仍需确认。请勿录入付费或购买按钮。

走棋和续盘共用输入通道。若只选中了棋子，且两张独立新画面、棋规、原窗口和本手授权仍一致，才允许补一次终点。纯超时不会重复整手。识别耗时和复核细节收在「连线详情」里。

1. 若自动定位不准，点「框选棋盘」，从左上角交点拖到右下角交点。按 `Ctrl+Shift+M` 切换悬浮棋盘，按 `Ctrl+.` 停止采集。
2. 采集使用 PrintWindow，仅请求目标窗口的客户区。部分硬件加速、受保护或最小化的窗口可能返回黑屏或静止画面。遇到这种情况可用截图导入。自动采样默认开启，截图和 JSON 仅存于 `%LOCALAPPDATA%\JieqiVision\识别样本`，可在识别面板关闭。归档目录与样本目录同级，文件名以 manual- 开头的手动样本保留在原目录。
3. 只在规则允许时使用自动操作。程序执原窗口下方一方。按 **Ctrl+Alt+.** 可同时急停走棋和续盘。急停键被占用时不会授权。

安装程序支持按当前用户或所有用户安装。卸载不会删除 `%LOCALAPPDATA%\JieqiVision` 下的棋谱、设置和识别样本。

### Windows 引擎设置

- 象棋有皮卡鱼主线（2026-12-24）、皮卡鱼正式版（2026-09-06）、Fairy-Stockfish 和象眼。揭棋有皮卡鱼揭棋、AB JChess 2.1 和 JQE it014。主线是经编译优化的开发快照，版本新旧不等于棋力排名。
- 在「下棋 AI」或「参数与外观」中更换引擎。切换会停止旧引擎，保留棋谱，在核对实际局面后重新计算。象眼、AB JChess 和 JQE 仅提供单路结果。不同评估体系的分数不能直接相减作为失分。
- 「识别方式」用于从窗口读棋子，下棋 AI 用于判断局面和推荐着法。切换下棋 AI 不需要重选投屏。

### 双棋工作台

「分析、连线、复盘、练习」四种布局可独立记忆侧栏宽度和下方面板高度。工具栏提供引擎对比、限定搜索、换一招、截图续盘和急停等快捷操作。「更多工具」中保留经典揭棋入口。

- 在「参数与外观 → 用时」设置精确步时、最长用时、固定深度或分阶段用时。精确步时仅用于托管，计时从发出搜索指令开始。到时收招，取帧、复核与操作另需时间。拆棋持续分析，点击闪电可提前取招。
- 后台思考在实际棋盘确认我方着法之后开始。真实应手、轮次及局面命中后可直接取招。未命中时重算。节电模式下可暂停后台搜索。
- 普通象棋会在推荐和自动走棋前从当前棋谱路径检查单方连续将军。有其他合法着法时排除会回到已将军局面的循环着。编辑和断流缺步会截断历史。正常将杀、双方互将和揭棋不使用此过滤。
- 支持本地人机、双引擎对比、换色双局赛、复盘练习、暗子补录、本地局面库、棋谱分支和图像导出。独立引擎进程不能提交外部点击。只在本地对局和分析中复用局面库。
- 开局库支持文本、CSV、JSON、JSONL、EPD、棋谱制库和只读 SQLite / XQB 1。可主动查询云库或打开自动查询。默认不上传局面。自定义地址须为 HTTPS，HTTP 公共接口仅允许手动确认使用。语音播报使用已安装的系统语音。
- 自动走棋可在连接前开关。图片与本地棋盘只作分析。断开共享、急停、关闭软件时结束授权，连续新局可保留开关。

### Windows 构建

请从 `windows` 分支或 Release 的 Windows 专用源码包构建。运行 `git clone --branch windows --single-branch https://github.com/dxeledx/QiMou.git QiMou-Windows` 可取得独立工作区。模型和引擎发布包的地址、SHA-256 固定在 [windows/assets.lock](windows/assets.lock)。无需另一个平台的工程文件。

Windows 版由 WebView2 承载 Studio 双棋界面，用 Win32 采集单个窗口。七个引擎中，皮卡鱼正式版及 AB JChess 使用校验后的上游 Windows 发布包，其他五个从源码编译。五个 ONNX 模型在本地用 CPU 推理。需要 Microsoft Edge WebView2 Runtime 和 Visual C++ x64 运行库。

- **准备编译环境**　需要 Windows 10 / 11 x64、Python 3.14 x64（含 `py` 启动器或已加入 `PATH` 的 `python.exe`），以及 Visual Studio 2022 或更新版本的「使用 C++ 的桌面开发」工作负载和 Windows SDK。构建脚本会在 `vendor\toolchain` 下准备固定版本的 Node.js，并在需要时下载 npm。如需指定其他 Node.js 22.12+，可设置环境变量 `JIEQI_NODE` 指向 `node.exe`。
- **一键完整构建**　双击仓库根目录的 `build-windows.cmd`，或直接运行 `build-windows.ps1`。默认检查环境、校验资源、安装依赖、编译宿主、采集 DLL 和引擎、构建前端并运行测试。随后用同一份构建结果生成便携目录，通过 WebView2 检查后制作便携 ZIP 和安装包。首次构建需要联网，之后复用 `vendor` 中的缓存。
- **快速本地测试**　只需要源码版时，运行 `.\build-windows.cmd -SourceOnly`，再双击 `start-windows.cmd`。启动脚本发现缺少必要文件时也只补建源码版。

| 用途 | 构建产物 |
| --- | --- |
| 本地测试 | 双击 `start-windows.cmd` 启动源码版 |
| 免安装运行 | `vendor\dist\studio\QiMou\QiMou.exe`，请保留整个目录 |
| 便携发行 | `vendor\dist\studio\QiMou-Portable-<版本>-win64.zip` |
| 安装发行 | `vendor\dist\installer\QiMou-Setup-<版本>-win64.exe` |

ZIP 和安装包旁各有同名 `.sha256` 校验文件。首次完整构建会下载并校验 Inno Setup 7.1.1 到 `vendor\toolchain\innosetup`，也可通过 `JIEQI_ISCC` 指定已安装的 `ISCC.exe`。安装脚本见 [windows/installer.iss](windows/installer.iss)。

大文件下载会显示进度条并支持断点续传；中断后重新运行同一命令即可续传。若原始下载源无法访问或传输过慢，脚本会对 GitHub Raw / GitHub Release / Hugging Face 资源回退到公共镜像，下载内容仍必须通过固定 SHA-256 校验。网络访问 GitHub 很慢时，可在同一终端先执行 `$env:JIEQI_PREFER_MIRRORS='1'`，然后运行构建脚本优先使用镜像；成功校验后缓存的文件会被后续构建直接复用。日志和最近一次构建结果位于 `vendor/logs`。

未变更依赖清单时，源码构建会跳过重复的 `pip install` 和 `npm ci`，使用 `-RefreshDeps` 可强制重装。公开分发用的安装包目前未做代码签名（需要自备代码签名证书），Windows SmartScreen 可能显示“未知发布者”；建议对外发布前签名，并提供 `.sha256` 校验文件。

| 参数 | 用途 |
| --- | --- |
| `-SkipTests` | 跳过测试和打包版的 WebView2 渲染检查 |
| `-SourceOnly` | 只构建本地测试版，不打包 |
| `-Package` | 构建源码版和免安装目录，跳过 ZIP 和安装包 |
| `-Installer` | 显式选择完整构建，与不传参数相同 |
| `-InstallerOutput DIR` | 指定 `setup.exe` 输出目录，默认 `vendor\dist\installer` |
| `-RefreshDeps` | 忽略依赖清单缓存，强制重新运行 `pip install` 和 `npm ci` |
| `-Clean` | 清理当前项目的编译产物、默认便携包和默认安装包，保留下载缓存和虚拟环境 |
| `-Jobs N` | 指定并行编译数；`0`（默认）自动使用本机全部逻辑处理器，最多 64 个任务 |
| `-DistPath DIR` | 指定打包输出目录 |

#### 单独运行 Windows 测试

默认构建会运行 Python 和前端测试。需要单独运行 Python 测试时，先把脚本准备的 Node.js 加入当前终端 `PATH`，再运行下方命令。

```powershell
$node = Get-ChildItem vendor\toolchain\node-*-win-x64\node.exe | Select-Object -First 1
$env:Path = "$($node.DirectoryName);$env:Path"
.\vendor\venv\Scripts\python.exe -X utf8 windows/test_windows.py
.\vendor\venv\Scripts\python.exe -X utf8 windows/test_automation.py
```

测试使用仓库内的字形模板合成开局，检查框选识别、前端解码、引擎着法、坐标和本地保存。实际皮肤、窗口捕获和反控能力取决于目标软件。

## 上游项目与许可

- 界面基于 [JieqiBox 0.7.2](https://github.com/Velithia/JieqiBox/tree/v0.7.2)，见 [gui/LICENSE](gui/LICENSE)。Windows 端使用 Win32、Python 和 WebView2。
- 7 个引擎的源码、评估文件和许可见[引擎清单](res/engines/README.md)。
- 象棋正式版使用 [Pikafish 2026-09-06](https://github.com/official-pikafish/Pikafish/releases/tag/Pikafish-2026-09-06)，对应源码和 GPLv3 许可在 [res/standard](res/standard)。[NNUE 权重有单独使用条件](res/standard/NNUE-License.md)，未经许可不得商用。
- 揭棋使用 [Pikafish 揭棋分支](https://github.com/official-pikafish/Pikafish/tree/23b9466c981f0f3a1133f92de1a6f86406c4eccc)，对应源码、GPLv3 和 UCI 适配说明在 [res/source](res/source)。
- 明棋识别使用 [Chinese Chess Recognition](https://github.com/TheOne1006/chinese-chess-recognition) 的[固定版本模型](https://huggingface.co/spaces/yolo12138/Chinese_Chess_Recognition/tree/4bcaf91777effa645040ee76d008d45c2ffc03f3)，见 [MIT 许可](res/Recognition-MIT.txt)和[模型说明](res/Recognition-upstream.md)。
- 揭棋检测使用 [JieqiModels](https://github.com/Velithia/JieqiModels/releases/tag/yolo-models) 和 [jieqi_ai](https://github.com/wangyiming1628/jieqi_ai/tree/39d63a884e4eb39b34e711f2347e12b5f789bd11) 的棋子定位、单字分类模型。参见 [res/models-license.txt](res/models-license.txt) 和 [ONNX Runtime](https://github.com/microsoft/onnxruntime/releases/tag/v1.32.0)。
