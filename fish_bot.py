"""Auto-fisher for the Roblox lake. This file sees and plays; window.py is the control window."""
import csv
import ctypes
import json
import locale
import math
import os
import sys
import threading
import time
import traceback
from collections import deque
from contextlib import nullcontext
from pathlib import Path

HERE = Path(__file__).parent
VERSION = "1.1"
IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    import winsound
    import win32api
    import win32con
    import win32event
    import win32gui
else:
    from linux_platform import (
        CommandServer,
        DesktopError,
        acquire_single_instance,
        capture_screen,
        check_ydotool,
        find_game,
        focus,
        send_command,
        win32api,
        win32con,
        win32event,
        win32gui,
    )


def crashed(kind, error, trace):
    """There is no console, so tell the user and leave something to send with a bug report."""
    details = "".join(traceback.format_exception(kind, error, trace))
    save_error(details)
    if IS_WINDOWS:
        ctypes.windll.user32.MessageBoxW(None, f"Fish Bot could not start. Details are in error.log.\n\n{error}", "Fish Bot", 0x10)
    else:
        print(f"Fish Bot could not start. Details are in error.log.\n{error}", file=sys.stderr)


def save_error(details):
    try:
        system = sys.getwindowsversion() if IS_WINDOWS else os.uname().sysname
        (HERE / "error.log").write_text(f"Fish Bot {VERSION}, Python {sys.version}, {system}\n{details}", "utf-8")
    except OSError:
        pass   # the window still shows the error


if __name__ == "__main__":
    sys.excepthook = crashed

import cv2
import mss
import numpy as np

from window import KEYS, RANGES, Window

LOOKAHEAD = 0.30      # seconds the bar and fish are projected ahead; raise if the bar overshoots
MIN_SWITCH = 0.025    # shortest press/release, so Roblox does not drop the input
HOLD_E_STEP = 0.5
HOLD_E_MAX = 8.0
STUCK_AFTER = 15.0    # nothing recognised for this long: walk forward if allowed, else ask for help
NO_BITE_AFTER = 90.0  # the same while waiting for a bite

# Every player's '!' and bar look the same, but the camera follows us, so ours keep the same place
# around the middle of the screen. Measured from there to their centre, in units of their own height,
# which stays true at any zoom and window size.
# The second pair is for a camera that shows our character left of the middle.
OWN_PLACES = (((0.0, -0.70), (-0.48, 0.12)), ((-0.75, -0.70), (-0.78, 0.12)))   # ('!', bar)
OTHER_CAMERA_AFTER = 25.0   # no fish for this long (bites come every ~10s): try the other pair
OWN_REACH = 0.3       # how far off that place still counts as ours; a neighbour is about 0.5-1 away
ALERT_HEIGHTS = -1.4, -0.2   # our '!' moves up and down with the camera angle, but not sideways
NEAR_ENOUGH = 0.022   # width of the '!' as a share of the screen height; below this the bar is too small to play
NEAR = 0.026          # zoom in to at least this
ZOOM_STEP = 1.3       # how much closer one notch of the mouse wheel brings the camera
SHORTEST_FISH = 1.0   # seconds; a bar gone sooner was not really played (a whole fish takes about 2.6)
SETTLE = 0.3          # after coming to the front, the game ignores keys for a moment
E_NOTICED = 0.45      # the prompt fades within this time once the game has noticed E
MAX_HOOKS = 5         # clicks on the same '!' without a bar appearing, before ignoring it for a while
MAX_SWITCHES = 8      # times the game may be brought forward without catching anything (a fish needs 2 or 3)

DEFAULTS = {
    "language": (
        "ar" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 1
        else "en"
    ) if IS_WINDOWS else ("ar" if (locale.getlocale()[0] or "").startswith("ar") else "en"),
    "background": IS_WINDOWS,      # Linux/Wayland cannot capture a covered game window
    "return_window": IS_WINDOWS,   # Linux leaves the game in front while fishing
    "walk": False,           # undo the slow drift backwards
    "walk_every": 5,         # casts between steps
    "walk_ms": 150,          # length of a step
    "open_presents": True,
    "save_presents": True,   # picture of what was inside
    "sound": True,
    "stop_rounds": 0,        # 0 = never
    "stop_minutes": 0,
    "on_top": IS_WINDOWS,
    "invert": False,         # True when holding the mouse makes the bar sink
    "hold_e": 1.0,           # grows by HOLD_E_STEP each time the rod is not thrown
    "key_toggle": "F6",
    "key_quit": "F7",
}


