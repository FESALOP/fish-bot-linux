# Fish Bot for Linux (Hyprland and i3)

This Linux/Hyprland companion is based on the user's known-good Windows Fish Bot 1.1 source. It keeps the original Windows project separate and unchanged. It reads the visible game window and sends ordinary keyboard and mouse input; it does not read or modify game files or memory.

Macros may violate Roblox or game rules and can put your account at risk. Use it only if you accept that risk.

## Requirements

- Hyprland, or i3/X11
- On Hyprland: `hyprctl`, `grim`, `ydotool`, and its daemon (`ydotoold`)
- On i3/X11: `xdotool`
- Python 3.10+, `tkinter`, and the packages in `requirements.txt`

Install the system packages with your distribution's package manager. For example:

```sh
# Arch Linux, Hyprland
sudo pacman -S python python-pip tk grim ydotool

# Debian/Ubuntu, Hyprland
sudo apt install python3 python3-venv python3-tk grim ydotool

# Arch Linux, i3/X11
sudo pacman -S python python-pip tk xdotool

# Debian/Ubuntu, i3/X11
sudo apt install python3 python3-venv python3-tk xdotool
```

On Hyprland, start `ydotoold` using the service or setup provided by your distribution. The `ydotool` command must be able to connect to it; this may require configuring access to `/dev/uinput`. On i3/X11, Fish Bot uses `xdotool` for window focus and input, and captures the visible screen through MSS.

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
- If input does not reach the game on Hyprland, check that `ydotoold` is running and accessible to your user. On i3, make sure `xdotool` is installed.
- If the fishing bar is too small to detect, zoom the camera in manually with the mouse wheel.
- If the UI does not start, install your distribution's Tk package (`tk` or `python3-tk`).

Fish Bot stores settings and screenshots beside the program. Screenshots may contain other players' names; review them before sharing. The program never asks for a Roblox password or sends screenshots anywhere.

## Tests and license

Run the simulated fishing tests with:

```sh
.venv/bin/python test_fish_bot.py
```

The project is available under the MIT License. It is not made by or connected to Roblox or The Strongest Battlegrounds.
