"""Control the Doubao space bar on a Pixel 2 XL, never forward speech data."""
import os
import subprocess as sp
import sys

# The gesture belongs to a single Android shell. EOF and a bounded read
# release it even if the computer or its SSH connection disappears.
CHECK = """
case "$(wm size | tail -1)" in *' 1440x2880') ;; *) echo layout; exit 1;; esac
case "$(wm density | tail -1)" in *' 560') ;; *) echo layout; exit 1;; esac
grep -q ' 03 [0-9]* @dev.phonedictate.bridge$' /proc/net/unix || { echo disconnected; exit 1; }
ime=$(dumpsys input_method)
echo "$ime" | grep -q 'mCurId=com.bytedance.android.doubaoime/' || { echo keyboard; exit 1; }
echo "$ime" | grep -q 'mInputShown=true' || { echo keyboard; exit 1; }
dumpsys window | grep 'mCurrentFocus=.* dev.phonedictate/dev.phonedictate.MainActivity}' >/dev/null || { echo focus; exit 1; }
"""
HOLD = """
release_key() { input touchscreen motionevent UP 710 2600; }
trap release_key EXIT
input touchscreen motionevent DOWN 710 2600 || exit 1
sleep 0.55
echo held
read -t 90 answer
trap - EXIT
release_key && echo released
"""


def main():
    listing = sp.check_output(["adb","devices","-l"],stdin=sp.DEVNULL,text=True)
    phones = [row[0] for line in listing.splitlines() if len(row := line.split()) >= 2
              and row[1]=="device" and ("device:taimen" in row or "model:Pixel_2_XL" in row)]
    if len(phones) != 1:
        sys.exit("Need one authorized Pixel 2 XL")
    check_only = sys.argv[1] == "check"
    script = CHECK + ("echo ready" if check_only else HOLD)
    # SSH bootstrap uses unbuffered stdin. adb inherits the remaining pipe.
    args = ["adb", "-s", phones[0], "shell", "-T", script]
    if os.name == "nt":
        sys.exit(sp.call(args))
    os.execvp(args[0],args)


if __name__ == "__main__":
    main()
