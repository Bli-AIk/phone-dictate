# 轻述 · phone-dictate

用手机给 Linux 电脑输入中文，或边截图边讲解，把一次操作整理成 AI 能读的任务目录。

| 想做什么 | 入口 | 结果 |
| --- | --- | --- |
| 给 Codex、编辑器或浏览器输入文字 | `phone-dictate` | 手机输入法转写，电脑复制、粘贴或发送 |
| 一边操作一边讲需求 | `ai-capture` | 录音、截图、应用切换、Gemini 转写和阅读索引 |
| 把 Android 手机作为电脑麦克风 | `phone-mic` | 名为 `phone_mic` 的虚拟音源 |
| 用快捷键单独录音 | `phone-record` | 本地 FLAC 文件，不调用云服务 |

手机接在另一台电脑上时，可以通过 SSH 使用那台电脑的 ADB，本文将它称为 **S5**。轻述输入面板和录制工具可以独立使用。只做录制无需安装轻述 APK，只做文字输入无需安装 agy。

## 日常速查

### 快捷键

前五项是这套 Hyprland 配置的全局快捷键，截图键对应 `code:135`。安装脚本不会改写你的桌面配置。最后三项在运行 `ai-capture` 的终端中生效。

| 快捷键 | 动作 |
| --- | --- |
| 截图键 | 截取当前显示器 |
| Shift + 截图键 | 选区截图 |
| Ctrl + 截图键 | 选择窗口截图 |
| Alt + 截图键 | 切换普通 FLAC 录音，独立于 AI 录制 |
| **Super + Alt + 截图键** | 豆包语音输入。按一次，等「请说话」提示后开口，再按一次结束 |
| Enter | 在 AI 录制时间轴添加标记，可先输入备注 |
| **Ctrl+C** | 完成 AI 录制，等待转写并复制工程目录 |
| **Ctrl+D** | 取消 AI 录制和剩余转写，保留本地文件，不复制或打开目录 |

**希望取消时完全不上传音频**，请用 `ai-capture --after`，在录制中按 Ctrl+D 取消。普通模式会边录边转，已发出的云端请求无法撤回。

### 命令

| 用途 | 本机 USB | S5 远程 USB |
| --- | --- | --- |
| 连接手机输入，保持运行 | `phone-dictate` | `phone-dictate --s5` |
| 安装或更新已构建的 APK | `phone-dictate --install` | `phone-dictate --s5 --install` |
| 指定手机 | `phone-dictate --serial SERIAL` | `phone-dictate --s5 --serial SERIAL` |
| 切换豆包语音输入 | `phone-talk` | `phone-talk --s5` |
| 检查轻述和键盘，不录音 | `phone-talk --check` | `phone-talk --s5 --check` |
| 把手机作为虚拟麦克风 | `phone-mic` | `phone-mic --s5` |
| 指定麦克风手机 | `phone-mic SERIAL` | `phone-mic --s5 SERIAL` |
| 启动 AI 录制，优先复用现有 phone_mic | `ai-capture --usb` | `ai-capture` |

- **给当前窗口说一句话**。启动一次 `phone-dictate --s5`，保持手机解锁、轻述在前台、豆包键盘可见。开启「自动传送」，在下拉菜单中选「粘贴并回车」或其他模式。聚焦电脑目标窗口后用 Super + Alt + 截图键开始和结束。手机「电脑回车 ↵」可单独发送回车。
- **交代一整项任务**。手动启动 `ai-capture`，边说边截图。它录制音频、归档主动保存的截图并记录窗口切换，不生成连续屏幕视频。完成后粘贴工程目录给 AI，让它先读 `INDEX.md`，再读 `TIMELINE.json`。
- **只存音频**。运行两次 `phone-record`，第一次开始，第二次停止。S5 手机要先启动 `phone-mic --s5`。
- **查看手机词频**。打开手机文件管理器的「下载 → PhoneDictate」。在轻述顶部点「记录中」可暂停记录或手动分享。

### 后台连接轻述（可选）

前台运行的 `phone-dictate` 按 Ctrl+C 断开。也可用下面的临时用户服务保持 S5 连接。两种方式只选一种，更新 APK 或重新插线后按需重连。临时服务不会自动随登录启动。

