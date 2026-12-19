"""Optional warm channel for the Pixel keyboard. Never sends text or audio."""
import os
from pathlib import Path
import select
import socket
import subprocess as sp
import sys
import threading
import time

from transport import remote_command

ROOT = Path(__file__).resolve().parent
JAR = ROOT / "build/talk.jar"
MESSAGES = {
    "started": ("轻述 · 请说话", "再次按快捷键结束"),
    "stopped": ("轻述 · 已结束", "文字按手机当前模式传送"),
    "idle": ("轻述 · 收音已结束", ""),
    "focus": ("轻述 · 请解锁并打开轻述", ""),
    "keyboard": ("轻述 · 请显示豆包标准键盘", "检查键盘高度、单手模式和导航栏"),
    "disconnected": ("轻述 · 手机未连接", "请重新运行 phone-dictate"),
    "unconfirmed": ("轻述 · 未确认收音状态", "请检查手机键盘"),
}


def address(s5):
    return Path(os.environ["XDG_RUNTIME_DIR"])/("phone-talk-fast-s5.sock" if s5 else "phone-talk-fast.sock")


def notify(status):
    title, text = MESSAGES.get(status, ("轻述 · 连接中断", "请检查手机收音状态"))
    try:
        sp.run(["notify-send","-a","轻述","-h","string:x-dunst-stack-tag:phone-talk",
                "-t","0" if status=="started" else "2500",title,text],
               timeout=2,check=False,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
    except (OSError,sp.TimeoutExpired):
        pass


def request(proc, command, timeout=4):
    if command:
        proc.stdin.write(command+b"\n")
        proc.stdin.flush()
    if not select.select([proc.stdout],[],[],timeout)[0]:
        raise TimeoutError("手机响应超时")
    result=proc.stdout.readline().decode().strip()
    if not result:
        raise ConnectionError("手机触控助手已断开")
    return result


def serve(s5, stop):
    script = ROOT/"talk_host.py"
    jar = JAR.read_bytes()
    cmd,raw = ([sys.executable, str(script),str(len(jar))], b"")
    if s5:
        cmd,raw = remote_command(script.read_bytes(),str(len(jar)))
    path = address(s5)
    with sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,start_new_session=True) as proc:
        try:
            proc.stdin.write(raw+jar)
            proc.stdin.flush()
            if request(proc,None,25)!="online":
                raise RuntimeError("手机触控助手启动失败")
            request(proc,b"check")
            with socket.socket(socket.AF_UNIX) as server:
                path.unlink(missing_ok=True)
                server.bind(str(path))
                path.chmod(0o600)
                server.listen(4)
                print("轻述 · 快捷键快速通道已就绪",file=sys.stderr,flush=True)
                deadline=None
                try:
                    while not stop.is_set() and proc.poll() is None:
                        if deadline and time.monotonic() >= deadline:
                            status=request(proc,b"cleanup")
                            deadline=None
                            threading.Thread(target=notify,args=(status,),daemon=True).start()
                        if not select.select([server],[],[],.25)[0]:
                            continue
                        conn,_=server.accept()
                        with conn:
                            conn.settimeout(.5)
                            try:
                                command=conn.recv(1)
                            except OSError:
                                continue
                            if command not in (b"T",b"C"):
                                continue
                            status=request(proc,b"toggle" if command==b"T" else b"check")
                            if command==b"T":
                                if status in ("started","unconfirmed"):
                                    deadline=time.monotonic()+89
                                elif status=="stopped":
                                    deadline=None
                                threading.Thread(target=notify,args=(status,),daemon=True).start()
                            try:
                                conn.sendall(status.encode())
                            except OSError:
                                pass
                finally:
                    path.unlink(missing_ok=True)
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except sp.TimeoutExpired:
                proc.terminate()


def start(s5):
    if not JAR.is_file() or not os.environ.get("XDG_RUNTIME_DIR"):
        return None
    stop=threading.Event()
    def run():
        try:
            serve(s5,stop)
        except (OSError,ValueError,RuntimeError,sp.SubprocessError) as exc:
            print(f"轻述 · 快速通道不可用，保留原按键方式：{exc}",file=sys.stderr)
    thread=threading.Thread(target=run,daemon=True)
    thread.start()
    return stop,thread
