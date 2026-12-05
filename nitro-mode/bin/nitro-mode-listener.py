#!/usr/bin/env python3
import socket
import struct
import subprocess
import time

TARGET_BUS = "PNP0C14:00"
TARGET_EVENT = 0x000000BC
DEBOUNCE_SEC = 1.5


def parse_attrs(buf: bytes):
    pos = 0
    while pos + 4 <= len(buf):
        length, attr_type = struct.unpack_from("<HH", buf, pos)
        if length < 4:
            break
        yield attr_type & 0x3FFF, buf[pos + 4 : pos + length]
        pos += (length + 3) & ~3


def bind_acpi_netlink() -> socket.socket:
    sock = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, 16)
    sock.bind((0, 0))
    sock.sendall(
        struct.pack("<IHHIIBBHHH11sB", 36, 16, 1, 1, 0, 3, 1, 0, 15, 2, b"acpi_event\x00", 0)
    )
    data = sock.recv(4096)
    gid = next(
        struct.unpack("<I", dict(parse_attrs(grp))[2])[0]
        for t, val in parse_attrs(data[20:])
        if t == 7
        for _, grp in parse_attrs(val)
        if dict(parse_attrs(grp)).get(1) == b"acpi_mc_group\x00"
    )
    sock.setsockopt(270, 1, struct.pack("I", gid))
    return sock


def main() -> None:
    sock = bind_acpi_netlink()
    last_trigger = 0.0
    while True:
        pkt = sock.recv(4096)
        for attr_type, val in parse_attrs(pkt[20:]):
            if attr_type == 1 and len(val) >= 44:
                _, bus, ev_type, _ = struct.unpack_from("<20s15sxII", val, 0)
                bus_name = bus.split(b"\x00")[0].decode(errors="ignore")
                if bus_name == TARGET_BUS and ev_type == TARGET_EVENT:
                    now = time.monotonic()
                    if now - last_trigger >= DEBOUNCE_SEC:
                        last_trigger = now
                        subprocess.run(["/usr/local/bin/nitro-mode", "toggle"], check=False)


if __name__ == "__main__":
    main()