```sh
systemd-run --user --collect --unit=phone-dictate-s5 --setenv="PATH=$PATH" "$HOME/.local/bin/phone-dictate" --s5
systemctl --user status phone-dictate-s5
systemctl --user stop phone-dictate-s5
```

## 轻述输入面板

先在手机上安装轻述，在 Android 设置中自行启用喜欢的语音输入法。打开 USB 调试，只授权可信电脑。电脑运行下列命令之一。

```sh
phone-dictate             # 手机插本机 USB
phone-dictate --s5        # 手机插远程电脑，见下方配置
```

1. 解锁手机。轻述显示绿色「电脑已连接」后，就可以输入。无需配对码。
2. 用豆包输入法时，长按**键盘空格键**说话，松开让输入法转成文字。也可以用键盘上的「点击说话」。语音手势、取消方式、麦克风权限及识别过程由输入法控制。
3. 点手机上的「仅复制 ▾」选择一种方式。仅复制写入电脑剪贴板，自动粘贴同时向当前聚焦窗口发送粘贴快捷键，粘贴并回车再补一次回车。断开连接后恢复仅复制。电脑启动命令不变。
4. 「自动传送」控制发送时机。开启后，输入法结束组词且文字稳定 1.2 秒即传送。关闭后，可改好文字再点底部按钮，或按住后上滑取消。收到成功回执后清空已发送的草稿，失败时保留原文。
5. 三种模式下都可以单独点「电脑回车 ↵」，向电脑当前聚焦窗口发一次回车。无需草稿，不复制、不粘贴、不清空手机文字。按下会取消当前草稿的自动传送倒计时。
6. 电脑按 Ctrl+C 断开，重新运行命令即可连接。

自动粘贴需要 Hyprland、hyprctl 和 wtype。常见终端用 Ctrl+Shift+V，其他窗口用 Ctrl+V。每次发键前都会核对窗口和剪贴板，若发生变化会跳过后续按键。回执只确认按键已发出，无法确认应用是否接受了粘贴。**回车可能直接发送消息或执行命令**。长段口述时建议关闭自动传送，避免输入法分段提交触发多次回车。

默认只匹配一台已授权的 Pixel 2 XL（taimen）。多台匹配时拒绝猜测，其他手机须显式指定。序列号取自接线机器的 `adb devices -l`。

```sh
phone-dictate --serial SERIAL
phone-dictate --s5 --serial SERIAL
```

## 手机记录和词频

轻述 0.4 在 Android 10 及以上默认开启手机记录。电脑确认成功后，手机追加发送时间、模式和本次文字，使用 Android ICU 分词，在手机上按次数排序。英文忽略大小写，中文分词可能不准确。单独回车、取消或未收到成功回执不会计入。历史仅表示电脑已处理请求，不能确认目标应用是否发出了消息，也不会追踪其他应用的附件。

在手机文件管理器的「下载 → PhoneDictate」可直接打开两个 UTF-8 文件。**记录以明文存在公共目录，敏感内容请先暂停记录**。点击轻述顶部「记录中」可以暂停，也可以单独选择「分享词频」或「分享历史」。历史和词频不会自动同步到电脑。旧版 Android 仍可输入，但不启用公共记录。

- `history.txt` 每行一条 JSON 记录，保留原文。
- `words.txt` 每行是出现次数和词语，以制表符分隔。

## 电脑快捷键控制豆包语音

保持 `phone-dictate --s5` 连接，手机解锁，轻述位于前台，显示豆包普通全宽键盘。开启「自动传送」，在手机选择粘贴方式。按一次快捷键，等通知「请说话」再开口，再按一次结束。若希望直接提交，选择「粘贴并回车」，先确认电脑焦点。

```sh
phone-talk --s5 --check     # 检查连接和键盘，不触发录音
phone-talk --s5             # 同一命令交替按下 / 松开空格键
phone-talk                  # 手机接本机 USB
```

本功能仅针对 Pixel 2 XL 竖屏 1440×2880、560 dpi 的豆包键盘布局。快速模式通过 ADB 点击豆包的「点击说话」和「轻触结束」。普通模式通过 ADB 按住空格，约 90 秒自动松开。更改键盘高度、悬浮模式、单手布局或导航栏后，坐标可能不匹配。快捷键控制的是豆包输入法，识别与发送由手机处理，命令本身不接收音频。桌面提示需要 notify-send。

