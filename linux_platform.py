"""Linux desktop helpers for Hyprland/Wayland and i3/X11."""
import fcntl
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import mss
import numpy as np


class DesktopError(RuntimeError):
    pass


def _select_backend():
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        if not shutil.which("hyprctl"):
            raise DesktopError("Hyprland session detected, but hyprctl is missing or not on PATH.")
        return "hyprland"
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        raise DesktopError("Unsupported Wayland session. Fish Bot supports Hyprland or i3/X11.")
    if os.environ.get("DISPLAY"):
        missing = [command for command in ("xdotool", "xwininfo", "xprop") if not shutil.which(command)]
        if missing:
            raise DesktopError(f"X11 session detected, but {', '.join(missing)} is missing or not on PATH.")
        return "x11"
    raise DesktopError("No supported desktop found. Run Fish Bot inside Hyprland or i3/X11.")


BACKEND = _select_backend()
_cache_lock = threading.Lock()
_clients_cache = (0.0, [])
_active_cache = (0.0, None)
_x11_ancestor_cache = {}


def _command(*args, timeout=3):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise DesktopError(f"Could not run {args[0]}: {error}") from error
    if result.returncode:
        message = result.stderr.strip() or result.stdout.strip() or f"exit status {result.returncode}"
        raise DesktopError(f"{args[0]} failed: {message}")
    return result.stdout.strip()


def _clients():
    global _clients_cache
    with _cache_lock:
        now, clients = _clients_cache
        if time.monotonic() - now < 0.08:
            return clients
    if BACKEND == "x11":
        clients = _x11_clients()
        with _cache_lock:
            _clients_cache = (time.monotonic(), clients)
        return clients
    try:
        clients = json.loads(_command("hyprctl", "-j", "clients"))
    except (json.JSONDecodeError, DesktopError) as error:
        raise DesktopError("Could not read Hyprland windows. Is Hyprland running?") from error
    with _cache_lock:
        _clients_cache = (time.monotonic(), clients)
    return clients


def _x11_clients():
    # WM_CLASS is stable when the visible title is customized or localized.
    app_pattern = ".*([Rr][Oo][Bb][Ll][Oo][Xx]|[Ss][Oo][Bb][Ee][Rr]).*"
    window_ids = set()
    for property_name in ("name", "class", "classname"):
        try:
            output = _command(
                "xdotool", "search", "--onlyvisible", f"--{property_name}", app_pattern
            )
        except DesktopError as error:
            if "exit status 1" in str(error):
                continue
            raise
        window_ids.update(output.splitlines())

    clients = []
    for window_id in sorted(window_ids):
        try:
            title = _command("xdotool", "getwindowname", window_id)
            class_hint = _command("xprop", "-id", window_id, "WM_CLASS")
            class_names = re.search(r'=\s*"([^"]*)",\s*"([^"]*)"', class_hint)
            window_class = " ".join(class_names.groups()) if class_names else ""
            geometry = _command("xdotool", "getwindowgeometry", "--shell", window_id)
            values = dict(
                line.split("=", 1) for line in geometry.splitlines() if "=" in line
            )
            x, y = int(values["X"]), int(values["Y"])
            width, height = int(values["WIDTH"]), int(values["HEIGHT"])
        except (DesktopError, KeyError, ValueError):
            continue
        clients.append({
            "address": int(window_id),
            "title": title,
            "class": window_class,
            "app_match": True,
            "at": [x, y],
            "size": [width, height],
        })
    return clients


def _active():
    global _active_cache
    with _cache_lock:
        now, address = _active_cache
        if time.monotonic() - now < 0.04:
            return address
    if BACKEND == "x11":
        try:
            address = int(_command("xdotool", "getwindowfocus"))
        except (DesktopError, ValueError):
            address = None
        with _cache_lock:
            _active_cache = (time.monotonic(), address)
        return address
    try:
        active = json.loads(_command("hyprctl", "-j", "activewindow"))
        address = active.get("address")
    except (json.JSONDecodeError, DesktopError):
        address = None
    with _cache_lock:
        _active_cache = (time.monotonic(), address)
    return address


def _window(address):
    return next((client for client in _clients() if client.get("address") == address), None)


def find_game():
    for client in _clients():
        label = f"{client.get('class', '')} {client.get('title', '')}".casefold()
        if client.get("app_match") or "roblox" in label or "sober" in label:
            return client.get("address")
    return None


def focus(address):
    global _active_cache
    if not address:
        return False
    try:
        if BACKEND == "x11":
            _command("xdotool", "windowactivate", "--sync", str(address))
        else:
            _command("hyprctl", "dispatch", "focuswindow", f"address:{address}")
    except DesktopError:
        return False
    with _cache_lock:
        _active_cache = (0.0, None)
    return _active() == address


