"""Stream the temporary DEX helper to a single Pixel over the selected ADB server."""
import os
import re
import secrets
import subprocess as sp
import sys
import tempfile
import time

jar = sys.stdin.buffer.read(int(sys.argv[1]))
if len(jar) != int(sys.argv[1]):
    sys.exit("Incomplete talk helper")
for _ in range(10):
    try:
        listing = sp.check_output(["adb","devices","-l"],stdin=sp.DEVNULL,text=True,timeout=12)
    except sp.CalledProcessError:
        if _ == 9:
            raise
        time.sleep(.4)
        continue
    phones = [r[0] for line in listing.splitlines() if len(r:=line.split())>=2 and r[1]=="device"
              and ("device:taimen" in r or "model:Pixel_2_XL" in r)]
    if phones:
        break
    time.sleep(.3)
if len(phones)!=1:
    sys.exit("Need one Pixel 2 XL")
adb=["adb","-s",phones[0]]
details=sp.check_output(adb+["shell","wm size; wm density; cmd package list packages -U com.bytedance.android.doubaoime"],
                        stdin=sp.DEVNULL,text=True)
uid=re.search(r"package:com.bytedance.android.doubaoime uid:(\d+)",details)
if not uid or "1440x2880" not in details or "density: 560" not in details or "Override" in details:
    sys.exit("Unsupported phone layout or keyboard")
dest="/data/local/tmp/phone-talk-"+secrets.token_hex(6)+".jar"
with tempfile.TemporaryDirectory() as tmp:
    path=os.path.join(tmp,"talk.jar")
    with open(path,"wb") as out:
        out.write(jar)
    sp.run(adb+["push",path,dest],stdin=sp.DEVNULL,stdout=sp.DEVNULL,check=True)
try:
    sys.exit(sp.call(adb+["shell","-T",f"CLASSPATH={dest} app_process / dev.phonedictate.Talk {uid[1]}"]))
finally:
    sp.run(adb+["shell","rm","-f",dest],stdin=sp.DEVNULL,stdout=sp.DEVNULL,timeout=5)
