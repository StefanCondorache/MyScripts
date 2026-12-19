# Acer Nitro ANV16-42 Mode Button Controller

A hardware-specific mode toggle daemon and state controller built specifically for the **Acer Nitro ANV16-42** (`RX_SKF` motherboard, AMD Ryzen 7 260, BIOS `V1.15`) running Arch Linux with `i3` and the `Licenta` quantitative trading stack.

> **Hardware Specificity Notice:** This setup relies on raw firmware and ACPI/WMI interfaces unique to the **Acer Nitro ANV16-42 (`RX_SKF`)** chassis and will not work out-of-the-box on other laptops without re-mapping the ACPI/WMI event codes. Specifically, the dedicated physical **Mode button** (mounted above `F1`–`F2` with the amber LED bar) bypasses the PS/2 (`i8042`) keyboard matrix and `acer_wmi` input keycodes, instead firing an Embedded Controller interrupt (`GPE 0x0A`) that broadcasts the shared WMI notification `0x000000bc` (`PNP0C14:00`). Because other hotkeys (such as `Fn+F1` mute) also share `0x000000bc`, `/usr/local/bin/nitro-mode-listener.py` attaches a dedicated `tracefs` kprobe instance (`nitro_mode`) to `acer_wmi:acer_wmi_notify` and triggers **only** on `fn=0x7`, `key=0x5` (ignoring `Fn+F1`'s `fn=0x1`, `key=0x4a`).

## Operating Modes

Pressing the physical Mode button cycles sequentially through three states (`laptop` → `trading` → `normal` → `laptop`):

| Mode | Purpose | System & Desktop Overhead | Trading Backends (`postgresql`, `valkey`, `ollama`) | Trading Services (`quant-live`, `quant-jarvis`, timers) | Workspace Layout (`i3`) | Power Profile |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`trading`** | Minimal server mode | Stopped (`brave`, `spotify`, `bluetooth`, `avahi`, `usbmuxd`, `udisks2`, `pipewire`/`wireplumber`, `gvfs-*`, DPMS off) | **Running** | **Running** | `btop` on `$ws1`, `dashboard --admin` on `$ws2` | `performance` |
| **`normal`** | Full desktop with trading active | **Restored** (audio, Bluetooth, VFS, DPMS, closed apps reopened) | **Running** | **Running** | `btop` on `$ws1`, `dashboard --admin` on `$ws2` | `balanced` |
| **`laptop`** | Standard laptop use | **Restored** | **Stopped** | **Stopped** | Closed | `balanced` |

## Repository Layout

| Repo Path | Installed System Path | Role |
| :--- | :--- | :--- |
| `bin/nitro-mode` | `/usr/local/bin/nitro-mode` | Three-state controller managing services, backends, `i3` workspace routing, and state persistence (`/var/lib/nitro-mode/state`) |
| `bin/nitro-mode-listener.py` | `/usr/local/bin/nitro-mode-listener.py` | Root `tracefs` kprobe daemon hooking `acer_wmi:acer_wmi_notify` for `fn=0x7 key=0x5` (1.5s debounce, isolated `nitro_mode` instance, `os.O_WRONLY \| os.O_APPEND` writes to `kprobe_events`) |
| `systemd/nitro-mode-listener.service` | `/etc/systemd/system/nitro-mode-listener.service` | Systemd service unit running the listener at boot |
| `sudoers.d/nitro-mode` | `/etc/sudoers.d/nitro-mode` | Grants passwordless `sudo /usr/local/bin/nitro-mode` to `steppan` |

## CLI Usage

```bash
nitro-mode status      # Print the current mode (laptop | trading | normal)
nitro-mode toggle      # Cycle to the next mode
nitro-mode trading     # Jump directly to trading mode
nitro-mode normal      # Jump directly to normal mode
nitro-mode laptop      # Jump directly to laptop mode
```

## Diagnostics

```bash
sudo systemctl status nitro-mode-listener.service
journalctl -u nitro-mode-listener.service -n 20 -f
journalctl -t nitro-mode -n 10
```