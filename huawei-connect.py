#!/usr/bin/env python3
"""Start the NCM data session on a Huawei E3372 stick-mode modem."""

import glob
import os
import subprocess
import sys
import time

import serial

APN = os.environ.get("HUAWEI_APN", "free")
BAUD = 115200
PORT_WAIT_SECONDS = 60
CONNECT_WAIT_SECONDS = 30
NET_WAIT_SECONDS = 20


def at_command(port, command, timeout=3):
    """Send one AT command and collect the response."""
    port.reset_input_buffer()
    port.write((command + "\r").encode())
    response = b""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        chunk = port.read(4096)
        if chunk:
            response += chunk
            if b"OK\r" in response or b"ERROR" in response:
                break
        time.sleep(0.05)
    return response.decode(errors="replace")


def candidate_ports():
    """Return control ports for Huawei modems, preferred port first."""
    paths = glob.glob("/dev/serial/by-id/usb-HUAWEI_MOBILE_*-if01-port0")
    paths += glob.glob("/dev/ttyUSB[0-9]*")
    seen = set()
    result = []
    for path in paths:
        real = os.path.realpath(path)
        if real not in seen:
            seen.add(real)
            result.append(real)
    return result


def ncm_interface():
    """Find the network interface driven by huawei_cdc_ncm."""
    for driver in glob.glob("/sys/class/net/*/device/driver"):
        if os.path.basename(os.path.realpath(driver)) == "huawei_cdc_ncm":
            return driver.split("/")[-3]
    return None


def wait_for_address(interface):
    """Wait until networkd has configured an IPv4 address."""
    deadline = time.monotonic() + NET_WAIT_SECONDS
    while time.monotonic() < deadline:
        result = subprocess.run(
            ["ip", "-4", "-o", "addr", "show", "dev", interface],
            capture_output=True,
            text=True,
        )
        if result.stdout.strip():
            return True
        time.sleep(1)
    return False


def try_connect(path):
    """Try one serial port. Return the interface name on success."""
    try:
        port = serial.Serial(path, BAUD, timeout=0.2)
    except (OSError, serial.SerialException):
        return None

    try:
        if "OK" not in at_command(port, "AT", 2):
            return None
        status = at_command(port, "AT^NDISSTATQRY?", 3)
        if "NDISSTATQRY: 1" not in status:
            reply = at_command(port, 'AT^NDISDUP=1,1,"%s"' % APN, 10)
            if "ERROR" in reply:
                return None
            deadline = time.monotonic() + CONNECT_WAIT_SECONDS
            while time.monotonic() < deadline:
                if "NDISSTAT: 1" in reply or "NDISSTATQRY: 1" in reply:
                    break
                time.sleep(2)
                reply = at_command(port, "AT^NDISSTATQRY?", 3)
            else:
                return None

        interface = ncm_interface()
        if not interface:
            return None
        subprocess.run(["networkctl", "reconfigure", interface], check=False)
        return interface if wait_for_address(interface) else None
    finally:
        port.close()


def main():
    deadline = time.monotonic() + PORT_WAIT_SECONDS
    while time.monotonic() < deadline:
        for path in candidate_ports():
            interface = try_connect(path)
            if interface:
                print("Huawei dongle connected on %s" % interface)
                return 0
        time.sleep(2)
    print("Huawei dongle did not connect", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
