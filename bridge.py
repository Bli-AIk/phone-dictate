"""Runs on the machine with the USB cable. Standard output is a JSON Lines stream."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time


def select_device(listing, requested=""):
    targets = []
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) < 2 or fields[1] != "device":
            continue
        if requested:
            match = fields[0] == requested
        else:
            match = "device:taimen" in fields or "model:Pixel_2_XL" in fields
        if match:
            targets.append(fields[0])
    if len(targets) > 1:
        raise RuntimeError("Multiple matching phones. Specify --serial.")
    return targets[0] if targets else None


def run(*args, timeout=15):
    return subprocess.check_output(["adb", *args], stdin=subprocess.DEVNULL,
                                   timeout=timeout).decode("utf-8", "replace")


def discover(serial):
    # A newly started Windows ADB server may report 'authorizing' briefly.
    for _ in range(8):
        found = select_device(run("devices", "-l"), serial)
        if found:
            return found
        time.sleep(0.4)
    raise RuntimeError("No matching device. Check USB debugging and authorization with adb devices -l.")


def receive(stream, size):
    buf = bytearray()
    while len(buf) < size:
        data = stream.recv(size-len(buf))
        if not data:
            raise ConnectionError("Disconnected from ADB")
        buf.extend(data)
    return bytes(buf)


def connect(serial):
    # Use the ADB server's private transport instead of opening a TCP forward.
    host = os.environ.get("ANDROID_ADB_SERVER_ADDRESS", "127.0.0.1")
    port = int(os.environ.get("ANDROID_ADB_SERVER_PORT", "5037"))
    sock = socket.create_connection((host, port), timeout=4)
    try:
        for endpoint in ("host:transport:" + serial, "localabstract:dev.phonedictate.bridge"):
            request = endpoint.encode()
            sock.sendall(b"%04x" % len(request) + request)
            if receive(sock, 4) != b"OKAY":
                raise ConnectionError("Phone app is not listening")
        sock.sendall(b"PHONE-DICTATE/1\n")
        if receive(sock, 6) != b"READY\n":
            raise ConnectionError("Wrong app version")
        sock.settimeout(None)
        return sock
    except BaseException:
        sock.close()
        raise


def forward_acks(sock):
    try:
        while (line := os.read(0, 4096)):
            sock.sendall(line)
    except OSError:
        pass
    finally:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def main():
    serial = discover("" if sys.argv[1] == "-" else sys.argv[1])
    size = int(sys.argv[2])
    if size:
        with tempfile.TemporaryDirectory() as tmp:
            apk = os.path.join(tmp, "phone-dictate.apk")
            with open(apk, "wb") as f:
                f.write(sys.stdin.buffer.read(size))
            if os.path.getsize(apk) != size:
                raise RuntimeError("Incomplete APK")
            result = run("-s", serial, "install", "-r", apk, timeout=90)
            if "Success" not in result:
                raise RuntimeError(result)
        print('{"installed":true}', flush=True)
        return
    run("-s", serial, "shell", "input", "keyevent", "KEYCODE_WAKEUP")
    result = run("-s", serial, "shell", "am", "start", "-W", "-n", "dev.phonedictate/.MainActivity")
    if "Error" in result:
        raise RuntimeError("Install the app first with --install")
    for attempt in range(15):
        try:
            sock = connect(serial)
            break
        except OSError:
            if attempt == 14:
                raise RuntimeError("Cannot reach the app. Unlock phone and check for another client.") from None
            time.sleep(0.2)
    with sock, sock.makefile("rb") as stream:
        print('{"ready":true}', flush=True)
        threading.Thread(target=forward_acks, args=(sock,), daemon=True).start()
        for line in stream:
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError) as err:
        sys.exit(str(err))
