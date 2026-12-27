import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

import linux_platform as lp


class LinuxPlatformTests(unittest.TestCase):
    def test_find_game_matches_roblox_or_sober(self):
        windows = [
            {"address": "0x1", "class": "kitty", "title": "Terminal"},
            {"address": "0x2", "class": "Sober", "title": "Roblox"},
        ]
        with patch.object(lp, "_command", return_value=json.dumps(windows)):
            self.assertEqual(lp.find_game(), "0x2")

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
        with patch("linux_platform.subprocess.run", return_value=process):
            image = lp.capture_screen(20, 30, 20, 10)
        self.assertEqual(image.shape, (10, 20, 3))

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
