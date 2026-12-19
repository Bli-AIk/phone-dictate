"""Prepare the same SSH transport for text and audio, including Windows hosts."""
import json
import os
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "phone-dictate/config.json"


def remote_command(script, *args):
    if not CONFIG.is_file():
        raise RuntimeError(f"请先设置 S5 的 SSH 命令和远程 Python 路径：{CONFIG}")
    cfg = json.loads(CONFIG.read_text())
    py = cfg.get("python", "python")
    # The remote command must work under Windows cmd.exe as well as a POSIX shell.
    launch = f'"{py}" -u -c "import sys;exec(sys.stdin.buffer.read({len(script)}))"'
    if " " not in py:
        launch = launch.replace(f'"{py}"', py, 1)
    return [*cfg["ssh"], launch, *args], script
