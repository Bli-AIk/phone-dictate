"""No device, real clipboard or SSH server is used."""
import json
import os
from pathlib import Path
import socket
import subprocess as sp
import tempfile
import unittest

from bridge import receive, select_device

ROOT = Path(__file__).resolve().parents[1]
LIST = """List of devices attached
other device model:Other device:generic
abc unauthorized model:Pixel_2_XL device:taimen
p1 device product:taimen model:Pixel_2_XL device:taimen transport_id:2
"""


class DictateTests(unittest.TestCase):
    def test_devices(self):
        self.assertEqual(select_device(LIST), "p1")
        self.assertEqual(select_device(LIST, "other"), "other")
        self.assertIsNone(select_device(LIST, "abc"))
        self.assertIsNone(select_device("other device model:Pixel_2"))
        with self.assertRaises(RuntimeError):
            select_device(LIST + "p2 device device:taimen\n")

    def simulate(self, remote, fail, mode=None, window="kitty", switch=False):
        with tempfile.TemporaryDirectory() as d, socket.socket() as srv:
            def stub(name, body):
                file = Path(d, name)
                file.write_text("#!/bin/sh\nset -eu\n" + body)
                file.chmod(0o700)
                return str(file)
            stub("adb", "case $1 in devices) echo '"+LIST+"' ;; -s) test \"$2\" = p1 ;; *) exit 1 ;; esac")
            stub("wl-copy", "cat > \"$OUTPUT\"; exit " + ("1" if fail else "0"))
            stub("wl-paste", 'cat "$OUTPUT"')
            stub("wtype", 'echo "$*" >> "$OUTPUT.keys"')
            stub("hyprctl", 'addr=abc\n' +
                 ('if test -e "$OUTPUT.keys"; then addr=def; fi\n' if switch else '') +
                 """printf '{"address":"%s","class":"%s","pid":1}' "$addr" """ + window)
            cfg = Path(d, "phone-dictate")
            cfg.mkdir()
            fake = stub("ssh-mock", 'exec sh -c "$*"')
            (cfg / "config.json").write_text(json.dumps({"ssh":[fake], "python":"python3"}))
            srv.bind(("127.0.0.1", 0))
            srv.listen()
            srv.settimeout(6)
            dest = Path(d,"clipboard")
            env = dict(os.environ, XDG_RUNTIME_DIR="", XDG_CONFIG_HOME=d, PATH=d+":"+os.environ["PATH"],
                       ANDROID_ADB_SERVER_PORT=str(srv.getsockname()[1]),
                       ANDROID_ADB_SERVER_ADDRESS="127.0.0.1", OUTPUT=str(dest))
            args = [ROOT / "phone-dictate"] + (["--s5"] if remote else [])
            proc = sp.Popen(args, env=env, stdout=sp.PIPE, stderr=sp.PIPE)
            try:
                conn, _ = srv.accept()
                with conn:
                    conn.settimeout(4)
                    for query in (b"host:transport:p1", b"localabstract:dev.phonedictate.bridge"):
                        size = int(receive(conn,4),16)
                        self.assertEqual(receive(conn,size),query)
                        conn.sendall(b"OKAY")
                    self.assertEqual(receive(conn,16),b"PHONE-DICTATE/1\n")
                    conn.sendall(b"READY\n")
                    with conn.makefile("rb") as reader:
                        for n, text in enumerate(["中文 + Codex\n不要提交 & echo $HOME", "请用 Kotlin 修改 🎙️"]):
                            keys = Path(d, "clipboard.keys")
                            keys.unlink(missing_ok=True)
                            event = dict(id=n, text="" if mode == "return" else text)
                            if mode:
                                event["mode"] = mode
                            payload = json.dumps(event,ensure_ascii=False)
                            conn.sendall((payload+"\n").encode())
                            ack = json.loads(reader.readline())
                            self.assertEqual(ack["id"], n)
                            self.assertEqual(ack["ok"], not (fail or switch))
                            self.assertTrue(ack["message"])
                            expected = ["-k Return"] if mode == "return" else []
                            if mode in ("paste", "enter") and not fail:
                                expected.append("-M ctrl -M shift -k v -m shift -m ctrl"
                                                if window == "kitty" else "-M ctrl -k v -m ctrl")
                                if mode == "enter" and not switch:
                                    expected.append("-k Return")
                            self.assertEqual(keys.read_text().splitlines() if keys.exists() else [], expected)
                            if mode == "return":
                                self.assertFalse(dest.exists())
                            else:
                                self.assertEqual(dest.read_text(),text)
            finally:
                try:
                    out, err = proc.communicate(timeout=6)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.communicate()
                    raise
            self.assertNotIn("中文".encode(),out+err)
            self.assertNotIn(b"Fatal Python error",err)

    def test_usb(self):
        self.simulate(False, False)

    def test_s5(self):
        self.simulate(True, False)

    def test_clipboard_error(self):
        self.simulate(True, True)

    def test_return_without_clipboard(self):
        self.simulate(True, False, "return")

    def test_phone_modes(self):
        self.simulate(True, False, "copy")
        self.simulate(True, False, "paste", "firefox")
        self.simulate(True, False, "enter")
        self.simulate(True, True, "enter")

    def test_focus_switch_blocks_return(self):
        self.simulate(True, False, "enter", switch=True)
