import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import cv2
import numpy as np

import linux_platform as lp


class LinuxPlatformTests(unittest.TestCase):
    def setUp(self):
        lp._clients_cache = (0.0, [])
        lp._active_cache = (0.0, None)
        self.backend = patch.object(lp, "BACKEND", "hyprland")
        self.backend.start()

    def tearDown(self):
        self.backend.stop()

    def test_find_game_matches_roblox_or_sober(self):
        windows = [
            {"address": "0x1", "class": "kitty", "title": "Terminal"},
            {"address": "0x2", "class": "Sober", "title": "Roblox"},
        ]
        with patch.object(lp, "_command", return_value=json.dumps(windows)):
            self.assertEqual(lp.find_game(), "0x2")

    def test_backend_selection_prefers_hyprland_or_i3_session(self):
        with patch.dict(os.environ, {
            "HYPRLAND_INSTANCE_SIGNATURE": "",
            "XDG_SESSION_TYPE": "x11",
            "WAYLAND_DISPLAY": "",
            "DISPLAY": ":0",
        }, clear=True), patch.object(lp.shutil, "which", return_value="/usr/bin/xdotool"):
            self.assertEqual(lp._select_backend(), "x11")
        with patch.dict(os.environ, {
            "HYPRLAND_INSTANCE_SIGNATURE": "instance",
            "XDG_SESSION_TYPE": "wayland",
            "WAYLAND_DISPLAY": "wayland-1",
            "DISPLAY": ":0",
        }, clear=True), patch.object(lp.shutil, "which", return_value="/usr/bin/hyprctl"):
            self.assertEqual(lp._select_backend(), "hyprland")

    def test_i3_x11_finds_sober_window(self):
        outputs = {
            ("xdotool", "search", "--onlyvisible", "--name", ".*[Rr]oblox.*|.*[Ss]ober.*"): "42",
            ("xdotool", "getwindowname", "42"): "Sober - Roblox",
            ("xdotool", "getwindowgeometry", "--shell", "42"): "X=10\nY=20\nWIDTH=800\nHEIGHT=600",
        }
        with patch.object(lp, "BACKEND", "x11"), patch.object(
            lp, "_command", side_effect=lambda *args, **_: outputs[args]
        ):
            self.assertEqual(lp.find_game(), 42)
            self.assertEqual(lp._get_window_rect(42), (10, 20, 810, 620))

    def test_i3_x11_input_uses_xdotool(self):
        with patch.object(lp, "BACKEND", "x11"), patch.object(lp, "_command") as command:
            lp.mouse_event(lp.win32con.MOUSEEVENTF_LEFTDOWN)
            lp.mouse_event(lp.win32con.MOUSEEVENTF_LEFTUP)
            lp.mouse_event(lp.win32con.MOUSEEVENTF_WHEEL, data=120)
            lp.keybd_event(0, 0x12, 0, 0)
            lp.keybd_event(0, 0x12, lp.win32con.KEYEVENTF_KEYUP, 0)
        self.assertEqual(
            [call.args for call in command.call_args_list],
            [
                ("xdotool", "mousedown", "1"),
                ("xdotool", "mouseup", "1"),
                ("xdotool", "click", "4"),
                ("xdotool", "keydown", "e"),
                ("xdotool", "keyup", "e"),
            ],
        )

    def test_client_geometry_is_used_for_screen_bounds(self):
        windows = [{"address": "0x2", "at": [100, 40], "size": [800, 600]}]
        with patch.object(lp, "_clients", return_value=windows):
            self.assertEqual(lp._get_window_rect("0x2"), (100, 40, 900, 640))

    def test_hyprland_cursor_position_output(self):
        with patch.object(lp, "_command", return_value="123, 456") as command:
            self.assertEqual(lp._cursor(), (123, 456))
        command.assert_called_once_with("hyprctl", "cursorpos")

    def test_capture_resizes_for_hidpi_screens(self):
        source = np.full((20, 40, 3), 127, dtype=np.uint8)
        encoded, png = cv2.imencode(".png", source)
        self.assertTrue(encoded)
        process = SimpleNamespace(returncode=0, stdout=png.tobytes(), stderr=b"")
        with patch("linux_platform.shutil.which", return_value="/usr/bin/grim"), patch(
            "linux_platform.subprocess.run", return_value=process
        ):
            image = lp.capture_screen(20, 30, 20, 10)
        self.assertEqual(image.shape, (10, 20, 3))

    def test_i3_x11_capture_uses_mss_region(self):
        pixels = np.full((10, 20, 4), 127, dtype=np.uint8)
        screen = MagicMock()
        screen.__enter__.return_value = screen
        screen.grab.return_value = pixels
        with patch.object(lp, "BACKEND", "x11"), patch.object(lp.mss, "MSS", return_value=screen):
            image = lp.capture_screen(20, 30, 20, 10)
        self.assertEqual(image.shape, (10, 20, 3))
        self.assertTrue((image == 127).all())
        screen.grab.assert_called_once_with({
            "left": 20, "top": 30, "width": 20, "height": 10
        })

    def test_mouse_hold_uses_ydotool_down_and_up_masks(self):
        with patch.object(lp, "_command") as command:
            lp.mouse_event(lp.win32con.MOUSEEVENTF_LEFTDOWN)
            lp.mouse_event(lp.win32con.MOUSEEVENTF_LEFTUP)
        self.assertEqual(
            [call.args for call in command.call_args_list],
            [("ydotool", "click", "0x40"), ("ydotool", "click", "0x80")],
        )


if __name__ == "__main__":
    unittest.main()
