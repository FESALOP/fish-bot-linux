"""The control window: live view, statistics and settings, in English and Arabic."""
import tkinter as tk
import sys

if sys.platform == "win32":
    import win32con
    import win32gui
    FONT = "Segoe UI"
    FONT_BOLD = "Segoe UI Semibold"
else:
    from linux_platform import win32con, win32gui
    FONT = "DejaVu Sans"
    FONT_BOLD = "DejaVu Sans"

BG, PANEL, FIELD, TEXT, MUTED = "#14202b", "#1e2f3d", "#2a4052", "#f2f6f8", "#a9bcc8"
GREEN, RED, CYAN = "#2f8f63", "#c53d3d", "#7eeaf3"
TRACK_W, TRACK_H = 54, 250
KEYS = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F10")   # Roblox uses F9, F11 and F12

# Each entry: (English, Arabic)
TEXTS = {
    # status
    "paused": ("Paused", "متوقف"),
    "looking": ("Looking for the lake", "يدوّر البحيرة"),
    "no_game": ("Open Roblox first", "افتح روبلوكس أول"),
    "click_game": ("Click into Roblox", "اضغط على نافذة روبلوكس"),
    "stay": ("Click into Roblox and stay there", "ادخل روبلوكس وخلك فيه"),
    "input_error": (
        "Input unavailable. Run `ydotoold`; see README for /dev/uinput permissions and a systemd service.",
        "الإدخال غير متاح. شغّل `ydotoold`؛ راجع README لصلاحيات /dev/uinput وخدمة systemd.",
    ),
    "casting": ("Throwing the rod", "يرمي الصنارة"),
    "waiting": ("Waiting for a bite", "ينتظر السمكة"),
    "hooking": ("Bite! Clicking", "عضّت! يضغط"),
    "playing": ("Catching the fish", "يصيد السمكة"),
    "present": ("Opening a present", "يفتح الهدية"),
    "walking": ("Stepping forward", "يمشي خطوة قدام"),
    "limit": ("Stopped: limit reached", "توقف: وصل الحد"),
    "stuck": ("I need help. Go to the lake and fish once", "أحتاج مساعدة. روح للبحيرة وصيد مرة"),
    # main page
    "start": ("Start", "ابدأ"),
    "pause": ("Pause", "إيقاف مؤقت"),
    "settings": ("Settings", "الإعدادات"),
    "back": ("Back", "رجوع"),
    "rounds": ("Fish played", "عدد الصيدات"),
    "per_hour": ("Per hour", "في الساعة"),
    "presents": ("Presents", "الهدايا"),
    "time": ("Time fishing", "وقت الصيد"),
    "last": ("Last fish accuracy", "دقة آخر سمكة"),
    "average": ("Average accuracy", "متوسط الدقة"),
    "reset": ("Reset numbers", "تصفير الأرقام"),
    "keys": ("{key_toggle} start / pause    {key_quit} quit", "{key_toggle} تشغيل / إيقاف    {key_quit} خروج"),
    # settings
    "head_window": ("Windows", "النوافذ"),
    "background": ("Fish while I use other windows", "يصيد وأنا في نوافذ ثانية"),
    "return_window": ("Then return to my window", "بعدها يرجعني لنافذتي"),
    "on_top": ("Keep this window on top", "خل هالنافذة فوق الكل"),
    "head_walk": ("Drifting backwards", "الرجوع لورا"),
    "walk": ("Step forward now and then", "يمشي قدام كل فترة"),
    "walk_every": ("Casts between steps", "كم رمية بين كل خطوة"),
    "walk_ms": ("Step length (ms)", "طول الخطوة (ملي ثانية)"),
    "head_present": ("Presents and sound", "الهدايا والصوت"),
    "open_presents": ("Open presents", "يفتح الهدايا"),
    "save_presents": ("Save a picture of each", "يحفظ صورة لكل هدية"),
    "sound": ("Sound for presents and problems", "صوت للهدايا والمشاكل"),
    "head_stop": ("Stop by itself (0 = never)", "يوقف لحاله (0 = أبداً)"),
    "stop_rounds": ("After this many fish", "بعد كم سمكة"),
    "stop_minutes": ("After this many minutes", "بعد كم دقيقة"),
    "head_control": ("Controls", "التحكم"),
    "hold_e": ("Hold E for (seconds)", "مدة الضغط بالثواني"),
    "invert": ("Bar moves the wrong way", "الشريط يمشي بالعكس"),
    "key_toggle": ("Start / pause key", "زر التشغيل والإيقاف"),
    "key_quit": ("Quit key", "زر الخروج"),
}
if sys.platform != "win32":
    TEXTS["keys"] = (
        "Use Start/Pause or bind {key_toggle}/{key_quit} in Hyprland",
        "ابدأ أو أوقف من هنا، أو اربط {key_toggle}/{key_quit} في Hyprland",
    )

