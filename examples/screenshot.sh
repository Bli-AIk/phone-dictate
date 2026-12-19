#!/bin/bash

# 保存路径
DIR="$HOME/Pictures/Screenshots"
mkdir -p "$DIR"

# 生成带时间戳的文件名
FILE="screenshot_$(date +%Y-%m-%d_%H-%M-%S-%3N).png"

# 根据参数选择模式
MODE="output"   # 默认是全屏截图（整个显示器）

while getopts "sw" opt; do
    case $opt in
        s)
            MODE="region"   # 选区截图
            ;;
        w)
            MODE="window"   # 窗口截图
            ;;
        *) exit 2 ;;
    esac
done

if [[ $MODE == window ]]; then
    # 命名工作区（如 Win）没有数字 id，Hyprshot 1.3 的窗口筛选会报错。
    # 用 address 匹配各屏可见工作区，仍由 slurp 点选窗口。
    set -o pipefail
    monitors=$(hyprctl -j monitors) || { notify-send "截图失败" "无法读取显示器列表"; exit 1; }
    boxes=$(hyprctl -j clients | jq -r --argjson monitors "$monitors" '
        [$monitors[] | (.activeWorkspace, .specialWorkspace)
         | .address | select(. != null and . != "")] as $visible
        | .[] | select(.mapped and (.hidden | not))
        | select(.pinned or (.workspace.address | IN($visible[])))
        | "\(.at[0]),\(.at[1]) \(.size[0])x\(.size[1])"
    ') || { notify-send "截图失败" "无法读取窗口列表"; exit 1; }
    if [[ -z $boxes ]]; then
        notify-send "窗口截图" "当前没有可选窗口"
        exit 0
    fi
    geometry=$(slurp -r <<< "$boxes") || exit 0
    if ! grim -g "$geometry" "$DIR/$FILE"; then
        notify-send "截图失败" "无法截取所选窗口"
        exit 1
    fi
    if ! wl-copy --type image/png < "$DIR/$FILE"; then
        notify-send "截图已保存，复制失败" "$DIR/$FILE"
        exit 1
    fi
else
    hyprshot -m "$MODE" -o "$DIR" -f "$FILE"
    [[ -s "$DIR/$FILE" ]] || exit 0
fi

# 通知
notify-send "截图完成" "截图已保存到 $DIR/$FILE，并复制到剪贴板"
