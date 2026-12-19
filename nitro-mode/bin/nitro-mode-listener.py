#!/usr/bin/env python3
import os
import re
import signal
import subprocess
import time

PROBE_NAME = "acer_ev"
INSTANCE_NAME = "nitro_mode"
TARGET_FN = 0x7
TARGET_KEY = 0x5
DEBOUNCE_SEC = 1.5
NITRO_MODE_BIN = "/usr/local/bin/nitro-mode"

PROBE_DEF = (
    f"p:{PROBE_NAME} acer_wmi:acer_wmi_notify "
    "type=+0(%di):u32 len=+4(%di):u32 "
    "fn=+0(+8(%di)):x8 key=+1(+8(%di)):x8 state=+2(+8(%di)):x16"
)

LINE_RE = re.compile(
    r"type=(\d+)\s+len=(\d+)\s+"
    r"fn=(0x[0-9a-fA-F]+|\d+)\s+"
    r"key=(0x[0-9a-fA-F]+|\d+)\s+"
    r"state=(0x[0-9a-fA-F]+|\d+)"
)


def find_tracefs() -> str:
    for path in ("/sys/kernel/tracing", "/sys/kernel/debug/tracing"):
        if os.path.isdir(path) and os.path.exists(os.path.join(path, "kprobe_events")):
            return path
    raise RuntimeError("tracefs kprobe_events is not available")


def write_file(path: str, content: str, append: bool = False) -> None:
    flags = os.O_WRONLY | (os.O_APPEND if append else 0)
    fd = os.open(path, flags)
    try:
        os.write(fd, content.encode("utf-8"))
    finally:
        os.close(fd)


def teardown_probe(tracefs: str) -> None:
    instance_dir = os.path.join(tracefs, "instances", INSTANCE_NAME)
    for path in (
        os.path.join(instance_dir, "events", "kprobes", PROBE_NAME, "enable"),
        os.path.join(tracefs, "events", "kprobes", PROBE_NAME, "enable"),
    ):
        try:
            write_file(path, "0\n")
        except OSError:
            pass
    try:
        os.rmdir(instance_dir)
    except OSError:
        pass
    try:
        write_file(
            os.path.join(tracefs, "kprobe_events"),
            f"-:kprobes/{PROBE_NAME}\n",
            append=True,
        )
    except OSError:
        pass


def setup_probe(tracefs: str) -> str:
    teardown_probe(tracefs)
    write_file(
        os.path.join(tracefs, "kprobe_events"),
        f"{PROBE_DEF}\n",
        append=True,
    )
    instance_dir = os.path.join(tracefs, "instances", INSTANCE_NAME)
    os.makedirs(instance_dir, exist_ok=True)
    write_file(os.path.join(instance_dir, "tracing_on"), "1\n")
    write_file(
        os.path.join(instance_dir, "events", "kprobes", PROBE_NAME, "enable"),
        "1\n",
    )
    return os.path.join(instance_dir, "trace_pipe")


def handle_stop(signum, frame) -> None:
    raise SystemExit(0)


def main() -> None:
    signal.signal(signal.SIGTERM, handle_stop)
    signal.signal(signal.SIGINT, handle_stop)

    tracefs = find_tracefs()
    while True:
        try:
            pipe_path = setup_probe(tracefs)
            break
        except OSError as exc:
            print(f"Waiting for acer_wmi_notify kprobe ({exc})...", flush=True)
            time.sleep(2)

    print(
        f"Listening on {pipe_path} for fn=0x{TARGET_FN:x} key=0x{TARGET_KEY:x}",
        flush=True,
    )
    last_trigger = 0.0
    try:
        with open(pipe_path, "r", encoding="utf-8", errors="replace", buffering=1) as fh:
            for line in fh:
                match = LINE_RE.search(line)
                if not match:
                    continue
                acpi_type, buf_len, fn, key, state = (int(g, 0) for g in match.groups())
                if acpi_type == 3 and buf_len >= 4 and fn == TARGET_FN and key == TARGET_KEY:
                    now = time.monotonic()
                    if now - last_trigger >= DEBOUNCE_SEC:
                        last_trigger = now
                        print(
                            f"Mode button matched (fn=0x{fn:x} key=0x{key:x} state=0x{state:x}); toggling",
                            flush=True,
                        )
                        subprocess.run([NITRO_MODE_BIN, "toggle"], check=False)
    finally:
        teardown_probe(tracefs)


if __name__ == "__main__":
    main()