### S5 低延迟快捷键

使用与轻述 APK 相同的 JDK 和 Android SDK，运行 `./build-talk.sh`，安装 `socat`，将 `phone-talk-key` 链接到 PATH 后重新启动 `phone-dictate --s5`。连接时会自动预热 SSH、ADB 和手机触控助手。助手只在 ADB shell 中运行，不安装 APK。它针对 Android 11 Pixel 2 XL，通过系统窗口信息检查轻述前台状态、豆包键盘归属和位置，通过 AppOps 确认收音状态。它不读取录音内容。其他 Android 版本可能无法使用该助手，移走 build/talk.jar 并重启连接即可禁用。

运行 `phone-talk --s5 --check` 检查是否显示「快速通道」。快捷键仍为按一次开始、再按一次结束，等待约 89 秒会尝试自动结束。切走应用或改变键盘布局后，请直接在手机上确认录音已结束。未构建助手时继续使用原来的长按方式。Hyprland Lua 绑定示例（请替换成自己键盘的截图键码）：

```lua
hl.bind("SUPER + ALT + code:135", hl.dsp.exec_cmd("~/.local/bin/phone-talk-key"))
```

## 从源码安装

保留完整仓库并用符号链接安装命令，Python 辅助模块需要留在脚本旁边。只用录制功能可跳过 Android 编译和 APK 安装。

轻述的 Linux 桌面需要 Wayland、wl-clipboard、Python 3.10+。接手机的机器需要 Android Platform Tools。应用支持 Android 8.0 及以上。编译需要 Bash、zip、JDK 17、Android SDK Platform 35 与 Build Tools 35.0.0。构建脚本默认使用 Android 的本地调试签名，首次构建如无密钥会创建调试密钥。升级请使用同一密钥。

```sh
git clone https://github.com/Bli-AIk/phone-dictate.git
cd phone-dictate
export ANDROID_HOME="$HOME/Android/Sdk"
./build.sh
mkdir -p "$HOME/.local/bin"
for tool in phone-dictate phone-talk phone-talk-key ai-capture phone-mic phone-record; do
  ln -s "$PWD/$tool" "$HOME/.local/bin/$tool"
done
./phone-dictate --install            # 仅安装，不启动同步
# 或在配置好 S5 后执行
./phone-dictate --s5 --install
```

