"""ADB microphone selection for local and remote hosts."""
import subprocess as sp
import time


def select(listing, requested):
    devices = [row[0] for line in listing.splitlines()
               if len(row := line.split()) >= 2 and row[1] == "device"]
    if requested:
        return requested if requested in devices else None
    if len(devices) > 1:
        raise RuntimeError("Multiple ADB devices. Set PHONE_MIC_SERIAL or specify a serial.")
    return devices[0] if devices else None


def choose(requested):
    for _ in range(8):
        listing = sp.check_output(["adb", "devices"], stdin=sp.DEVNULL, text=True)
        serial = select(listing, requested)
        if serial:
            return serial
        time.sleep(.4)
    raise RuntimeError("No matching authorized device. Check adb devices.")
