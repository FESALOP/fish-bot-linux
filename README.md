# Fish Bot for Linux and Hyprland

This Linux/Hyprland companion is based on the user's known-good Windows Fish Bot 1.1 source. It keeps the original Windows project separate and unchanged. It reads the visible game window and sends ordinary keyboard and mouse input; it does not read or modify game files or memory.

Macros may violate Roblox or game rules and can put your account at risk. Use it only if you accept that risk.

## Requirements

- Hyprland, with `hyprctl` available on `PATH`
- `grim` for screen capture
- `ydotool` and its daemon (`ydotoold`) for input injection
- Python 3.10+, `tkinter`, and the packages in `requirements.txt`

Install the system packages with your distribution's package manager. For example:

```sh
# Arch Linux
sudo pacman -S python python-pip tk grim ydotool

# Debian/Ubuntu
sudo apt install python3 python3-venv python3-tk grim ydotool
```

The bot checks for a reachable `ydotoold` socket at startup and again before starting fishing. On distributions without a service, start the daemon in a terminal with:

```sh
ydotoold
```

If it cannot open `/dev/uinput`, give your user access to the device. On Arch, one common setup is:

```sh
sudo modprobe uinput
echo 'KERNEL=="uinput", GROUP="input", MODE="0660"' | sudo tee /etc/udev/rules.d/99-uinput.rules
sudo usermod -aG input "$USER"
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=uinput
```

Log out and back in for the new group membership to take effect. Check that `/dev/uinput` exists and is readable and writable by the daemon's user.

To keep `ydotoold` running as a user service, create `~/.config/systemd/user/ydotoold.service`:

```ini
[Unit]
Description=ydotool daemon
After=graphical-session.target

[Service]
ExecStart=/usr/bin/ydotoold --socket-path=%t/.ydotool_socket
Restart=on-failure

[Install]
WantedBy=default.target
```

Then run `systemctl --user daemon-reload && systemctl --user enable --now ydotoold.service`. Adjust `/usr/bin/ydotoold` if it is installed elsewhere. The socket must be accessible to the same user running Fish Bot; if you set a custom `YDOTOOL_SOCKET`, Fish Bot checks that path too.

## Install and run

From the project directory:

```sh
./install.sh
./run.sh
```

Open Roblox before starting the bot. Stand at the lake with the camera behind your character and Shift Lock off. Click **Start** in Fish Bot, then keep the Roblox window visible and focused while it fishes. Click **Pause** to stop. The Linux build cannot capture a game window hidden behind other windows, so the Windows background-fishing setting is not available here.

The app's Start/Pause button works without global keyboard access. For F6/F7 shortcuts, add these lines to `~/.config/hypr/hyprland.conf`, replacing `/path/to/fish-bot-linux` with this directory:

```ini
bind = , F6, exec, /path/to/fish-bot-linux/run.sh --toggle
bind = , F7, exec, /path/to/fish-bot-linux/run.sh --quit
```

Reload Hyprland after editing the config. The app must already be running for these commands to reach it. If you choose different hotkeys in Settings, use those keys in your Hyprland bindings too.

## Troubleshooting

- If the app says it cannot find Roblox, ensure its window title or class contains `Roblox` or `Sober`.
- If screenshots fail, check that `grim` is installed and Hyprland is running.
- If input is unavailable, start `ydotoold` and check that its socket exists under `$XDG_RUNTIME_DIR` and `/dev/uinput` is accessible. When the lake prompt is not recognized, the console reports the best template score and scale; use `stuck.png` as a reference to crop the visible lake prompt, convert it to grayscale, and replace `lake.png` with that crop.
- If the fishing bar is too small to detect, zoom the camera in manually with the mouse wheel.
- If the UI does not start, install your distribution's Tk package (`tk` or `python3-tk`).

Fish Bot stores settings and screenshots beside the program. Screenshots may contain other players' names; review them before sharing. The program never asks for a Roblox password or sends screenshots anywhere.

## Tests and license

Run the simulated fishing tests with:

```sh
.venv/bin/python test_fish_bot.py
```

The project is available under the MIT License. It is not made by or connected to Roblox or The Strongest Battlegrounds.