请将用户本地 bin 目录加入 PATH。输入法另行安装，例如[豆包输入法官网](https://ime.doubao.com/pc)。轻述不修改系统输入法或替你同意第三方条款。

## S5 远程 USB

在 Linux 电脑的 `$XDG_CONFIG_HOME/phone-dictate/config.json`（默认 `$HOME/.config/phone-dictate/config.json`）配置 SSH 命令数组和远程 Python。只使用自己信任的配置，先验证 SSH 主机密钥。以下假定 SSH 已配置别名 s5，可免交互登录。

```json
{
  "ssh": ["ssh", "-T", "-o", "BatchMode=yes", "s5"],
  "python": "python"
}
```

远端需要 Python 3.10+ 与可从 PATH 调用的 adb。Windows 如需指定 Python 完整路径，请用 JSON 双反斜杠转义。命令必须保持标准输入输出为干净的二进制流，不能分配伪终端。同步和麦克风共用此配置。每次连接通过 SSH 传输对应的 Python 脚本，远程麦克风还会临时传输本机 scrcpy 服务端。远程电脑不需要安装本项目。无需开放 ADB 端口或允许 SSH 端口转发。

## 录制 AI 任务

### 低算力电脑的设计约定

录制时要给日常工作留出算力。每个音频片段由 **Gemini Helium 在同一次请求中完成听写、按标点分句、标注每个短句的起止时间**。电脑只负责采集、存储、调用 CLI、校验返回格式、换算相对时间和排列文档。不要增加本地语音识别、停顿检测、断句、音频对齐或离线分析兜底。详见[项目维护约定](AGENTS.md)。

新录音与补转共用同一条提示词。Gemini 直接返回纯 JSON 数组，每项包含 `start`、`end`（相对该音频片段的秒数）和 `text`。不使用 XML 标签或 Markdown 代码块。静音返回 `[]`，无法读取音频则返回 `{"error":"audio_unavailable"}` 并触发重试。

默认 60 秒是发送音频的间隔。时间轴中的短句各占一段，按 Gemini 返回的起点与截图、窗口事件交错排列。模型标注的时间可能有误差。结果无效时自动重试一次，仍失败则保留录音并显示补转命令。

### 环境

需要 Linux、Python 3.10+、PulseAudio 或 PipeWire 的 `pactl` 和 `parec`，以及已登录的 Antigravity CLI。通过 `agy models` 确认账号可使用 `gemini-helium-low`。没有 Hyprland 时仍可录音和收集截图。

在 Hyprland 上边操作边口述，使用原来的截图键。完成后直接粘贴剪贴板中的工程目录给 AI，让它从 INDEX.md 开始读。工程可以整体移动，图片和录音使用相对路径。

### 常用命令

```sh
ai-capture                     # 优先复用 phone_mic，否则调用 phone-mic --s5
ai-capture --usb               # 无现成 phone_mic 时使用本机 USB
ai-capture --source NAME       # 指定 pactl list short sources 中的音源
ai-capture --interval 30       # 改为每 30 秒分段
ai-capture --shots "$HOME/Pictures/Screenshots"  # 设置监听目录
ai-capture --output "$HOME/Documents/AI-Captures" # 设置工程父目录
ai-capture --on-finish copy    # 默认，复制路径并退出
ai-capture --on-finish print   # 只打印路径，不修改剪贴板
ai-capture --on-finish open    # 复制路径，并用 xdg-open 打开工程目录
ai-capture --after             # 录完才开始转写，仍然分段
ai-capture --retry "$project"  # 只补转缺失文本的录音
ai-capture --retry "$project" --segment-legacy  # 将旧版整段录音重新发给 Gemini 分句
```

- 使用手机时先解锁，避免同时打开输入法语音。等终端显示录制中后再说话。工具不会调音量，也不会停止原本就在运行的 phone_mic。
- 原来的全屏、区域、窗口截图均可用。只收录监听目录下新写完或移入的 PNG、JPEG 和 WebP，按照文件修改时间排列。也会收录其他程序存入该目录的新图。可用 --shots 指定监听目录。
- 在录制终端按回车打标记，也可先写备注再回车。记录前台应用类名和工作区切换，不记录窗口正文、键盘输入或点击位置。
- Ctrl+C 停止录音并等待转写。工程写完后默认用 wl-copy 复制目录的绝对路径（无引号、无换行），打印路径并退出进程。不会主动关闭终端或发送粘贴和回车。复制失败时仍可从终端取得路径。
- 用 `export AI_CAPTURE_ON_FINISH=copy` 设置默认动作，支持 `copy`、`print`、`open`。命令行 `--on-finish` 优先。补转默认只打印，可单独传参。录音异常退出时只打印。
- Ctrl+D 在录制或等待时取消本次操作，停止采集，终止本次本地 agy 调用并跳过队列，不再为尾段发起转写。已提交的请求可能在云端继续处理。取消时退出码为 130，目录位置只显示在终端提示里，不覆盖剪贴板。已保存的录音、截图和转写仍留在本地，工程标为「已取消」。若要恢复，请显式使用 `ai-capture --retry "$project"`。单独运行补转时按 Ctrl+D 只取消补转。
- 等待时再按一次 Ctrl+C 可中止剩余转写，按终端提示补转。未满一段的尾音同样保存。强制杀进程可能丢失尚未写盘的尾段。
- 默认按 60 秒分段，逐段通过 agy -p 调用 Gemini Helium Low。每次在独立临时目录中只放该段录音，截图不随转写发送。音频会交给云端服务，可能使用账户额度，并受 agy 的会话留存设置影响。
- 录音和截图留在本地工程中。默认父目录为 `$HOME/Documents/AI-Captures`，可用 `--output` 更改。正常完成时标准输出为工程路径，进度走标准错误。截图时间为文件保存时刻。
- 普通补转保留已有的旧版整段转写。显式使用 `--segment-legacy` 会把尚无分句结果的录音发给云端，成功后原文本保留为 `*.original.txt`。已有分句结果不会重复上传。
- `session.json` 是采集事件清单，生成时间轴时按录音起点加上模型返回的相对秒数。每段的 `*.segments.json` 是短句原始结果，`*.txt` 是方便复制的纯文本。需要校对时修改分句 JSON 的 text 字段，再执行普通补转刷新时间轴。

### 工程结构

```text
INDEX.md         AI 入口、阅读顺序和缺失片段统计
TIMELINE.json    按时间排序的短句、截图、应用与工作区变化、手动标记
session.json     事件时间、原始位置和工程内相对路径
audio/           每段的 WAV、TXT 和分句 JSON，失败时保留 ERR
screenshots/     原截图的副本
```

AI 只需先读 `INDEX.md`，再按 `TIMELINE.json` 的 `events` 顺序处理。字段 `t` 和 `end` 使用相对录制开始的秒数。语音时间由 Gemini 标注，截图时间来自文件。下面是简化的事件示例。

```json
[
  {"kind": "speech", "t": 3.5, "end": 4.8, "text": "把这里改一下，", "audio": "audio/0001.wav"},
  {"kind": "shot", "t": 4.9, "path": "screenshots/0001.png"},
  {"kind": "speech", "t": 5.2, "end": 6.5, "text": "按钮挪到右边。", "audio": "audio/0001.wav"}
]
```

默认监听 `$HOME/Pictures/Screenshots`。已有截图快捷键只要写入该目录即可。可选的 [Hyprland 截图示例](examples/screenshot.sh) 支持全屏、选区（`-s`）和窗口（`-w`），依赖 hyprshot、grim、slurp、jq、hyprctl、wl-copy 和 notify-send。

## 手机麦克风和独立录音

需要 Bash、flock、scrcpy（含音频采集支持）、Android 11+、pactl 和 pacat。本机 USB 模式还需要 FFmpeg。S5 模式使用本机与 scrcpy 版本配套的服务端，默认位置为 `/usr/share/scrcpy/scrcpy-server`，可设置 `SCRCPY_SERVER_PATH`。保持手机解锁，关闭其他正在占用手机麦克风的应用。

```sh
phone-mic                  # 本机 USB，Ctrl+C 关闭
phone-mic --s5             # 远程 USB
phone-mic --s5 SERIAL      # 指定设备
PHONE_MIC_SERIAL=SERIAL ai-capture
pactl list short sources   # 查看可用于 --source 的音源名
```

麦克风默认选择唯一已授权设备，多台时需指定。与轻述输入面板的 Pixel 筛选规则不同。只想录音时，安装 systemd 用户服务、PipeWire 的 pw-record、metaflac 和 notify-send，把 `phone-record` 绑定到快捷键，按一次开始，再按一次停止。默认写入 `$HOME/Music/Recordings`，可设置 `PHONE_RECORD_DIR`。它会复用已启动的 phone_mic，否则启动本机 USB 麦克风。使用 S5 时先单独启动 `phone-mic --s5`。

## 数据边界

- 手机应用不申请网络、麦克风、存储或无障碍权限。向电脑发送编辑框内容、所选动作或单独的回车请求。每次最多 32000 个 UTF-16 单元。
- 通过本地抽象 Unix 套接字通信，仅接受 Android shell 或 root 身份的连接。一次允许一个客户端。信任边界包括已获 USB 调试授权的主机、远程电脑及输入法。
- 识别音频可能由第三方输入法上传云端。phone-dictate 仅输出操作状态，不写转写历史。系统剪贴板及剪贴板历史工具仍可能保存文字。
- 连接失败时，先确认 USB 调试授权、手机已解锁、没有第二个客户端，以及本地 Wayland 会话可以运行 wl-copy。程序使用标准 ADB 服务端口 5037。
- 自动传送适合一次提交一段的输入法。输入法只返回最终结果时，无法显示中间语音。手机端未确认的草稿不保证在进程退出后保留。

## 验证

```sh
python3 -m unittest discover -s tests -v
```

离线测试使用模拟 ADB、SSH、剪贴板、按键、音源与转写服务，覆盖设备选择、远程音频、三种传送方式、独立回车、切换窗口、尾段保存、Ctrl+D 取消、断线恢复和补转。不会使用真实手机、麦克风或云端额度。

## 许可证

本项目源码采用 [MIT License](LICENSE)。Android SDK、scrcpy、输入法与云端服务分别遵循各自的许可或使用条款。
