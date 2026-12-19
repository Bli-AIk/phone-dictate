"""Test both transports without a phone or a real SSH/ADB connection."""
import json
import os
from pathlib import Path
import socket
import subprocess as sp
import tempfile
import unittest

from bridge import receive
from mic_devices import select

ROOT = Path(__file__).resolve().parents[1]


class MicrophoneTests(unittest.TestCase):
    def test_selection(self):
        devices = "one\tdevice\ntwo\tunauthorized\n"
        self.assertEqual(select(devices, ""), "one")
        self.assertIsNone(select(devices, "two"))
        devices += "three\tdevice\n"
        with self.assertRaises(RuntimeError):
            select(devices, "")
        self.assertEqual(select(devices, "three"), "three")

    def test_remote_audio(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket() as srv:
            base = Path(tmp)

            def stub(name, body):
                path = base/name
                path.write_text("#!/bin/sh\nset -eu\n" + body)
                path.chmod(0o700)
                return str(path)

            ssh = stub("mock-ssh", 'exec sh -c "$*"')
            stub("scrcpy", 'echo "scrcpy 5.0.1"')
            stub("adb", """case "$1" in
              devices) printf 'one\\tdevice\\n' ;;
              -s) test "$2" = one
                  if test "$3" = push; then cmp "$4" "$SCRCPY_SERVER_PATH"; fi ;;
              *) exit 1 ;;
            esac""")
            jar = base/"fake.jar"
            jar.write_bytes(b"test\0\xff")
            cfg = base/"phone-dictate"
            cfg.mkdir()
            (cfg/"config.json").write_text(json.dumps({"ssh":[ssh], "python":"python3"}))
            srv.bind(("127.0.0.1", 0))
            srv.listen()
            srv.settimeout(5)
            env = dict(os.environ, PATH=tmp+":"+os.environ["PATH"], XDG_CONFIG_HOME=tmp,
                       SCRCPY_SERVER_PATH=str(jar), ANDROID_ADB_SERVER_ADDRESS="127.0.0.1",
                       ANDROID_ADB_SERVER_PORT=str(srv.getsockname()[1]))
            cmd = ["python3", ROOT/"mic.py"]
            self.assertEqual(sp.check_output(cmd+["--usb", ""],env=env), b"one\n")
            with sp.Popen(cmd+["--s5", ""], stdout=sp.PIPE, env=env) as proc:
                conn, _ = srv.accept()
                with conn:
                    conn.settimeout(5)
                    for prefix in (b"host:transport:one", b"localabstract:scrcpy_"):
                        request = receive(conn,int(receive(conn,4),16))
                        self.assertTrue(request.startswith(prefix))
                        conn.sendall(b"OKAY")
                    conn.sendall(b"\0audio-data")
                self.assertEqual(proc.communicate(timeout=5)[0], b"one\naudio-data")
                self.assertEqual(proc.returncode,0)
