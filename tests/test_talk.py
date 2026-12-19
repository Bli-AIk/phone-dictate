"""Exercise both invocations without touching a real device or microphone."""
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1]/"phone-talk"


class TalkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.env = dict(os.environ, XDG_CONFIG_HOME=tmp.name, XDG_RUNTIME_DIR=tmp.name,
                        PATH=tmp.name+":"+os.environ["PATH"])
        def stub(name, body):
            file = self.base/name
            file.write_text("#!/bin/sh\nset -eu\n"+body)
            file.chmod(0o700)
            return str(file)
        ssh = stub("mock-ssh",'exec sh -c "$*"')
        cfg = self.base/"phone-dictate"
        cfg.mkdir()
        (cfg/"config.json").write_text(json.dumps({"ssh":[ssh],"python":"python3"}))
        stub("notify-send","exit 0")
        stub("adb",'''if test "$1" = devices; then
  echo "one device model:Pixel_2_XL device:taimen"
  exit
fi
test "$2" = one
case "$5" in
  *motionevent*) echo held; read -r stop; test "$stop" = stop; echo released ;;
  *) echo ready ;;
esac
''')

    def test_check_is_read_only(self):
        result = sp.check_output([CLI,"--s5","--check"],env=self.env,timeout=6,text=True)
        self.assertIn("已就绪",result)

    def test_press_twice(self):
        for flags in ([],["--s5"]):
            with sp.Popen([CLI,*flags],env=self.env,stdout=sp.PIPE,text=True) as first:
                try:
                    self.assertIn("请说话", first.stdout.readline())
                    sp.run([CLI,*flags],env=self.env,check=True,timeout=5)
                    output,_=first.communicate(timeout=6)
                    self.assertIn("已松开",output)
                    self.assertEqual(first.returncode,0)
                finally:
                    if first.poll() is None:
                        first.kill()

    def test_warm_channel(self):
        import socket
        import shutil
        if not shutil.which("socat"):
            self.skipTest("socat not installed")
        with socket.socket(socket.AF_UNIX) as service:
            service.bind(str(self.base/"phone-talk-fast-s5.sock"))
            service.listen(1)
            service.settimeout(3)
            for key, cmd in [(True,b"C"),(True,b"T"),(False,b"C"),(False,b"T")]:
                args = [CLI.with_name("phone-talk-key")] if key else [CLI,"--s5"]
                if cmd == b"C":
                    args.append("--check")
                with sp.Popen(args,env=self.env,stdout=sp.PIPE) as proc:
                    conn,_=service.accept()
                    with conn:
                        self.assertEqual(conn.recv(1),cmd)
                        if not key or cmd==b"C":
                            conn.sendall(b"ready" if cmd==b"C" else b"started")
                    proc.communicate(timeout=4)
                    self.assertEqual(proc.returncode,0)
