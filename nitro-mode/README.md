# Acer Nitro ANV16-42 Mode Button Controller

A hardware-specific mode toggle daemon and state controller built specifically for the **Acer Nitro ANV16-42** (`RX_SKF` motherboard, AMD Ryzen 7 260, BIOS `V1.15`) running Arch Linux with `i3` and the `Licenta` quantitative trading stack.

> **Hardware Specificity Notice:** This setup relies on raw firmware and ACPI/WMI interfaces unique to the **Acer Nitro ANV16-42 (`RX_SKF`)** chassis and will not work out-of-the-box on other laptops without re-mapping the ACPI bus and event codes. Specifically, the dedicated physical **Mode button** (mounted above `F1`–`F2` with the amber LED bar) bypasses the PS/2 (`i8042`) keyboard matrix and `acer_wmi` input keycodes, instead firing an Embedded Controller interrupt (`GPE 0x0A`) that broadcasts `wmi PNP0C14:00 0x000000bc` over the kernel's `acpi_event` Generic Netlink multicast group (`acpi_mc_group`).

---

## Operating Modes

Pressing the physical Mode button cycles sequentially through three states (`laptop` → `trading` → `normal` → `laptop`):

| Mode | Purpose | System & Desktop Overhead | Trading Backends (`postgresql`, `valkey`, `ollama`) | Trading Services (`quant-live`, `quant-jarvis`, timers) | Workspace Layout (`i3`) | Power Profile |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`trading`** | **Server Mode** — minimal OS footprint for live trading | **Stopped** (`brave` and `spotify` closed & saved; `bluetooth`, `avahi`, `usbmuxd`, `udisks2`, `accounts-daemon`, `rtkit`, `pipewire`/`wireplumber`, and `gvfs-*` stopped; DPMS/screen blanking disabled) | **Running** | **Running** | `$ws1`: `kitty` running `btop` (launched 2 s after services start)<br>`$ws2` (`2:2 - `): `kitty` running `python -m dashboard --admin` | `performance` |
| **`normal`** | **Hybrid Desktop Mode** — full workstation with trading active | **Restored** (desktop daemons, audio, Bluetooth, and previously closed `brave`/`spotify` relaunched; DPMS re-enabled) | **Running** | **Running** | `$ws1`: `btop`<br>`$ws2` (`2:2 - `): admin dashboard | `balanced` |
| **`laptop`** | **Pure Laptop Mode** — full desktop with zero trading load | **Active** | **Stopped** (frees ~14 GB RAM + VRAM) | **Stopped** (clean flush before DB shutdown) | Dashboard and `btop` closed | `balanced` |

---

## Installed Files

| File Path | Owner / Mode | Role |
| :--- | :--- | :--- |
| `/usr/local/bin/nitro-mode-listener.py` | `root:root` (`0755`) | Opens a raw `AF_NETLINK` (`NETLINK_GENERIC`) socket subscribed to `acpi_mc_group`, filters for `PNP0C14:00` event `0x000000bc`, applies a 1.5 s debounce window to absorb the 4-packet firmware burst, and calls `/usr/local/bin/nitro-mode toggle`. |
| `/etc/systemd/system/nitro-mode-listener.service` | `root:root` (`0644`) | Systemd unit running `nitro-mode-listener.py` continuously in the background from boot (`multi-user.target`). |
| `/usr/local/bin/nitro-mode` | `root:root` (`0755`) | Main 3-state controller managing system services, `steppan`'s user systemd units, `powerprofilesctl`, `rfkill`, `xset`, app state persistence, and `i3` workspace routing (`$ws1` / `$ws2`). |
| `/etc/sudoers.d/nitro-mode` | `root:root` (`0440`) | Grants `steppan` passwordless execution of `/usr/local/bin/nitro-mode` so CLI calls and `i3` keybindings work without a password prompt. |
| `/var/lib/nitro-mode/state` | `root:root` (`0644`) | Persists the active mode string (`trading`, `normal`, or `laptop`) across invocations and reboots. |
| `/var/lib/nitro-mode/closed-apps` | `root:root` (`0644`) | Temporary record of desktop applications (`brave`, `spotify`) closed when entering `trading` mode so they can be restored upon returning to `normal` or `laptop` mode. |

---

## Usage & Management

### Physical Button
* **Press 1** (from `laptop`): Enters **`trading`** (Server Mode).
* **Press 2** (from `trading`): Enters **`normal`** (Hybrid Mode).
* **Press 3** (from `normal`): Enters **`laptop`** (Pure Laptop Mode).

### CLI Commands
```bash
nitro-mode status    # Print the active mode without acquiring the transition lock
nitro-mode toggle    # Advance to the next mode in the cycle
nitro-mode trading   # Jump directly to Trading (Server) mode
nitro-mode normal    # Jump directly to Normal mode
nitro-mode laptop    # Jump directly to Laptop mode
```

### Logs & Diagnostics
```bash
# Check the Netlink button listener daemon
systemctl status nitro-mode-listener.service

# View mode transition logs
journalctl -t nitro-mode -n 20 --no-pager

# Check live trading runtime status
systemctl --user status quant-live.service quant-jarvis.service
```

---

## Optional `i3` Config Integration

To guarantee `btop` and the admin dashboard spawn directly on their target workspaces before mapping on screen, ensure `~/.config/i3/config` includes:

```text
set $ws1 "1:1 - "
set $ws2 "2:2 - "

assign [title="^LicentaBtop$"] $ws1
assign [title="^LicentaDashboard$"] $ws2
```

*(Note: `/usr/local/bin/nitro-mode` automatically parses `$ws1` and `$ws2` directly from `~/.config/i3/config` at runtime.)*