def capture_screen(x, y, width, height):
    """Capture a visible screen region."""
    import cv2

    if BACKEND == "x11":
        try:
            with mss.MSS() as screen:
                image = np.asarray(screen.grab({
                    "left": x, "top": y, "width": width, "height": height
                }))
        except Exception as error:
            raise DesktopError(f"X11 screen capture failed: {error}") from error
        return image[..., :3].copy()
    if not shutil.which("grim"):
        raise DesktopError("Hyprland screenshot tool grim is missing; install grim and retry.")
    try:
        result = subprocess.run(
            ["grim", "-t", "ppm", "-g", f"{x},{y} {width}x{height}", "-"],
            capture_output=True,
            timeout=3,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise DesktopError(f"Could not run grim: {error}") from error
    if result.returncode:
        detail = result.stderr.decode(errors="replace").strip()
        raise DesktopError(f"grim could not capture the game window: {detail or result.returncode}")
    image = cv2.imdecode(np.frombuffer(result.stdout, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise DesktopError("grim returned an unreadable screenshot.")
    if image.shape[:2] != (height, width):
        image = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
    return image


def check_ydotool():
    """Raise when ydotool cannot connect to its daemon socket."""
    if BACKEND == "x11":
        return
    path = os.environ.get("YDOTOOL_SOCKET")
    if not path:
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        path = str(Path(runtime) / ".ydotool_socket") if runtime else "/tmp/.ydotool_socket"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
            client.settimeout(1)
            client.connect(path)
    except OSError as error:
        raise DesktopError(
            f"ydotoold is unavailable at {path}: {error}. Start ydotoold and check /dev/uinput permissions."
        ) from error


_lock_file = None


def acquire_single_instance():
    global _lock_file
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/fish-bot-{os.getuid()}"))
    runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
    _lock_file = open(runtime / "fish-bot-linux.lock", "w")
    try:
        fcntl.flock(_lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        _lock_file.close()
        _lock_file = None
        return False
    return True


def _socket_path():
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/fish-bot-{os.getuid()}"))
    runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
    return runtime / "fish-bot-linux.sock"


class CommandServer:
    """Receive Hyprland keybind commands from a separate process."""

    def __init__(self, bot):
        self.bot = bot
        self.path = _socket_path()
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(str(self.path))
        self.path.chmod(0o600)
        self.server.listen(4)
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            connection, _ = self.server.accept()
            with connection:
                command = connection.recv(32).decode("ascii", errors="ignore").strip()
                if command == "toggle":
                    self.bot.toggle()
                elif command == "quit":
                    self.bot.quit = True
                connection.sendall(b"ok")


def send_command(command):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(1)
            client.connect(str(_socket_path()))
            client.sendall(command.encode("ascii"))
            return client.recv(32) == b"ok"
    except OSError:
        return False


def mouse_event(event, x=0, y=0, data=0):
    if BACKEND == "x11":
        if event == win32con.MOUSEEVENTF_LEFTDOWN:
            _command("xdotool", "mousedown", "1")
        elif event == win32con.MOUSEEVENTF_LEFTUP:
            _command("xdotool", "mouseup", "1")
        elif event == win32con.MOUSEEVENTF_RIGHTDOWN:
            _command("xdotool", "mousedown", "3")
        elif event == win32con.MOUSEEVENTF_RIGHTUP:
            _command("xdotool", "mouseup", "3")
        elif event == win32con.MOUSEEVENTF_WHEEL:
            _command("xdotool", "click", "4" if data > 0 else "5")
        elif event == win32con.MOUSEEVENTF_MOVE and (x or y):
            _command("xdotool", "mousemove_relative", "--", str(x), str(y))
        return
    if event == win32con.MOUSEEVENTF_LEFTDOWN:
        _command("ydotool", "click", "0x40")
    elif event == win32con.MOUSEEVENTF_LEFTUP:
        _command("ydotool", "click", "0x80")
    elif event == win32con.MOUSEEVENTF_RIGHTDOWN:
        _command("ydotool", "click", "0x41")
    elif event == win32con.MOUSEEVENTF_RIGHTUP:
        _command("ydotool", "click", "0x81")
    elif event == win32con.MOUSEEVENTF_WHEEL:
        steps = int(data / win32con.WHEEL_DELTA)
        if steps:
            _command("ydotool", "mousemove", "--wheel", "0", str(steps))
    elif event == win32con.MOUSEEVENTF_MOVE and (x or y):
        _command("ydotool", "mousemove", "-x", str(x), "-y", str(y))


def keybd_event(vk, scan, flags, extra):
    if BACKEND == "x11":
        key = {0x12: "e", 0x11: "w"}.get(scan)
        if key is None:
            raise DesktopError(f"Unsupported key scan code: {scan}")
        _command("xdotool", "keydown" if not flags & win32con.KEYEVENTF_KEYUP else "keyup", key)
        return
    code = {0x12: 18, 0x11: 17}.get(scan)
    if code is None:
        raise DesktopError(f"Unsupported key scan code: {scan}")
    pressed = not flags & win32con.KEYEVENTF_KEYUP
    _command("ydotool", "key", f"{code}:{1 if pressed else 0}")


def _cursor():
    if BACKEND == "x11":
        output = _command("xdotool", "getmouselocation", "--shell")
        values = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
        return int(values["X"]), int(values["Y"])
    output = _command("hyprctl", "cursorpos")
    try:
        point = json.loads(output)
        return int(point["x"]), int(point["y"])
    except (json.JSONDecodeError, TypeError, KeyError):
        x, y = output.split(",", 1)
        return int(x.strip()), int(y.strip())


def set_cursor(position):
    x, y = position
    if BACKEND == "x11":
        _command("xdotool", "mousemove", "--sync", str(x), str(y))
    else:
        _command("hyprctl", "dispatch", "movecursor", str(x), str(y))


def _get_window_rect(address):
    client = _window(address)
    if not client:
        raise DesktopError("The game window is no longer available.")
    x, y = client["at"]
    width, height = client["size"]
    return int(x), int(y), int(x + width), int(y + height)


class _Gui:
    error = DesktopError

    @staticmethod
    def FindWindow(class_name, title=None):
        return find_game() if title in (None, "Roblox") else None

    @staticmethod
    def IsWindow(address):
        return bool(address and _window(address))

    @staticmethod
    def IsIconic(address):
        return False

    @staticmethod
    def ShowWindow(address, command):
        return None

    @staticmethod
    def SetWindowPos(address, *args):
        return None

    @staticmethod
    def GetClientRect(address):
        left, top, right, bottom = _get_window_rect(address)
        return 0, 0, right - left, bottom - top

    @staticmethod
    def ClientToScreen(address, point):
        left, top, _, _ = _get_window_rect(address)
        return left + point[0], top + point[1]

    @staticmethod
    def GetWindowRect(address):
        return _get_window_rect(address)

    @staticmethod
    def GetForegroundWindow():
        return _active()

    @staticmethod
    def SetForegroundWindow(address):
        return focus(address)

    @staticmethod
    def WindowFromPoint(point):
        if BACKEND == "x11":
            output = _command("xdotool", "getmouselocation", "--shell")
            values = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
            window = int(values["WINDOW"])
            game_windows = {client["address"] for client in _clients()}
            cached = _x11_ancestor_cache.get(window)
            if cached and time.monotonic() - cached[0] < 1:
                resolved = cached[1]
                return resolved if resolved in game_windows else window
            current = window
            for _ in range(32):
                if current in game_windows:
                    _x11_ancestor_cache[window] = (time.monotonic(), current)
                    return current
                try:
                    parent_info = _command("xwininfo", "-id", str(current))
                except DesktopError:
                    break
                match = re.search(r"Parent window id:\s+(0x[0-9a-fA-F]+|\d+)", parent_info)
                root_match = re.search(r"Root window id:\s+(0x[0-9a-fA-F]+|\d+)", parent_info)
                if not match or not root_match:
                    break
                parent = int(match.group(1), 0)
                root = int(root_match.group(1), 0)
                if parent == current or parent == root:
                    break
                current = parent
            _x11_ancestor_cache[window] = (time.monotonic(), window)
            return window
        active = _active()
        if not active:
            return None
        left, top, right, bottom = _get_window_rect(active)
        return active if left <= point[0] < right and top <= point[1] < bottom else None

    @staticmethod
    def GetAncestor(address, relation):
        return address


class _Api:
    @staticmethod
    def GetSystemMetrics(metric):
        return 0

    @staticmethod
    def mouse_event(event, x=0, y=0, data=0):
        mouse_event(event, x, y, data)

    @staticmethod
    def keybd_event(vk, scan, flags, extra):
        keybd_event(vk, scan, flags, extra)

    @staticmethod
    def GetAsyncKeyState(key):
        return 0

    @staticmethod
    def GetLastError():
        return 0

    @staticmethod
    def GetCursorPos():
        return _cursor()

    @staticmethod
    def SetCursorPos(position):
        set_cursor(position)


win32con = SimpleNamespace(
    SM_SWAPBUTTON=0,
    MOUSEEVENTF_MOVE=0x0001,
    MOUSEEVENTF_LEFTDOWN=0x0002,
    MOUSEEVENTF_LEFTUP=0x0004,
    MOUSEEVENTF_RIGHTDOWN=0x0008,
    MOUSEEVENTF_RIGHTUP=0x0010,
    MOUSEEVENTF_WHEEL=0x0800,
    KEYEVENTF_KEYUP=0x0002,
    VK_F1=0x0070,
    GA_ROOT=2,
    SW_SHOWNOACTIVATE=4,
    HWND_BOTTOM=1,
    SWP_NOMOVE=2,
    SWP_NOSIZE=1,
    SWP_NOACTIVATE=16,
    WHEEL_DELTA=120,
)
win32gui = _Gui()
win32api = _Api()
win32event = None
