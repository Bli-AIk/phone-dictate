"""Device selection shared between local ADB and the remote scrcpy bridge."""
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

from mic_devices import choose
from transport import remote_command


def main(mode, requested):
    if requested and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]*", requested):
        raise ValueError("Invalid device serial")
    if mode == "--usb":
        print(choose(requested))
        return
    jar = Path(os.environ.get("SCRCPY_SERVER_PATH", "/usr/share/scrcpy/scrcpy-server")).read_bytes()
    version = sp.check_output(["scrcpy", "--version"], text=True).split()[1]
    if not re.fullmatch(r"[0-9.]+", version):
        raise ValueError("Unsupported scrcpy version")
    root = Path(__file__).resolve().parent
    script = (root / "mic_devices.py").read_bytes() + b"\n" + (root / "mic_bridge.py").read_bytes()
    cmd, bootstrap = remote_command(script, version, str(len(jar)), requested or "-")
    # Replace the launcher so phone-mic can terminate SSH directly.
    with tempfile.TemporaryFile() as payload:
        payload.write(bootstrap + jar)
        payload.seek(0)
        os.dup2(payload.fileno(), 0)
        os.execvp(cmd[0], cmd)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (OSError, ValueError, RuntimeError, sp.SubprocessError) as error:
        sys.exit(str(error))
