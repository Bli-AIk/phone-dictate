# 轻述 · phone-dictate

用 Android 手机的输入法给 Linux 电脑口述提示词。适合 Codex CLI、Claude Code、编辑器和浏览器。电脑端只接收文字，不运行语音识别模型，不模拟按键或回车。

## 日常使用

先在手机上安装轻述，在 Android 设置中自行启用喜欢的语音输入法。打开 USB 调试，只授权可信电脑。电脑运行下列命令之一。

```sh
phone-dictate             # 手机插本机 USB
phone-dictate --s5        # 手机插远程电脑，见下方配置
```

1. 解锁手机。轻述显示绿色「电脑已连接」后，就可以输入。无需配对码。
2. 用豆包输入法时，长按**键盘空格键**说话，松开让输入法转成文字。也可以用键盘上的「点击说话」。语音手势、取消方式、麦克风权限及识别过程由输入法控制。
3. 开启「自动复制」时，轻述在输入法结束组词且文字稳定 1.2 秒后发送。电脑成功写入剪贴板并返回确认后，手机清空已发送的文字。失败时保留原文。
4. 长段口述建议关闭「自动复制」，以免输入法分段提交导致前段剪贴板被覆盖。在手机上改好再点「复制到电脑」，也可以按住该按钮，松开复制、上滑取消。这里取消的是复制，草稿仍在。
5. 在电脑终端按 Ctrl+Shift+V 粘贴，核对后自行发送。电脑 CLI 用 Ctrl+C 断开。退出手机应用或拔线后，重新运行命令即可。

默认只匹配一台已授权的 Pixel 2 XL（taimen）。多台匹配时拒绝猜测，其他手机须显式指定。序列号取自接线机器的 `adb devices -l`。

```sh
phone-dictate --serial SERIAL
phone-dictate --s5 --serial SERIAL
```

## 从源码安装

Linux 桌面需要 Wayland、wl-clipboard、Python 3.10+。接手机的机器需要 Android Platform Tools。应用支持 Android 8.0 及以上。编译需要 Bash、zip、JDK 17、Android SDK Platform 35 与 Build Tools 35.0.0。构建脚本默认使用 Android 的本地调试签名，首次构建如无密钥会创建调试密钥。升级请使用同一密钥。

```sh
git clone https://github.com/Bli-AIk/phone-dictate.git
cd phone-dictate
export ANDROID_HOME="$HOME/Android/Sdk"
./build.sh
mkdir -p "$HOME/.local/bin"
ln -s "$PWD/phone-dictate" "$HOME/.local/bin/phone-dictate"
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

远端需要 Python 3.10+ 与可从 PATH 调用的 adb。Windows 如需指定 Python 完整路径，请用 JSON 双反斜杠转义。命令必须保持标准输入输出为干净的二进制流，不能分配伪终端。SSH 仅在本次运行中把 bridge.py 送至远程 Python 解释执行；远程电脑不需要安装本项目。无需开放 ADB 端口或允许 SSH 端口转发。

## 数据边界

- 手机应用不申请网络、麦克风、存储或无障碍权限。仅发送本应用编辑框的内容。每次最多 32000 个 UTF-16 单元。
- 通过本地抽象 Unix 套接字通信，仅接受 Android shell 或 root 身份的连接。一次允许一个客户端。信任边界包括已获 USB 调试授权的主机、远程电脑及输入法。
- 识别音频可能由第三方输入法上传云端。电脑 CLI 仅输出复制字数，不写转写历史。系统剪贴板及剪贴板历史工具仍可能保存文字。
- 连接失败时，先确认 USB 调试授权、手机已解锁、没有第二个客户端，以及本地 Wayland 会话可以运行 wl-copy。程序使用标准 ADB 服务端口 5037。
- 自动复制适合一次提交一段的输入法。输入法只返回最终结果时，无法显示中间语音。手机端未确认的草稿不保证在进程退出后保留。

## 验证

```sh
python3 -m unittest discover -s tests -v
```

离线测试覆盖设备筛选、USB 与 SSH 两种启动方式、协议握手、中文多行文本、回执和剪贴板失败。测试使用模拟 ADB 与模拟剪贴板，不连接真实手机。
