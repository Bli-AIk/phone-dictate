"""Isolated capture tests. No real mic, window events, screenshots or network."""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import unittest
import wave

CLI = Path(__file__).resolve().parents[1] / "ai-capture"


class Capture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(os.environ, PATH=tmp.name+":"+os.environ["PATH"], TESTDIR=tmp.name)
        self.env.pop("HYPRLAND_INSTANCE_SIGNATURE",None)
        self.stub("parec", """import os, time
os.write(1, b'AB'*40000)
if not os.getenv('DISCONNECT'):
    time.sleep(20)
""")
        self.stub("agy", """import sys,os,pathlib
assert 'gemini-4-hydrogen-medium' in sys.argv
assert pathlib.Path('chunk.wav').is_file()
pathlib.Path(os.environ['TESTDIR'],'ran').touch()
if os.getenv('FAIL'):
    sys.exit(1)
assert "每遇一个逗号" in sys.argv[-1]
print('<transcript>[{"start":0.1,"end":0.2,"text":"测试，"},{"start":0.3,"end":0.4,"text":"好。"}]</transcript>')
""")

    def stub(self, name, body):
        file = self.home/name
        file.write_text("#!/usr/bin/env python3\n"+body)
        file.chmod(0o700)

    def capture(self,*args):
        shots=self.home/"shots"
        shots.mkdir()
        (shots/"old.png").write_bytes(b"old")
        p = subprocess.Popen([CLI,"--source","synthetic","--interval","2",
                              "--output",self.home/"out","--shots",shots,*args],
                             env=self.env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,text=True)
        try:
            for _ in range(150):
                if list(self.home.glob("out/*/audio/0001.wav")):
                    break
                time.sleep(.02)
            if not self.env.get("DISCONNECT"):
                (shots/"test.png").write_bytes(b"test")
                time.sleep(.3)
                self.assertEqual((self.home/"ran").exists(), "--after" not in args)
                p.send_signal(signal.SIGINT)
            root=Path(p.communicate(timeout=10)[0].strip())
            self.assertEqual(p.returncode, int(bool(self.env.get("DISCONNECT") or self.env.get("FAIL"))))
            for n,frames in enumerate([32000,8000],1):
                with wave.open(str(root/f"audio/{n:04}.wav")) as f:
                    self.assertEqual(f.getnframes(),frames)
            if not self.env.get("DISCONNECT"):
                self.assertEqual([x.read_bytes() for x in (root/"screenshots").iterdir()],[b"test"])
            return root
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()

    def test_after(self):
        root=self.capture("--after")
        self.assertEqual((root/"TIMELINE.md").read_text().count("· 测试，"),2)

    def test_disconnect(self):
        self.env["DISCONNECT"]="1"
        root=self.capture()
        self.assertIn("录制异常",json.loads((root/"session.json").read_text())["state"])

    def test_recover(self):
        self.env["FAIL"]="1"
        root=self.capture()
        self.assertIn("转写失败",(root/"TIMELINE.md").read_text())
        del self.env["FAIL"]
        subprocess.run([CLI,"--retry",root],env=self.env,check=True)
        self.assertEqual((root/"TIMELINE.md").read_text().count("· 测试，"),2)

    def test_upgrade_requires_explicit_flag(self):
        root = self.capture("--after")
        audio = root/"audio"
        (audio/"0001.segments.json").unlink()
        (audio/"0001.txt").write_text("旧版原文")
        (self.home/"ran").unlink()
        cmd = [CLI,"--retry",root]
        subprocess.run(cmd,env=self.env,check=True)
        self.assertFalse((self.home/"ran").exists())
        self.assertIn("旧版原文",(root/"TIMELINE.md").read_text())
        subprocess.run(cmd+["--segment-legacy"],env=self.env,check=True)
        self.assertEqual((audio/"0001.original.txt").read_text(),"旧版原文")
        text = (root/"TIMELINE.md").read_text()
        self.assertIn("00:00:02.100 – 00:00:02.200",text)
        self.assertEqual(text.count("· 好。"),2)

    def test_invalid_response(self):
        import runpy
        parse = runpy.run_path(str(CLI))["parse_segments"]
        for items in [
            [{"start":0,"end":2,"text":"好，继续。"}],
            [{"start":0,"end":3,"text":"越界。"}],
            [{"start":0,"end":1,"text":"前，"},{"start":0.5,"end":2,"text":"后。"}],
        ]:
            with self.assertRaises(ValueError):
                parse(json.dumps(items),2)
        self.assertEqual(parse("[]",2),[])
