"""Plays simulated fish with the real vision + control code, drawn from a real screenshot crop."""
import random
import tempfile
import time
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

import fish_bot as fb

SHOT = cv2.imread(str(fb.HERE / "track.png"))
X, Y, W, H = fb.find_tracks(SHOT, 1440)[0]
FISH, TOP, BOTTOM = fb.read_track(SHOT[Y:Y + H, X:X + W])
BAR_PX = SHOT[Y + round(TOP * H):Y + round(BOTTOM * H), X + 3:X + W - 3].copy()
FISH_PX = SHOT[Y + round(FISH * H) - 8:Y + round(FISH * H) + 8, X + 8:X + 35].copy()


def draw(fish, bar, size, tint):
    img = SHOT.copy()
    img[Y + 2:Y + H - 2, X + 2:X + W - 2] = (45, 34, 25)
    patch = cv2.resize(BAR_PX, (BAR_PX.shape[1], round(size * H)))
    top = min(max(round((bar - size / 2) * H), 3), H - 3 - len(patch))
    img[Y + top:Y + top + len(patch), X + 3:X + W - 3] = patch
    y = Y + min(max(round(fish * H) - 8, 3), H - 19)
    area = img[y:y + 16, X + 8:X + 35]
    icon = FISH_PX.max(axis=2) > 110
    area[icon] = np.clip(FISH_PX[icon] * np.array(tint), 0, 255)
    return img


def simulate(speed, accel, size, latency, tint, seed):
    """Share of time the bar covers the fish. Units: track heights and seconds."""
    rng, dt = random.Random(seed), 1 / 60
    fish, goal, bar, vel, control = .5, .5, 1 - size / 2, 0., fb.Controller()
    inputs, on = deque([False] * round(latency / dt)), []
    for i in range(60 * 20):
        if rng.random() < dt * 1.2:
            goal = rng.uniform(.06, .94)
        fish += max(-speed * dt, min(speed * dt, goal - fish))
        img = draw(fish, bar, size, tint)
        boxes = fb.find_tracks(img, 1440)
        assert len(boxes) == 1, "track lost"
        x, y, w, h = boxes[0]
        state = fb.read_track(img[y:y + h, x:x + w])
        assert None not in state, state
        assert abs(state[0] - fish) < .06, (state, fish, bar)
        inputs.append(control.step(i * dt, *state))
        vel += (-accel if inputs.popleft() else accel) * dt
        bar += vel * dt
        if not size / 2 < bar < 1 - size / 2:
            bar, vel = min(max(bar, size / 2), 1 - size / 2), 0.
        if i > 90:
            on.append(abs(bar - fish) <= size / 2)
    return sum(on) / len(on)