SECTIONS = (
    ("head_window", ("background", "return_window", "on_top")),
    ("head_walk", ("walk", "walk_every", "walk_ms")),
    ("head_present", ("open_presents", "save_presents", "sound")),
    ("head_stop", ("stop_rounds", "stop_minutes")),
    ("head_control", ("hold_e", "invert", "key_toggle", "key_quit")),
)
if sys.platform != "win32":
    SECTIONS = SECTIONS[1:]
RANGES = {"walk_every": (1, 100, 1), "walk_ms": (50, 1000, 50), "stop_rounds": (0, 9999, 10),
          "stop_minutes": (0, 1440, 10), "hold_e": (0.5, 8.0, 0.5)}


class Window:
    def __init__(self, bot, save, version=""):
        self.bot, self.save = bot, save
        self.root = root = tk.Tk()
        root.title(f"Fish Bot {version}".strip())
        root.configure(bg=BG)
        root.resizable(False, False)
        root.geometry("+20+120")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.option_add("*Font", (FONT, 11))
        self.page = None
        self.show(self.main_page)
        root.update()
        bot.window = win32gui.GetAncestor(root.winfo_id(), win32con.GA_ROOT) if sys.platform == "win32" else None

    # ----- helpers -----
    def text(self, name):
        return TEXTS[name][self.arabic]

    @property
    def arabic(self):
        return self.bot.settings["language"] == "ar"

    def show(self, build):
        """Replace the page. Arabic is laid out from the right."""
        self.start, self.end = ("right", "left") if self.arabic else ("left", "right")
        self.edge = "e" if self.arabic else "w"
        if self.page:
            self.page.destroy()
        self.status = None   # only the main page has live parts
        self.page = tk.Frame(self.root, bg=BG, padx=16, pady=14)
        self.page.pack()
        self.root.attributes("-topmost", self.bot.settings["on_top"])
        build()

    def make_button(self, parent, name, command, color=PANEL, **options):
        return tk.Button(parent, text=self.text(name), command=command, bg=color, fg=TEXT, relief="flat",
                         activebackground=FIELD, activeforeground=TEXT, padx=10, pady=4, **options)

    # ----- main page -----
    def main_page(self):
        page = self.page
        self.status = tk.Label(page, bg=BG, fg=TEXT, font=(FONT_BOLD, 14), anchor=self.edge,
                               justify=self.start, wraplength=330, height=2)
        self.status.pack(fill="x", pady=(0, 8))
        body = tk.Frame(page, bg=BG)
        body.pack(fill="x")
        self.canvas = tk.Canvas(body, width=TRACK_W, height=TRACK_H, bg=PANEL, highlightthickness=0)
        self.canvas.pack(side=self.start)
        side = tk.Frame(body, bg=BG, padx=16)
        side.pack(side=self.start, fill="both", expand=True)
        self.button = tk.Button(side, command=self.toggle, fg="white", activeforeground="white", relief="flat",
                                font=(FONT_BOLD, 13), width=20, pady=6)
        self.button.pack(fill="x", pady=(0, 10))
        self.numbers = {}
        for name in ("rounds", "per_hour", "presents", "time", "last", "average"):
            row = tk.Frame(side, bg=BG)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=self.text(name), bg=BG, fg=MUTED).pack(side=self.start)
            self.numbers[name] = tk.Label(row, bg=BG, fg=TEXT, font=(FONT_BOLD, 11))
            self.numbers[name].pack(side=self.end)

        foot = tk.Frame(page, bg=BG)
        foot.pack(fill="x", pady=(14, 8))
        self.make_button(foot, "settings", lambda: self.show(self.settings_page)).pack(side=self.start)
        self.make_button(foot, "reset", self.bot.reset_stats).pack(side=self.start, padx=8)
        tk.Button(foot, text="English" if self.arabic else "العربية", command=self.switch_language, bg=PANEL,
                  fg=TEXT, relief="flat", activebackground=FIELD, activeforeground=TEXT, padx=10, pady=4
                  ).pack(side=self.end)
        tk.Label(page, text=self.text("keys").format(**self.bot.settings), bg=BG, fg=MUTED,
                 anchor=self.edge).pack(fill="x")
        self.refresh()

    def switch_language(self):
        self.change("language", "en" if self.arabic else "ar")
        self.show(self.main_page)

    def toggle(self):
        self.bot.toggle()
        game = win32gui.FindWindow(None, "Roblox")
        if self.bot.running and game:
            try:
                if win32gui.IsIconic(game):
                    win32gui.ShowWindow(game, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(game)
            except win32gui.error:
                pass   # the bot brings the game forward itself, or asks for a click

    def refresh(self):
        bot = self.bot
        message = self.text("input_error") if bot.error == "ydotool" else bot.error or self.text(bot.status)
        self.status.config(text=message, fg="#ff8f8f" if bot.error else TEXT)
        color = RED if bot.running else GREEN
        self.button.config(text=self.text("pause" if bot.running else "start"), bg=color, activebackground=color)
        seconds, scores = bot.total_seconds(), bot.scores
        values = {
            "rounds": bot.rounds,
            "per_hour": round(bot.rounds * 3600 / seconds) if seconds > 60 else "-",
            "presents": bot.presents,
            "time": f"{int(seconds // 3600)}:{int(seconds // 60 % 60):02}:{int(seconds % 60):02}",
            "last": f"{scores[-1]:.0%}" if scores else "-",
            "average": f"{sum(scores) / len(scores):.0%}" if scores else "-",
        }
        for name, value in values.items():
            self.numbers[name].config(text=value)
        self.canvas.delete("all")
        if bot.state:
            fish, top, bottom = bot.state
            if top is not None:
                self.canvas.create_rectangle(6, top * TRACK_H, TRACK_W - 6, bottom * TRACK_H, fill=GREEN, width=0)
            if fish is not None:
                y = fish * TRACK_H
                self.canvas.create_oval(14, y - 7, TRACK_W - 14, y + 7, fill=CYAN, width=0)

    # ----- settings page -----
    def settings_page(self):
        for head, names in SECTIONS:
            tk.Label(self.page, text=self.text(head), bg=BG, fg=CYAN, font=(FONT_BOLD, 11),
                     anchor=self.edge).pack(fill="x", pady=(8, 2))
            for name in names:
                self.setting_row(name)
        self.make_button(self.page, "back", self.leave_settings, GREEN).pack(fill="x", pady=(14, 0))

    def leave_settings(self):
        self.root.focus_set()   # commits a number still being typed
        self.root.update()
        self.show(self.main_page)

    def setting_row(self, name):
        row = tk.Frame(self.page, bg=BG)
        row.pack(fill="x", pady=1)
        label = tk.Label(row, text=self.text(name), bg=BG, fg=TEXT)
        label.pack(side=self.start, padx=(0, 24) if self.start == "left" else (24, 0))
        value = self.bot.settings[name]
        if isinstance(value, bool):
            var = tk.BooleanVar(value=value)
            box = tk.Checkbutton(row, variable=var, command=lambda: self.change(name, var.get()), bg=BG, fg=TEXT,
                                 selectcolor=FIELD, activebackground=BG, activeforeground=TEXT)
            box.var = var   # Tk forgets variables nothing refers to
            label.bind("<Button-1>", lambda _: box.invoke())
        elif name in RANGES:
            low, high, step = RANGES[name]
            var = tk.StringVar(value=f"{value:g}")
            box = tk.Spinbox(row, from_=low, to=high, increment=step, textvariable=var, width=6, justify="center",
                             bg=FIELD, fg=TEXT, buttonbackground=PANEL, insertbackground=TEXT, relief="flat",
                             format="%.1f" if isinstance(value, float) else "%.0f",
                             command=lambda: self.change_number(name, var))
            box.bind("<FocusOut>", lambda _: self.change_number(name, var))
            box.bind("<Return>", lambda _: self.change_number(name, var))
        else:
            other = "key_quit" if name == "key_toggle" else "key_toggle"
            var = tk.StringVar(value=value)

            def pick(choice):
                if choice == self.bot.settings[other]:
                    var.set(self.bot.settings[name])   # one key cannot do both
                else:
                    self.change(name, choice)

            box = tk.OptionMenu(row, var, *KEYS, command=pick)
            box.config(bg=FIELD, fg=TEXT, relief="flat", highlightthickness=0, activebackground=PANEL,
                       activeforeground=TEXT, width=4)
        box.pack(side=self.end)

    def change_number(self, name, var):
        low, high, _ = RANGES[name]
        kind = type(self.bot.settings[name])
        try:
            value = kind(min(max(float(var.get()), low), high))
        except ValueError:
            value = self.bot.settings[name]   # not a number: keep the old one
        var.set(f"{value:g}")
        self.change(name, value)

    def change(self, name, value):
        if self.bot.settings[name] != value:
            self.bot.settings[name] = value
            self.save(self.bot.settings)
        if name == "on_top":
            self.root.attributes("-topmost", value)

    # ----- life -----
    def loop(self, thread):
        if not thread.is_alive() and not self.bot.error:
            self.root.destroy()   # quit key
            return
        if self.bot.error and not self.status:
            self.show(self.main_page)   # the error is shown there
        if self.status:
            self.refresh()
        self.root.after(33, self.loop, thread)

    def close(self):
        self.bot.quit = True
        if self.bot.error:
            self.root.destroy()