def load_settings():
    settings = dict(DEFAULTS)
    try:
        saved = json.loads((HERE / "settings.json").read_text("utf-8"))
        settings.update({k: v for k, v in saved.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
    except (OSError, ValueError, AttributeError):
        pass   # first start, or a damaged file: use the defaults
    if not IS_WINDOWS:
        settings.update(background=False, return_window=False, on_top=False)
    for name, (low, high, _) in RANGES.items():
        if not low <= settings[name] <= high:
            settings[name] = DEFAULTS[name]
    hotkeys = settings["key_toggle"], settings["key_quit"]
    if hotkeys[0] == hotkeys[1] or not set(hotkeys) <= set(KEYS):
        settings.update(key_toggle=DEFAULTS["key_toggle"], key_quit=DEFAULTS["key_quit"])
    return settings


def save_settings(settings):
    try:
        (HERE / "settings.json").write_text(json.dumps(settings, indent=2), "utf-8")
    except OSError as e:
        print("Settings not saved:", e, flush=True)


def load_gray(name):
    """cv2.imread cannot open paths with Arabic or other non-English letters."""
    return cv2.imdecode(np.fromfile(HERE / name, np.uint8), cv2.IMREAD_GRAYSCALE)


# Captured at 100% UI size; the bot finds the size other PCs use by trying SCALES in turn.
SCALES = tuple(round(scale, 2) for scale in np.arange(0.5, 2.51, 0.1))
LAKE = load_gray("lake.png")     # shared by 'Lake / Fish' and 'Lake / Cast'
OPEN = load_gray("open.png")        # text of the OPEN PRESENT button (never match GIFT: it gives the present away)


# ---------- vision (images are BGR) ----------
def lake_match(img, scale=1):
    """Return the lake template's best score and the scale used for this frame."""
    picture = LAKE if scale == 1 else cv2.resize(LAKE, None, fx=scale, fy=scale)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if picture.shape[0] > gray.shape[0] or picture.shape[1] > gray.shape[1]:
        return 0.0, scale
    return cv2.minMaxLoc(cv2.matchTemplate(gray, picture, cv2.TM_CCOEFF_NORMED))[1], scale


def find_lake(img, scale=1):
    """True when the lake prompt is visible at this UI scale."""
    return lake_match(img, scale)[0] > 0.75


def find_open(img):
    """Centre (x, y) of the OPEN PRESENT button text, or None. Searched at half size for speed."""
    gray = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    best = (0.7, None)
    for scale in np.arange(.7, 1.55, .05):
        text = cv2.resize(OPEN, None, fx=scale / 2, fy=scale / 2, interpolation=cv2.INTER_AREA)
        _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(gray, text, cv2.TM_CCOEFF_NORMED))
        if score > best[0]:
            best = score, (2 * x + text.shape[1], 2 * y + text.shape[0])
    return best[1]


def find_alerts(img, screen_h):
    """(x, y, w, h) of every pure red '!'."""
    mask = cv2.inRange(img, (0, 0, 225), (35, 35, 255))
    smallest = 0.00008 * screen_h ** 2
    if cv2.countNonZero(mask) <= smallest:
        return []
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    return [(int(x), int(y), int(w), int(h)) for x, y, w, h, area in stats[1:] if area > smallest and h > 1.3 * w]


def find_tracks(img, screen_h):
    """(x, y, w, h) of the inside of every minigame bar: navy, tall and thin, with a white frame."""
    dark = cv2.inRange(img, (0, 0, 0), (68, 68, 68))
    navy = dark & cv2.inRange(cv2.subtract(img[..., 0], img[..., 2]), 6, 255)
    _, _, stats, _ = cv2.connectedComponentsWithStats(navy, connectivity=4)
    tracks = []
    for x, y, w, h, _ in stats[1:]:
        if not (0.08 < h / screen_h < 0.9 and 5.5 < h / w < 8.2):
            continue
        rim = max(2, round(w * 0.06)) + 1
        if x < rim or x + w + rim > img.shape[1]:
            continue
        rows = slice(y + h // 10, y + h - h // 10)
        # Brightest pixel of a small band: the frame is only ~2 px wide and may be blurred or tilted.
        if all(np.median(img[rows, a:b].min(axis=2).max(axis=1)) > (170 if w >= 16 else 162)
               for a, b in ((x - rim, x), (x + w, x + w + rim))):
            tracks.append((int(x), int(y), int(w), int(h)))
    return tracks


def nearest(boxes, place, middle):
    """(box, distance) of the box closest to a place such as those in OWN_PLACES, or (None, infinity)."""
    best = None, float("inf")
    for box in boxes:
        across, down = offset(box, middle)
        distance = float(np.hypot(across - place[0], down - place[1]))
        if distance < best[1]:
            best = box, distance
    return best


def blend(old, new):
    """Move a remembered place a little towards what was just seen."""
    return tuple(.7 * a + .3 * b for a, b in zip(old, new))


def offset(box, middle):
    x, y, w, h = box
    return (x + w / 2 - middle[0]) / h, (y + h / 2 - middle[1]) / h


def longest_run(flags):
    """(start, end) of the longest True run, or None."""
    edges = np.flatnonzero(np.diff(np.r_[0, np.asarray(flags, np.int8), 0]))
    if not len(edges):
        return None
    runs = edges.reshape(-1, 2)
    return tuple(map(int, runs[np.argmax(runs[:, 1] - runs[:, 0])]))


def read_track(track):
    """(fish_y, bar_top, bar_bottom), each 0 (top) to 1 (bottom); None for what is not seen."""
    if track.shape[1] < 42:   # small window: enlarge, or the strips below are less than a pixel wide
        track = cv2.resize(track, None, fx=42 / track.shape[1], fy=42 / track.shape[1])
    h, w = track.shape[:2]
    lit = track.max(axis=2) > 80
    # The fish icon never reaches the side strips, so they show the bar alone.
    left = lit[:, round(w * .12):round(w * .18)].mean(axis=1) > .5
    right = lit[:, round(w * .83):round(w * .89)].mean(axis=1) > .5
    bar = longest_run(left & right)
    if bar and bar[1] - bar[0] < h * .04:
        bar = None

    mid = track[:, round(w * .2):round(w * .8)].astype(np.int16)
    backdrop = np.full((h, 1, 3), 35, np.int16)
    if bar:
        backdrop[bar[0]:bar[1]] = np.median(mid[bar[0]:bar[1]].reshape(-1, 3), axis=0)
    # Anything that is neither backdrop nor bar is the fish, whatever its colour.
    mask = (np.abs(mid - backdrop).max(axis=2) > 25).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, _, stats, centers = cv2.connectedComponentsWithStats(mask)
    fish = None
    if count > 1:
        best = 1 + int(np.argmax(stats[1:, 4]))
        if stats[best, 4] > w * w * .02:
            fish = float(centers[best][1]) / h
    return fish, bar and bar[0] / h, bar and bar[1] / h


# ---------- control ----------
def slope(points):
    """Least-squares speed of (time, value) points."""
    if len(points) < 3:
        return 0.0
    t, v = np.array(points).T
    t = t - t.mean()
    return float((t * (v - v.mean())).sum() / max((t * t).sum(), 1e-9))


class Controller:
    """Decides whether the mouse should be held (bar rises) to keep the bar centred on the fish."""

    def __init__(self):
        self.fish, self.bar = deque(maxlen=6), deque(maxlen=6)
        self.size, self.hold, self.switched = 0.3, False, -1.0

    def step(self, now, fish, top, bottom):
        if fish is not None:
            self.fish.append((now, fish))
        if top is not None:
            self.size = bottom - top
            self.bar.append((now, (top + bottom) / 2))
        if not self.fish or not self.bar:
            return self.hold
        half = self.size / 2
        target = self.fish[-1][1] + slope(self.fish) * LOOKAHEAD
        target = min(max(target, half), 1 - half)   # the bar cannot leave the track
        want = self.bar[-1][1] + slope(self.bar) * LOOKAHEAD > target
        if want != self.hold and now - self.switched >= MIN_SWITCH:
            self.hold, self.switched = want, now
        return self.hold


# ---------- platform controls ----------
if IS_WINDOWS:
    KEYEVENTF_SCANCODE = 8

    def mouse(down):
        if win32api.GetSystemMetrics(win32con.SM_SWAPBUTTON):   # Windows swaps buttons for left-handed setups
            event = win32con.MOUSEEVENTF_RIGHTDOWN if down else win32con.MOUSEEVENTF_RIGHTUP
        else:
            event = win32con.MOUSEEVENTF_LEFTDOWN if down else win32con.MOUSEEVENTF_LEFTUP
        win32api.mouse_event(event, 0, 0)

    def key(letter, down):
        """By key position: on a French keyboard W is where Z is printed."""
        scan = {"E": 0x12, "W": 0x11}[letter]
        win32api.keybd_event(0, scan, KEYEVENTF_SCANCODE | (0 if down else win32con.KEYEVENTF_KEYUP), 0)

    def pressed(name):
        """Is F1..F12 held down?"""
        return bool(win32api.GetAsyncKeyState(win32con.VK_F1 + int(name[1:]) - 1) & 0x8000)

    def find_game():
        return win32gui.FindWindow("WINDOWSCLIENT", "Roblox") or win32gui.FindWindow(None, "Roblox")

    def focus(hwnd):
        """Bring a window to the front. True when it worked."""
        for _ in range(3):
            win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, 0, 0)
            try:
                win32gui.SetForegroundWindow(hwnd)
            except win32gui.error:
                pass
            end = time.perf_counter() + 0.2
            while time.perf_counter() < end:
                if win32gui.GetForegroundWindow() == hwnd:
                    return True
                time.sleep(0.005)
        return False

    def capture_hidden(hwnd, w, h):
        """Picture of a window's inside, even when other windows cover it."""
        dc = win32gui.GetDC(hwnd)
        memory = bitmap = None
        try:
            memory = win32gui.CreateCompatibleDC(dc)
            bitmap = win32gui.CreateCompatibleBitmap(dc, w, h)
            old = win32gui.SelectObject(memory, bitmap)
            ctypes.windll.user32.PrintWindow(hwnd, memory, 3)
            win32gui.SelectObject(memory, old)
            picture = np.zeros((h, w, 4), np.uint8)
            ctypes.windll.gdi32.GetBitmapBits(
                ctypes.c_void_p(int(bitmap)), picture.nbytes, ctypes.c_void_p(picture.ctypes.data)
            )
            return picture[..., :3].copy()
        finally:
            if memory:
                win32gui.DeleteDC(memory)
            if bitmap:
                win32gui.DeleteObject(bitmap)
            win32gui.ReleaseDC(hwnd, dc)
else:
    def mouse(down):
        event = win32con.MOUSEEVENTF_LEFTDOWN if down else win32con.MOUSEEVENTF_LEFTUP
        win32api.mouse_event(event, 0, 0)

    def key(letter, down):
        """Use Linux evdev codes through ydotool."""
        scan = {"E": 0x12, "W": 0x11}[letter]
        win32api.keybd_event(0, scan, 0 if down else win32con.KEYEVENTF_KEYUP, 0)

    def pressed(name):
        # Wayland does not allow global key state polling; Hyprland binds use the CLI socket.
        return False


class Bot:
    def __init__(self, settings=None):
        self.settings = settings or load_settings()
        self.screen = None
        self.running = self.quit = False
        self.mouse_down = self.e_down = False
        self.toggle_was_down = False
        self.game = self.rect = None
        self.window = None           # our own control window
        self.previous = None         # (window, cursor) to give back after acting
        self.last_frame, self.changed = None, 0.0   # to notice a background picture that stopped updating
        self.scale, self.scale_known, self.looks = 1, False, 0
        self.cast_ended = -99.0      # when E was last let go without a bite since
        self.next_click = 0.0
        self.next_look = 0.0         # while waiting for a bite, when to look for more than the '!'
        self.progress = 0.0          # when something last went as planned
        self.casts_since_walk = self.recoveries = 0
        self.short_casts = self.pulls = self.present_clicks = 0
        self.hooks = 0               # clicks on '!' since the last bar
        self.switches, self.stay = 0, False   # stay: only fish while the user keeps the game in front
        self.e_noticed = False       # did the prompt react to the last E
        self.camera_since = 0.0      # when our place on the screen was last confirmed or changed
        self.forget_places()
        self.hooked = -99.0          # when we last clicked our own '!'
        self.hooked_offset = None
        self.picture_at = None       # when to photograph an opened present
        # Shown in the window
        self.status = "paused"
        self.error = None
        self.state = None            # (fish, bar_top, bar_bottom) while the minigame runs
        self.lake_scores = []
        self.reset_stats()
        self.run_rounds, self.run_started = 0, 0.0

    # ----- state -----
    def reset_stats(self):
        self.rounds, self.presents, self.scores = 0, 0, []
        self.seconds = -(time.perf_counter() - self.run_started) if self.running else 0.0

    def total_seconds(self):
        return self.seconds + (time.perf_counter() - self.run_started if self.running else 0)

    def say(self, status):
        """Set the status; window.py has the text for each in every language."""
        if status != self.status:
            self.status = status
            print(status, flush=True)

    def beep(self):
        if self.settings["sound"]:
            if IS_WINDOWS:
                try:
                    winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
                except RuntimeError:
                    pass   # no sound device
            else:
                print("\a", end="", flush=True)

    def toggle(self, status="paused"):
        now = time.perf_counter()
        if self.running:
            self.seconds += now - self.run_started
            self.running = False
            self.say(status)
        else:
            if not IS_WINDOWS and not self.check_input():
                return
            self.run_started, self.run_rounds, self.progress, self.recoveries = now, 0, now, 0
            self.cast_ended = -99.0
            self.pulls = self.present_clicks = self.switches = 0
            self.stay, self.camera_since = False, now
            self.hooks, self.previous = 0, None   # the window from before a pause is out of date
            self.running = True
            self.say("looking")

    def check_input(self):
        """Verify that Linux input is available before fishing starts."""
        try:
            check_ydotool()
        except DesktopError:
            self.error = "ydotool"
            return False
        self.error = None
        return True

    def ready(self):
        """Handle hotkeys and find the game. False means: let go of everything."""
        if self.quit or pressed(self.settings["key_quit"]):
            raise KeyboardInterrupt
        down = pressed(self.settings["key_toggle"])
        if down and not self.toggle_was_down:
            self.toggle()
        self.toggle_was_down = down
        minutes = self.settings["stop_minutes"]
        if self.running and minutes and time.perf_counter() - self.run_started > minutes * 60:
            self.toggle("limit")
            self.beep()
        problem = self.locate() if self.running else "paused"
        if problem:
            self.rect = None
            self.release()
            if self.running:
                self.say(problem)
                self.progress = time.perf_counter()
        elif self.status in ("no_game", "click_game", "stay"):
            self.say("looking")
        return not problem

    def locate(self):
        """Update the game's position. Returns what is wrong, or None."""
        if not self.game or not win32gui.IsWindow(self.game):
            self.game = find_game()
            if not self.game:
                return "no_game"
        if self.focused():
            if self.stay:   # the user came back
                self.stay, self.switches = False, 0
        elif not self.settings["background"]:
            return "click_game"
        elif self.stay or self.switches >= MAX_SWITCHES:
            if not self.stay:   # something is wrong here: do not keep taking the user's window away
                self.stay, self.previous = True, None
                self.beep()
            return "stay"
        if win32gui.IsIconic(self.game):
            # A minimised game draws nothing, so open it behind every other window.
            win32gui.ShowWindow(self.game, win32con.SW_SHOWNOACTIVATE)
            win32gui.SetWindowPos(self.game, win32con.HWND_BOTTOM, 0, 0, 0, 0,
                                  win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)
        try:
            _, _, w, h = win32gui.GetClientRect(self.game)
            self.rect = (*win32gui.ClientToScreen(self.game, (0, 0)), w, h)
        except win32gui.error:
            return "no_game"   # closed just now
        return None if w > 200 and h > 200 else "no_game"

    # ----- hands -----
    def set_mouse(self, down):
        if down != self.mouse_down:
            mouse(down)
            self.mouse_down = down

    def set_e(self, down):
        if down != self.e_down:
            key("E", down)
            self.e_down = down

    def release(self):
        self.set_mouse(False)
        self.set_e(False)

    def focused(self):
        return win32gui.GetForegroundWindow() == self.game

    def front(self):
        """Make sure input reaches the game. Nothing may be pressed when this is False."""
        if self.focused():
            return True
        self.release()
        if not self.settings["background"]:
            return False
        self.switches += 1
        self.previous = win32gui.GetForegroundWindow(), win32api.GetCursorPos()
        if not focus(self.game):
            self.previous = None
            time.sleep(1)   # another program insists on being in front: do not fight it
            return False
        time.sleep(0.05)
        return self.focused()

    def give_back(self):
        """Return the user to the window and cursor position they had."""
        if self.previous and self.settings["return_window"] and self.focused():
            window, cursor = self.previous
            if win32gui.IsWindow(window):
                win32api.SetCursorPos(cursor)
                focus(window)
        self.previous = None

    def cursor_on_game(self):
        under = win32gui.WindowFromPoint(win32api.GetCursorPos())
        return win32gui.GetAncestor(under, win32con.GA_ROOT) == self.game

    def aim(self):
        """Make sure clicks land inside the game. False when other windows cover every spot tried."""
        x, y, w, h = self.rect
        for across, down in ((None, None), (.5, .5), (.35, .5), (.65, .5), (.5, .3), (.35, .3), (.65, .3)):
            if across:
                win32api.SetCursorPos((int(x + w * across), int(y + h * down)))
                time.sleep(0.03)   # a click sent at once can still land at the old position
            if self.cursor_on_game():
                return True
        return False

    # ----- eyes -----
    def grab(self, x, y, w, h):
        """Capture an area given in window pixels."""
        if not IS_WINDOWS:
            return capture_screen(self.rect[0] + x, self.rect[1] + y, w, h)
        focused = self.focused()
        if focused:
            self.last_frame = None
        if focused and not self.covered(x, y, w, h):
            shot = self.screen.grab({"left": self.rect[0] + x, "top": self.rect[1] + y, "width": w, "height": h})
            return np.asarray(shot)[..., :3].copy()
        frame = capture_hidden(self.game, *self.rect[2:])
        sample = frame[::16, ::16]
        if focused:
            pass   # only our window is in the way, the game itself is running
        elif self.last_frame is None or not np.array_equal(sample, self.last_frame):
            self.last_frame, self.changed = sample.copy(), time.perf_counter()
        return frame[y:y + h, x:x + w].copy()

    def covered(self, x, y, w, h):
        """Is our own window over this part of the game?"""
        if not self.window:
            return False
        left, top, right, bottom = win32gui.GetWindowRect(self.window)
        x, y = x + self.rect[0], y + self.rect[1]
        return left < x + w and right > x and top < y + h and bottom > y

    def frozen(self):
        """True when Windows stopped updating the hidden game, as it may on another virtual desktop."""
        return self.last_frame is not None and time.perf_counter() - self.changed > 3

    def small(self):
        return self.rect[2] < 1400 or self.rect[3] < 900

    def view(self):
        """The part of the game where fishing UI appears, and its offset."""
        _, _, w, h = self.rect
        if self.small():   # UI keeps its size in a small window, so it can be anywhere
            return self.grab(0, 0, w, h), 0, 0
        x, y = int(w * .25), int(h * .15)
        return self.grab(x, y, int(w * .5), int(h * .65)), x, y

    def find_button(self):
        """The OPEN PRESENT button in window pixels, or None. It sits above the energy bar."""
        _, _, w, h = self.rect
        x, y = (0, int(h * .4)) if self.small() else (int(w * .3), int(h * .7))
        found = find_open(self.grab(x, y, w - 2 * x, int(h * .97) - y))
        return found and (found[0] + x, found[1] + y)

    def save_picture(self, path):
        try:
            path.parent.mkdir(exist_ok=True)
            cv2.imencode(".png", self.grab(0, 0, *self.rect[2:]))[1].tofile(path)
        except OSError as e:
            print("Picture not saved:", e, flush=True)

    def forget_places(self):
        """Go back to the measured places, for example after the camera was turned."""
        self.camera = self.good_camera = 0   # index in OWN_PLACES: in use, and last that worked
        self.alert_place, self.track_place = OWN_PLACES[0]

    def own(self, boxes, place, corner):
        """Our box among those of all players, and its distance from the expected place."""
        middle = self.rect[2] / 2 - corner[0], self.rect[3] / 2 - corner[1]
        box, distance = nearest(boxes, place, middle)
        if distance > OWN_REACH:
            return None, None, distance
        return box, offset(box, middle), distance

    def own_alert(self, img, corner):
        middle = self.rect[2] / 2 - corner[0], self.rect[3] / 2 - corner[1]
        places = [(box, offset(box, middle)) for box in find_alerts(img, self.rect[3])]
        ours = [(box, place) for box, place in places if abs(place[0] - self.alert_place[0]) < OWN_REACH
                and ALERT_HEIGHTS[0] < place[1] < ALERT_HEIGHTS[1]]
        return min(ours, default=(None, None), key=lambda one: math.dist(one[1], self.alert_place))

    def own_track(self, img, corner):
        """Our bar. Without a click on our '!' just before, it must be exactly in place."""
        box, place, distance = self.own(find_tracks(img, self.rect[3]), self.track_place, corner)
        if box and time.perf_counter() - self.hooked > 4 and distance > 0.25:
            return None, None
        return box, place

    # ----- actions -----
    def front_for_keys(self):
        """front(), then wait until the game listens to the keyboard."""
        switching = not self.focused()
        if not self.front():
            return False
        if switching:
            time.sleep(SETTLE)
        return True

    def press_e(self):
        """Hold E for the learned time. False if interrupted."""
        if not self.front_for_keys():
            return False
        start, tries = time.perf_counter(), 1
        self.e_noticed = False
        while time.perf_counter() - start < self.settings["hold_e"]:
            if not self.ready() or not self.front():
                return False
            self.set_e(True)
            img, *corner = self.view()
            if self.own_alert(img, corner)[0]:
                break
            if not self.e_noticed and time.perf_counter() - start > 0.1:
                self.e_noticed = not find_lake(img, self.scale)
                if not self.e_noticed and time.perf_counter() - start > E_NOTICED and tries < 5:
                    self.set_e(False)   # the game missed the key, as it may just after coming to the front
                    time.sleep(0.1)
                    start, tries = time.perf_counter(), tries + 1
        self.set_e(False)
        return True

    def open_present(self, button):
        """Click the button, then put the cursor back so later clicks cannot hit it or GIFT."""
        if not self.front():
            return
        self.present_clicks += 1
        if self.present_clicks == 1:
            self.presents += 1
            self.beep()
        self.say("present")
        before = win32api.GetCursorPos()
        x, y = self.rect[0] + button[0], self.rect[1] + button[1]
        for step in (12, 6, 0):   # Roblox notices a button only when the mouse moves onto it
            win32api.SetCursorPos((x, y - step))
            win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, 0, 1)
            time.sleep(0.03)
        time.sleep(0.05 * self.present_clicks)   # slower each time it did not work
        if self.focused() and self.cursor_on_game():
            self.set_mouse(True)
            time.sleep(0.08)
            self.set_mouse(False)
            time.sleep(0.05)
        win32api.SetCursorPos(before)
        self.give_back()

    def walk(self):
        """One small step forward, against the slow drift backwards from casting."""
        if not self.front_for_keys():
            return
        self.say("walking")
        self.casts_since_walk = 0
        key("W", True)
        try:
            time.sleep(self.settings["walk_ms"] / 1000)
        finally:
            key("W", False)
        time.sleep(0.2)

    def cast(self):
        """Hold E long enough to throw the rod.

        Roblox fades the prompt text while E is held, so it cannot tell us when to let go.
        A prompt that comes back right after letting go means the hold was too short, except the
        first time: 'Fish' only takes the rod out and 'Cast' follows at once.
        """
        self.short_casts = self.short_casts + 1 if time.perf_counter() - self.cast_ended < 1.5 else 0
        if self.short_casts >= 2 and self.e_noticed:
            self.settings["hold_e"] = min(self.settings["hold_e"] + HOLD_E_STEP, HOLD_E_MAX)   # saved once it catches
        self.say("casting")
        if not self.press_e():
            return
        self.cast_ended = self.progress = time.perf_counter()
        self.say("waiting")
        self.next_look = self.cast_ended + 0.5   # let a faded prompt come back before looking again
        # tick gives the window back once the prompt stays away; until then another try needs no switching

    def click(self):
        """True when the game was clicked."""
        if not self.front() or not self.aim():
            return False
        self.set_mouse(True)
        time.sleep(0.08)   # longer than a frame, even on a slow PC
        self.set_mouse(False)
        return True

    def zoom_in(self, alert_width):
        """Bring a far camera closer: the bar is too small to play from there."""
        share = alert_width / self.rect[3]
        if share < NEAR_ENOUGH and self.focused() and self.cursor_on_game():
            for _ in range(min(math.ceil(math.log(NEAR / share, ZOOM_STEP)), 7)):
                win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, win32con.WHEEL_DELTA)
                time.sleep(0.03)

    def play(self, box):
        """Run the minigame until its bar disappears."""
        if not self.front():
            return
        if not self.aim():
            return
        self.say("playing")
        control, log = Controller(), []
        start = seen = time.perf_counter()
        size = self.rect[2:]
        while self.ready() and self.rect[2:] == size and self.front():
            x, y, w, h = box
            pad = w
            ox, oy = max(0, x - pad), max(0, y - pad)
            img = self.grab(ox, oy, min(w + 2 * pad, self.rect[2] - ox), min(h + 2 * pad, self.rect[3] - oy))
            now = time.perf_counter()
            # Follow the same bar; one that is a bar's width away belongs to somebody else.
            found = min(find_tracks(img, self.rect[3]), default=None,
                        key=lambda b: abs(b[0] + ox - x) + abs(b[1] + oy - y))
            if found and abs(found[0] + ox - x) < w and abs(found[1] + oy - y) < w:
                seen = now
                fx, fy, w, h = found
                box = fx + ox, fy + oy, w, h
                self.state = read_track(img[fy:fy + h, fx:fx + w])
                press = control.step(now, *self.state) != self.settings["invert"]
                if press and not self.mouse_down and not self.cursor_on_game() and not self.aim():
                    break   # the user moved the mouse away and nothing of the game is reachable
                self.set_mouse(press)
                log.append((round(now - start, 4), *self.state, int(self.mouse_down)))
            elif now - seen > 0.3:
                break
            elif now - seen > 0.15:
                self.set_mouse(False)
        self.set_mouse(False)
        self.state = None
        self.progress, self.recoveries = time.perf_counter(), 0
        try:
            with open(HERE / "last_fish.csv", "w", newline="") as f:
                csv.writer(f).writerows([("time", "fish", "bar_top", "bar_bottom", "hold"), *log])
        except OSError as e:
            print("Log not saved:", e, flush=True)
        covered = [t <= f <= b for _, f, t, b, _ in log if None not in (f, t, b)]
        if covered and seen - start > SHORTEST_FISH:
            self.switches = 0
            self.rounds += 1
            self.run_rounds += 1
            self.scores.append(float(np.mean(covered)))
            print(f"Round {self.rounds}: {seen - start:.1f}s, bar on fish {self.scores[-1]:.0%}, "
                  f"{len(log) / max(seen - start, .01):.0f} fps", flush=True)
        if self.running:
            self.say("looking")
            if seen - start > SHORTEST_FISH:   # else it may only be readable from here: tick returns the user later
                self.give_back()
            if self.settings["stop_rounds"] and self.run_rounds >= self.settings["stop_rounds"]:
                self.toggle("limit")
                self.beep()

    def tick(self):
        """Look once and do whatever the screen calls for."""
        if not self.scale_known:
            self.scale = SCALES[self.looks % len(SCALES)]
            self.looks += 1
        img, ox, oy = self.view()
        now = time.perf_counter()
        waiting = self.cast_ended > 0
        full_look = not waiting or now >= self.next_look   # otherwise only the '!', to react faster

        if self.frozen():
            if self.pulls < 1:
                self.pulls += 1
                self.front()
                self.previous = None   # stay in the game: it cannot be watched from elsewhere
            else:
                self.switches = MAX_SWITCHES   # the user left again, or the game hangs: leave them alone
            return
        if waiting:
            camera = (self.good_camera + int((now - self.camera_since) / OTHER_CAMERA_AFTER)) % 2
            if camera != self.camera:
                self.camera = camera
                self.alert_place, self.track_place = OWN_PLACES[camera]
        box, place = self.own_track(img, (ox, oy)) if full_look else (None, None)
        if box:
            self.cast_ended = -99.0
            self.casts_since_walk += 1   # here, so that throws that failed do not walk us into the lake
            self.good_camera, self.camera_since, self.hooks = self.camera, now, 0
            self.track_place = blend(self.track_place, place)
            if self.settings["hold_e"] > DEFAULTS["hold_e"]:   # one laggy throw must not slow down all later ones
                self.settings["hold_e"] = max(self.settings["hold_e"] - 1, DEFAULTS["hold_e"])
                save_settings(self.settings)
            if self.hooked_offset:   # that click was right, so remember where our '!' was
                self.alert_place = blend(self.alert_place, self.hooked_offset)
                self.hooked_offset = None
            self.play((box[0] + ox, box[1] + oy, box[2], box[3]))
            return
        box, place = self.own_alert(img, (ox, oy))
        if box:
            self.cast_ended = -99.0
            if now >= self.next_click:
                self.say("hooking")
                if self.click():
                    self.zoom_in(box[2])
                    self.hooked, self.hooked_offset = time.perf_counter(), place
                self.next_click = time.perf_counter() + 0.5
                self.hooks += 1
                if self.hooks >= MAX_HOOKS:   # not a bite, or the clicks do not arrive
                    self.hooks = 0
                    self.next_click += 10
                    self.give_back()
            return
        if not full_look or now < self.next_click:
            return
        self.next_look = now + 0.2
        if self.picture_at and now > self.picture_at:
            self.picture_at = None
            self.save_picture(HERE / "presents" / time.strftime("%Y-%m-%d %H-%M-%S.png"))

        lake_score, lake_scale = lake_match(img, self.scale)
        lake = lake_score > 0.75
        if not lake and not self.scale_known:
            self.lake_scores.append((lake_score, lake_scale))
            if len(self.lake_scores) == len(SCALES):
                best_score, best_scale = max(self.lake_scores)
                print(
                    f"Lake prompt not detected: best match {best_score:.3f} at scale {best_scale:.2f} "
                    "(threshold 0.75). If the prompt looks different, replace lake.png with a grayscale "
                    "crop of the visible lake prompt.",
                    flush=True,
                )
                self.lake_scores.clear()
        if self.previous and not lake and (waiting or now > self.next_click + 2.5):
            self.give_back()   # the rod is out, or no minigame came after hooking
        # Also while waiting: the prompt can return, and be used, before the present is in our hands.
        button = self.find_button() if self.settings["open_presents"] else None
        if button and self.present_clicks >= 8:
            self.give_up()
        elif button:
            self.open_present(button)
            self.cast_ended = -99.0
            self.progress = time.perf_counter()
            self.next_click = self.progress + 0.7
            if self.settings["save_presents"]:
                self.picture_at = self.progress + 2
        elif lake:
            self.scale_known, self.present_clicks = True, 0
            if self.settings["walk"] and self.casts_since_walk >= self.settings["walk_every"]:
                self.walk()
            else:
                self.cast()
        elif now - self.progress > (NO_BITE_AFTER if waiting else STUCK_AFTER):
            self.recover()

    def recover(self):
        """Nothing recognised for a long time: probably drifted away from the lake."""
        self.forget_places()
        if self.settings["walk"] and self.recoveries < 3:
            self.recoveries += 1
            self.walk()
            self.give_back()
            self.progress = time.perf_counter() - STUCK_AFTER + 3   # look for 3 seconds before the next step
            self.cast_ended = -99.0
        else:
            self.give_up()

    def give_up(self):
        """Ask the user for help, once. The bot keeps looking and carries on by itself."""
        if self.status != "stuck":
            self.say("stuck")
            self.beep()
            self.save_picture(HERE / "stuck.png")   # kept so an unknown screen can be added later

    def run(self):
        failures = 0
        try:
            while not self.quit:
                try:
                    with (mss.MSS() if IS_WINDOWS else nullcontext()) as self.screen:
                        while True:
                            if self.ready():
                                self.tick()
                                failures, self.error = 0, None
                            else:
                                time.sleep(0.03)
                except Exception as e:
                    # The lock screen, a UAC question or a changing display fails for a moment: try again.
                    failures += 1
                    self.release()
                    self.state = None
                    print(traceback.format_exc(), flush=True)
                    save_error(traceback.format_exc())
                    if "ydotool" in str(e).casefold():
                        self.error = "ydotool"
                    elif failures >= 20:
                        self.error = f"{type(e).__name__}: {e}"
                    time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            self.release()


if __name__ == "__main__":
    if not IS_WINDOWS:
        if len(sys.argv) > 1 and sys.argv[1] in ("--toggle", "--quit"):
            if not send_command(sys.argv[1][2:]):
                print("Fish Bot is not running.", file=sys.stderr)
                raise SystemExit(1)
            raise SystemExit(0)
        if not acquire_single_instance():
            print("Fish Bot is already open.", file=sys.stderr)
            raise SystemExit(1)
    else:
        only_one = win32event.CreateMutex(None, False, "FishBotRunning")
        if win32api.GetLastError() == 183:   # already open: two bots would fight over the mouse
            ctypes.windll.user32.MessageBoxW(None, "Fish Bot is already open.\nالبوت مفتوح من قبل.", "Fish Bot", 0x40)
            raise SystemExit
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        ctypes.windll.winmm.timeBeginPeriod(1)
    bot = Bot()
    if not IS_WINDOWS:
        bot.check_input()
        commands = CommandServer(bot)
    window = Window(bot, save_settings, VERSION)
    worker = threading.Thread(target=bot.run)
    worker.start()
    try:
        window.loop(worker)
        window.root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        bot.quit = True
        worker.join()