class FakeLake(fb.Bot):
    """A prompt whose text fades while E is held, as Roblox does, and a rod that needs a 0.7s hold."""
    size = 2560, 1440
    deaf = 0   # how many presses of E the game will miss

    def __init__(self, **settings):
        super().__init__({**fb.DEFAULTS, "sound": False, "save_presents": False, **settings})
        self.scale_known = True
        self.events, self.pressed, self.present = [], None, False

    def ready(self):
        self.rect = (0, 0, *self.size)
        return True

    def focused(self):
        return True

    def walk(self):
        self.events.append("walk")
        self.casts_since_walk = 0

    def set_e(self, down):
        now = time.perf_counter()
        if down and self.pressed is None and not self.e_down:
            self.e_down = True
            if self.deaf:
                self.deaf -= 1
            else:
                self.pressed = now
        elif not down:
            self.e_down = False
            if self.pressed is not None and now - self.pressed >= .7:
                self.events.append("cast")
            self.pressed = None

    def grab(self, x, y, w, h):
        img = np.full((self.size[1], self.size[0], 3), 45, np.uint8)
        def put(picture, left, top):
            img[top:top + picture.shape[0], left:left + picture.shape[1]] = picture[..., None]
        if self.present:
            put(fb.OPEN, self.size[0] // 2 - 70, int(self.size[1] * .85))
        elif self.pressed is None and self.events[-1:] != ["cast"]:
            put(fb.LAKE, self.size[0] // 2, self.size[1] // 2)
        return img[y:y + h, x:x + w]

    def open_present(self, button):
        text_h, text_w = fb.OPEN.shape
        want = self.size[0] // 2 - 70 + text_w / 2, int(self.size[1] * .85) + text_h / 2
        assert max(abs(button[0] - want[0]), abs(button[1] - want[1])) < 5, (button, want)
        self.events.append("present")
        self.present = False

    def until(self, count):
        end = time.perf_counter() + 10
        while len(self.events) < count and time.perf_counter() < end:
            self.ready()
            self.tick()
        return self.events


def test_flow():
    fb.HOLD_E_STEP, fb.save_settings = .3, lambda settings: None
    bot = FakeLake(hold_e=.2)
    assert bot.until(1) == ["cast"] and .7 <= bot.settings["hold_e"] < 1.2, bot.settings["hold_e"]
    for size in ((2560, 1440), (800, 600)):   # full screen and a small window
        bot = FakeLake(hold_e=.8)
        bot.size, bot.present = size, True
        assert bot.until(2) == ["present", "cast"], bot.events
    bot = FakeLake(hold_e=.8, walk=True, walk_every=5)
    bot.casts_since_walk = 5
    assert bot.until(2) == ["walk", "cast"], bot.events
    bot = FakeLake(hold_e=.8)   # the game misses the first two presses, as after coming to the front
    bot.deaf = 2
    assert bot.until(1) == ["cast"] and bot.settings["hold_e"] == .8 and not bot.deaf and not bot.short_casts
    print("Casting, presents, small window and walking work")


class Crowd(FakeLake):
    """Several players' '!' and bars; each is (left, top, scale) around the middle of the screen."""
    alerts, bars = (), ()

    def __init__(self):
        super().__init__()
        self.cast_ended = self.progress = self.camera_since = time.perf_counter()   # waiting for a bite

    def grab(self, x, y, w, h):
        img = np.full((1440, 2560, 3), 170, np.uint8)
        for left, top, scale in self.alerts:
            cv2.ellipse(img, (1280 + left, 720 + top), (int(40 * scale), int(89 * scale)), 0, 0, 360, (0, 0, 255), -1)
        for left, top, scale in self.bars:
            bar = cv2.resize(SHOT[Y - 8:Y + H + 8, X - 8:X + W + 8], None, fx=scale, fy=scale)
            y0, x0 = 720 + top - bar.shape[0] // 2, 1280 + left - bar.shape[1] // 2
            img[y0:y0 + bar.shape[0], x0:x0 + bar.shape[1]] = bar
        return img[y:y + h, x:x + w]

    def click(self):
        self.events.append("click")
        return True

    def play(self, box):
        self.events.append(("play", box[0] + box[2] // 2 - 1280, box[1] + box[3] // 2 - 720))

    def look(self, alerts=(), bars=()):
        """What the bot does about one screen."""
        self.alerts, self.bars, self.events, self.next_look, self.next_click = alerts, bars, [], 0, 0
        self.ready()
        self.tick()
        return self.events


def test_other_players():
    mine, my_bar = (0, -124, 1), (-136, 34, 1)   # as measured in the game
    others = (150, -110, 1), (-134, -124, 1), (60, -330, .5)          # beside us, and further away
    other_bars = (60, 40, 1), (-290, 30, .95), (100, -260, .5)
    bot = Crowd()
    assert bot.look(alerts=others) == [], "clicked for somebody else"
    assert bot.look(bars=other_bars) == [] and bot.cast_ended > 0, "played somebody else's bar"
    assert bot.look(alerts=(*others, mine)) == ["click"]
    assert bot.look(bars=other_bars) == [], "played a neighbour's bar before ours appeared"
    (name, left, top), = bot.look(bars=(*other_bars, my_bar))
    assert name == "play" and abs(left + 136) < 4 and abs(top - 34) < 4, (left, top)
    zoomed = Crowd()   # the same scene with the camera closer
    assert zoomed.look(alerts=((0, -161, 1.3), (230, -150, 1.3))) == ["click"]
    (_, left, _), = zoomed.look(bars=((90, 50, 1.3), (-177, 44, 1.3)))
    assert abs(left + 177) < 5, left
    shifted = Crowd()   # camera that shows us left of the middle, as in the first screenshots
    assert shifted.look(alerts=((-134, -124, 1),)) == []
    shifted.camera_since -= 30
    shifted.cast_ended = time.perf_counter()   # throwing again must not put this off
    assert shifted.look(alerts=((-134, -124, 1),)) == ["click"]
    assert shifted.look(bars=((-222, 34, 1),))[0][0] == "play"
    for height in (-98, -135, -230):   # looking from above, from low down, and an odd angle
        assert Crowd().look(alerts=((0, height, 1),)) == ["click"], height
    print("Other players are ignored")


def test_far_camera():
    """Measured in the game: from far away the '!' was 12 to 20 px wide, and the bar too small to play."""
    notches, api = [], fb.win32api
    fb.win32api = SimpleNamespace(mouse_event=lambda *_: notches.append(1))
    try:
        for scale, closer in ((.15, True), (.25, True), (.575, False)):
            notches.clear()
            bot = Crowd()
            bot.cursor_on_game = lambda: True
            assert bot.look(alerts=((0, round(-124 * scale), scale),)) == ["click"], scale
            assert (.46 < scale * fb.ZOOM_STEP ** len(notches) < .9) if closer else not notches, (scale, len(notches))
    finally:
        fb.win32api = api
    print("A far camera is brought closer")


def test_switching():
    """Failing again and again must not keep taking the user's window away."""
    front, taken = [2], []
    saved = fb.win32gui, fb.win32api, fb.focus
    fb.win32gui = SimpleNamespace(error=OSError, GetForegroundWindow=lambda: front[0], IsWindow=lambda _: True,
                                  IsIconic=lambda _: False, GetClientRect=lambda _: (0, 0, 2560, 1440),
                                  ClientToScreen=lambda _, point: point)
    fb.win32api = SimpleNamespace(GetCursorPos=lambda: (0, 0), SetCursorPos=lambda _: None)

    def focus(window):
        front[0] = window
        taken.append(window)
        return True

    fb.focus = focus
    try:
        bot = fb.Bot({**fb.DEFAULTS, "background": True, "return_window": True, "sound": False})
        bot.game = 1
        for _ in range(30):
            if not bot.locate():
                assert bot.front()
                bot.give_back()
        assert taken.count(1) == fb.MAX_SWITCHES and front == [2] and bot.locate() == "stay"
        front[0] = 1   # the user clicks into the game: carry on
        assert bot.locate() is None and not bot.stay and bot.switches == 0
    finally:
        fb.win32gui, fb.win32api, fb.focus = saved
    crowd = Crowd()   # something red that looks like our '!' but never becomes a bar
    crowd.alerts = ((0, -124, 1),)
    for _ in range(20):
        crowd.next_click = min(crowd.next_click, time.perf_counter() + .5) - .5
        crowd.ready()
        crowd.tick()
        if crowd.next_click > time.perf_counter() + 5:
            break
    assert crowd.events == ["click"] * fb.MAX_HOOKS, crowd.events
    blink = FakeLake()   # a bar that is only readable for a moment must not count as a fish
    blink.switches, blink.running = 5, True
    blink.aim = blink.cursor_on_game = lambda: True
    blink.set_mouse = lambda down: None
    shots = iter([SHOT] * 3)
    blink.grab = lambda x, y, w, h: next(shots, np.zeros_like(SHOT))[y:y + h, x:x + w]
    blink.ready()
    blink.play((X, Y, W, H))
    assert blink.switches == 5 and blink.rounds == 0, (blink.switches, blink.rounds)
    print("Windows are not switched forever")


def test_present_while_waiting():
    """The present that was missed in the game: it came after the rod had been thrown again."""
    bot = FakeLake(hold_e=.8)
    bot.present, bot.cast_ended, bot.progress = True, time.perf_counter(), time.perf_counter()
    assert bot.until(1) == ["present"] and bot.cast_ended < 0
    print("A present is opened while waiting for a bite")


def test_errors():
    class Flaky(FakeLake):
        ticks = 0

        def tick(self):
            self.ticks += 1
            if self.ticks == 1:
                raise OSError("screen locked")
            raise KeyboardInterrupt

    with tempfile.TemporaryDirectory() as folder:
        here, fb.HERE = fb.HERE, Path(folder)
        bot = Flaky()
        bot.run()
        assert bot.ticks == 2 and not bot.error and (fb.HERE / "error.log").exists()
        fb.HERE = here
    print("A short failure does not stop the bot")


def test_start_requires_ydotool():
    bot = fb.Bot({**fb.DEFAULTS, "sound": False})
    with patch.object(fb, "check_ydotool", side_effect=fb.DesktopError("socket unavailable")):
        bot.toggle()
    assert not bot.running and bot.error == "ydotool"
    print("Fishing stays stopped until ydotoold is reachable")


def test_ydotool_errors_are_immediate():
    class BrokenInput(FakeLake):
        ticks = 0

        def tick(self):
            self.ticks += 1
            if self.ticks == 1:
                raise fb.DesktopError("ydotool failed: daemon socket unavailable")
            raise KeyboardInterrupt

    with tempfile.TemporaryDirectory() as folder:
        here, fb.HERE = fb.HERE, Path(folder)
        bot = BrokenInput()
        bot.running = True
        bot.run()
        assert bot.ticks == 2 and bot.error == "ydotool"
        fb.HERE = here
    print("A ydotool failure is displayed after one failure")


def test_lake_template_scale_search():
    picture = cv2.resize(fb.LAKE, None, fx=1.1, fy=1.1)
    gray = np.zeros((picture.shape[0] + 30, picture.shape[1] + 30), dtype=np.uint8)
    gray[10:10 + picture.shape[0], 12:12 + picture.shape[1]] = picture
    image = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    score, scale = fb.lake_match(image, 1.1)
    assert score > .99 and scale == 1.1, (score, scale)
    assert fb.find_lake(image, 1.1)
    print("Lake template matching reports its tested scale")


def test_settings():
    with tempfile.TemporaryDirectory(suffix="تجربة") as folder:
        here, fb.HERE = fb.HERE, Path(folder)
        assert fb.load_settings() == fb.DEFAULTS
        (fb.HERE / "settings.json").write_text('{"walk": true, "walk_every": "x", "old": 1}')
        assert fb.load_settings() == {**fb.DEFAULTS, "walk": True}
        (fb.HERE / "settings.json").write_text("[broken")
        assert fb.load_settings() == fb.DEFAULTS
        for bad in ('{"walk_ms": 600000}', '{"hold_e": NaN}', '{"key_quit": "F6"}', '{"key_quit": "abc"}'):
            (fb.HERE / "settings.json").write_text(bad)
            assert fb.load_settings() == fb.DEFAULTS, bad
        fb.HERE = here
    print("Settings survive a damaged file")


def average(case):
    (_, speed, size, tint, _), accel, latency = case
    return np.mean([simulate(speed, accel, size, latency, tint, seed) for seed in range(3)])


if __name__ == "__main__":
    test_settings()
    test_flow()
    test_other_players()
    test_far_camera()
    test_switching()
    test_present_while_waiting()
    test_errors()
    test_start_requires_ydotool()
    test_ydotool_errors_are_immediate()
    test_lake_template_scale_search()
    assert abs(FISH - .62) < .05 and abs(TOP - .67) < .03 and BOTTOM > .95, (FISH, TOP, BOTTOM)
    for zoom in (.7, .5, .4, .32):   # down to an 800x450 window
        small = cv2.resize(SHOT, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_AREA)
        (x, y, w, h), = fb.find_tracks(small, 1440 * zoom)
        assert np.allclose(fb.read_track(small[y:y + h, x:x + w]), (FISH, TOP, BOTTOM), atol=.03), zoom
    assert fb.read_track(np.full((283, 42, 3), 35, np.uint8)) == (None, None, None)
    assert not fb.find_alerts(SHOT, 1440)
    for shift in np.arange(0, 1, .1):   # camera movement puts the bar between pixels
        moved = cv2.warpAffine(SHOT, np.float32([[1, 0, shift], [0, 1, 0]]), SHOT.shape[1::-1])
        assert fb.find_tracks(moved, 1440), shift
    # Speeds and accelerations are guesses at the game's physics; the floors guard against regressions.
    levels = (("easy", .3, .32, (1, 1, 1), .9), ("hard", .7, .25, (.3, .8, 1.9), .7),
              ("very hard", 1.1, .2, (.9, .3, 1.8), .6))
    cases = [(level, accel, latency) for level in levels for accel in (2.5, 5) for latency in (.03, .07)]
    with ProcessPoolExecutor(6) as pool:
        for case, score in zip(cases, pool.map(average, cases)):
            print(f"{case[0][0]:9} accel={case[1]} latency={case[2]} on fish {score:.0%}")
            assert score >= case[0][4], "controller too weak"
    print("OK")
