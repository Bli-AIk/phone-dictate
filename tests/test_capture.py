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
        self.env.pop("AI_CAPTURE_ON_FINISH", None)
        self.stub("wl-copy", """import os, pathlib, sys
if os.getenv("COPY_FAIL"):
    sys.exit(1)
data = sys.stdin.buffer.read()
assert (pathlib.Path(data.decode())/"TIMELINE.json").is_file()
(pathlib.Path(os.environ["TESTDIR"])/"clipboard").write_bytes(data)
""")
        self.stub("xdg-open", """import os, pathlib, sys
(pathlib.Path(os.environ["TESTDIR"])/"opened").write_text(sys.argv[1])
""")
        self.stub("parec", """import os, time
os.write(1, b'AB'*40000)
if not os.getenv('DISCONNECT'):
    time.sleep(20)
""")
        self.stub("agy", """import sys,os,pathlib
assert 'gemini-helium-low' in sys.argv
assert pathlib.Path('chunk.wav').is_file()
pathlib.Path(os.environ['TESTDIR'],'ran').touch()
if os.getenv('FAIL'):
    sys.exit(1)
assert "每遇一个逗号" in sys.argv[-1]
assert "纯 JSON 数组" in sys.argv[-1] and "<transcript>" not in sys.argv[-1]
print('[{"start":0.1,"end":0.2,"text":"测试，"},{"start":0.3,"end":0.4,"text":"好。"}]')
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

    def events(self, root):
        self.assertFalse((root/"TIMELINE.md").exists())
        data = json.loads((root/"TIMELINE.json").read_text())
        self.assertEqual(data["unit"], "seconds")
        events = data["events"]
        self.assertEqual(events, sorted(events, key=lambda item: item["t"]))
        return events

    def test_after(self):
        root=self.capture("--after")
        self.assertEqual((self.home/"clipboard").read_bytes(), str(root).encode())
        self.assertEqual(sum(e.get("text") == "测试，" for e in self.events(root)),2)

    def test_disconnect(self):
        self.env["DISCONNECT"]="1"
        root=self.capture()
        self.assertIn("录制异常",json.loads((root/"session.json").read_text())["state"])

    def test_recover(self):
        self.env["FAIL"]="1"
        root=self.capture()
        self.assertIn("failed", [e.get("status") for e in self.events(root)])
        del self.env["FAIL"]
        subprocess.run([CLI,"--retry",root],env=self.env,check=True)
        self.assertEqual(sum(e.get("text") == "测试，" for e in self.events(root)),2)

    def test_upgrade_requires_explicit_flag(self):
        root = self.capture("--after")
        audio = root/"audio"
        # Existing structured output must never be uploaded again just because TXT is absent.
        (audio/"0002.txt").unlink()
        (audio/"0001.segments.json").unlink()
        (audio/"0001.txt").write_text("旧版原文")
        (self.home/"ran").unlink()
        cmd = [CLI,"--retry",root]
        subprocess.run(cmd,env=self.env,check=True)
        self.assertFalse((self.home/"ran").exists())
        self.assertIn("旧版原文", [e.get("text") for e in self.events(root)])
        subprocess.run(cmd+["--segment-legacy"],env=self.env,check=True)
        self.assertEqual((audio/"0001.original.txt").read_text(),"旧版原文")
        speech = [e for e in self.events(root) if e["kind"] == "speech"]
        self.assertEqual([e["text"] for e in speech],["测试，","好。"]*2)
        self.assertEqual((speech[2]["t"], speech[2]["end"]), (2.1, 2.2))
        self.assertEqual(speech[2]["audio"], "audio/0002.wav")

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

    def test_json_only_response(self):
        import runpy
        save = runpy.run_path(str(CLI))["save_response"]
        clip = self.home / "test.wav"
        for out in ("<transcript>[]</transcript>", "```json\n[]\n```",
                    '{"error":"audio_unavailable"}', '这里是结果：[]',
                    '[{"start":0,"end":1,"text":"测试","unknown":1}]'):
            with self.assertRaises(ValueError):
                save(clip, 1, out)
            self.assertFalse(clip.with_suffix(".segments.json").exists())
        save(clip, 1, "  []\n")
        self.assertEqual(json.loads(clip.with_suffix(".segments.json").read_text()), [])

    def test_finish_print(self):
        self.env["AI_CAPTURE_ON_FINISH"]="print"
        self.capture()
        self.assertFalse((self.home/"clipboard").exists())

    def test_finish_open(self):
        self.env["AI_CAPTURE_ON_FINISH"]="print"
        root=self.capture("--on-finish","open")
        for name in ("clipboard","opened"):
            self.assertEqual((self.home/name).read_text(),str(root))

    def test_copy_failure_still_prints(self):
        self.env["COPY_FAIL"]="1"
        root=self.capture()
        self.assertTrue((root/"INDEX.md").exists())

    def cancel_session(self, *, after=False, waiting=False):
        import pty
        self.stub("agy", """import os, pathlib, time
with (pathlib.Path(os.environ["TESTDIR"])/"calls").open("a") as f:
    print(os.getpid(),file=f)
time.sleep(45)
""")
        master, slave = pty.openpty()
        self.addCleanup(os.close,master)
        self.addCleanup(os.close,slave)
        args = [CLI,"--source","synthetic","--interval","1",
                "--output",self.home/"out","--shots",self.home/"shots","--on-finish","open"]
        if after:
            args.append("--after")
        proc = subprocess.Popen(args,env=self.env,stdin=slave,stdout=subprocess.PIPE)
        calls = self.home/"calls"
        try:
            for _ in range(200):
                if list(self.home.glob("out/*/audio/0002.wav")):
                    break
                time.sleep(.02)
            root = next((self.home/"out").iterdir())
            if waiting:
                proc.send_signal(signal.SIGINT)
            if not after or waiting:
                for _ in range(200):
                    if calls.exists() and calls.stat().st_size:
                        break
                    time.sleep(.02)
                self.assertTrue(calls.exists())
            os.write(master,b"unfinished note\x04" if after else b"\x04")
            stdout,_ = proc.communicate(timeout=6)
            self.assertEqual(proc.returncode,130)
            self.assertFalse(stdout)
            self.assertFalse((self.home/"clipboard").exists())
            self.assertFalse((self.home/"opened").exists())
            self.assertEqual(json.loads((root/"session.json").read_text())["state"],"已取消")
            self.assertEqual([e["status"] for e in self.events(root) if e["kind"]=="audio"],
                             ["cancelled"]*3)
            if after and not waiting:
                self.assertFalse(calls.exists())
            else:
                pids = calls.read_text().splitlines()
                self.assertEqual(len(pids),1)
                with self.assertRaises(ProcessLookupError):
                    os.kill(int(pids[0]),0)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

    def test_cancel_live_and_queue(self):
        self.cancel_session()

    def test_cancel_before_upload(self):
        self.cancel_session(after=True)

    def test_cancel_while_waiting(self):
        self.cancel_session(after=True,waiting=True)
