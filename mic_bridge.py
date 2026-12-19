"""Sent after mic_devices.py to S5. Emit device line followed by stereo PCM."""
import os
import secrets
import tempfile
import socket
import subprocess as sp
import sys
import time

version, size, requested = sys.argv[1:]
jar = sys.stdin.buffer.read(int(size))
if len(jar) != int(size):
    sys.exit("Incomplete scrcpy server")
serial = choose("" if requested == "-" else requested)
adb = ["adb", "-s", serial]
scid = f"{secrets.randbits(31):08x}"
remote = f"/data/local/tmp/phone-mic-{scid}.jar"


def connect_audio():
    # Use the ADB smart socket directly. No extra listening port on S5.
    host = os.environ.get("ANDROID_ADB_SERVER_ADDRESS", "127.0.0.1")
    port = int(os.environ.get("ANDROID_ADB_SERVER_PORT", "5037"))
    sock = socket.create_connection((host, port), timeout=5)
    try:
        for service in ("host:transport:" + serial, "localabstract:scrcpy_" + scid):
            sock.sendall(f"{len(service):04x}{service}".encode())
            if b"".join(sock.recv(1) for _ in range(4)) != b"OKAY":
                raise ConnectionError("ADB service unavailable")
        if sock.recv(1) != b"\0":
            raise ConnectionError("scrcpy handshake failed")
        return sock
    except Exception:
        sock.close()
        raise


server = None
pushed = True
try:
    with tempfile.NamedTemporaryFile(suffix=".jar", delete=False) as tmp:
        tmp.write(jar)
        tmp.close()
        try:
            sp.run(adb + ["push", tmp.name, remote], stdin=sp.DEVNULL, stdout=sp.DEVNULL, check=True)
        finally:
            os.unlink(tmp.name)
    server = sp.Popen(adb + ["shell", "-T", f"CLASSPATH={remote}", "app_process", "/",
                      "com.genymobile.scrcpy.Server", version, "scid=" + scid,
                      "tunnel_forward=true", "video=false", "control=false", "audio_source=mic",
                      "audio_codec=raw", "raw_stream=true", "send_dummy_byte=true",
                      "cleanup=false", "power_on=false"], stdin=sp.DEVNULL, stdout=sys.stderr)
    for i in range(80):
        if server.poll() is not None:
            sys.exit("Android scrcpy server exited")
        try:
            audio = connect_audio()
            break
        except OSError as exc:
            if i == 10: print(exc, file=sys.stderr)
            time.sleep(0.1)
    else:
        sys.exit("No scrcpy audio connection")
    with audio:
        sp.run(adb + ["shell", "rm", "-f", remote], stdin=sp.DEVNULL, stdout=sp.DEVNULL, check=True)
        pushed = False
        block = audio.recv(4096)
        if len(block) < 4:
            sys.exit("No microphone data")
        sys.stdout.buffer.write(serial.encode() + b"\n")
        while block:
            sys.stdout.buffer.write(block)
            block = audio.recv(4096)
finally:
    if pushed:
        sp.run(adb + ["shell", "rm", "-f", remote], stdin=sp.DEVNULL, stdout=sp.DEVNULL)
    if server and server.poll() is None:
        try:
            server.wait(timeout=1.5)
        except sp.TimeoutExpired:
            server.terminate()
