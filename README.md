# Fish Bot for Linux (Hyprland and i3)

This Linux/Hyprland companion is based on the user's known-good Windows Fish Bot 1.1 source. It keeps the original Windows project separate and unchanged. On i3/X11 it detects Roblox/Sober from the window title or X11 `WM_CLASS`, so a translated/customized title does not prevent detection. It reads the visible game window and sends ordinary keyboard and mouse input; it does not read or modify game files or memory.

Macros may violate Roblox or game rules and can put your account at risk. Use it only if you accept that risk.

## Requirements

- Hyprland, or i3/X11
- On Hyprland: `hyprctl`, `grim`, `ydotool`, and its daemon (`ydotoold`)
- On i3/X11: `xdotool`, `xwininfo`, and `xprop`
- Python 3.10+, `tkinter`, and the packages in `requirements.txt`

Install the system packages with your distribution's package manager. For example:

```sh
# Arch Linux, Hyprland
sudo pacman -S python python-pip tk grim ydotool

# Debian/Ubuntu, Hyprland
sudo apt install python3 python3-venv python3-tk grim ydotool

# Arch Linux, i3/X11
sudo pacman -S python python-pip tk xdotool xorg-xwininfo xorg-xprop

# Debian/Ubuntu, i3/X11
sudo apt install python3 python3-venv python3-tk xdotool x11-utils
```

On Hyprland, the bot checks for a reachable `ydotoold` socket at startup and before fishing. On distributions without a service, start the daemon in a terminal with:

```sh
ydotoold
```

If `ydotoold` cannot open `/dev/uinput`, give your user access to the device. On Arch, one common setup is:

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

Then run `systemctl --user daemon-reload && systemctl --user enable --now ydotoold.service`. Adjust `/usr/bin/ydotoold` if it is installed elsewhere. The socket must be accessible to the same user running Fish Bot; if you set a custom `YDOTOOL_SOCKET`, Fish Bot checks that path too. On i3/X11, Fish Bot uses `xdotool` for window focus and input, and captures the visible screen through MSS.

## Install and run

From the project directory:

```sh
./install.sh
./run.sh
```

Open Roblox before starting the bot. Stand at the lake with the camera behind your character and Shift Lock off. Click **Start** in Fish Bot, then keep the Roblox window visible and focused while it fishes. Click **Pause** to stop. On both Linux desktops, the game must remain visible; background fishing is not available.

The app's Start/Pause button works without global keyboard access. To use F6/F7 shortcuts, add the matching lines for your desktop, replacing `/path/to/fish-bot-linux` with this directory.

For Hyprland, add to `~/.config/hypr/hyprland.conf`:
```ini
bind = , F6, exec, /path/to/fish-bot-linux/run.sh --toggle
bind = , F7, exec, /path/to/fish-bot-linux/run.sh --quit
```

For i3, add to `~/.config/i3/config`:
```i3
bindsym F6 exec --no-startup-id /path/to/fish-bot-linux/run.sh --toggle
bindsym F7 exec --no-startup-id /path/to/fish-bot-linux/run.sh --quit
```

Reload your window manager after editing its config. Fish Bot must already be running for these commands to reach it. If you choose different hotkeys in Settings, update your window-manager bindings to match.

## Troubleshooting

- If the app says it cannot find Roblox, ensure its window title contains `Roblox` or `Sober`.
- On Hyprland, if screenshots fail, check `grim` and that Fish Bot was launched inside the Hyprland session.
- On i3, if screenshots fail, check that `DISPLAY` is set and the X11 session is active.
- If input is unavailable on Hyprland, start `ydotoold` and check that its socket exists under `$XDG_RUNTIME_DIR` (or `/tmp/.ydotool_socket`) and `/dev/uinput` is accessible. On i3/X11, make sure `xdotool`, `xwininfo`, and `xprop` are installed.
- When the lake prompt is not recognized, the console reports the best template score and scale; use `stuck.png` as a reference to crop the visible lake prompt, convert it to grayscale, and replace `lake.png` with that crop.
- If the fishing bar is too small to detect, zoom the camera in manually with the mouse wheel.
- If the UI does not start, install your distribution's Tk package (`tk` or `python3-tk`).

Fish Bot stores settings and screenshots beside the program. Screenshots may contain other players' names; review them before sharing. The program never asks for a Roblox password or sends screenshots anywhere.

## Tests and license

Run the simulated fishing tests with:

```sh
.venv/bin/python test_fish_bot.py
```

The project is available under the MIT License. It is not made by or connected to Roblox or The Strongest Battlegrounds.
