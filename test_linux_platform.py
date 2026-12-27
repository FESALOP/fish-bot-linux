import json
import os
import socket
import tempfile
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
        encoded, ppm = cv2.imencode(".ppm", source)
        self.assertTrue(encoded)
        process = SimpleNamespace(returncode=0, stdout=ppm.tobytes(), stderr=b"")
        with patch("linux_platform.subprocess.run", return_value=process) as command:
            image = lp.capture_screen(20, 30, 20, 10)
        self.assertEqual(image.shape, (10, 20, 3))
        self.assertEqual(
            command.call_args.args[0],
            ["grim", "-t", "ppm", "-g", "20,30 20x10", "-"],
        )

    def test_mouse_hold_uses_ydotool_down_and_up_masks(self):
        with patch.object(lp, "_command") as command:
            lp.mouse_event(lp.win32con.MOUSEEVENTF_LEFTDOWN)
            lp.mouse_event(lp.win32con.MOUSEEVENTF_LEFTUP)
        self.assertEqual(
            [call.args for call in command.call_args_list],
            [("ydotool", "click", "0x40"), ("ydotool", "click", "0x80")],
        )

    def test_mouse_wheel_uses_ydotool_scroll(self):
        with patch.object(lp, "_command") as command:
            lp.mouse_event(lp.win32con.MOUSEEVENTF_WHEEL, data=120)
            lp.mouse_event(lp.win32con.MOUSEEVENTF_WHEEL, data=-120)
        self.assertEqual(
            [call.args for call in command.call_args_list],
            [
                ("ydotool", "mousemove", "--wheel", "0", "1"),
                ("ydotool", "mousemove", "--wheel", "0", "-1"),
            ],
        )

    def test_cursor_uses_hyprland_absolute_positioning(self):
        with patch.object(lp, "_command") as command:
            lp.set_cursor((123, 456))
        command.assert_called_once_with("hyprctl", "dispatch", "movecursor", "123", "456")

    def test_check_ydotool_requires_a_reachable_socket(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "ydotool.sock")
            with patch.dict(os.environ, {"YDOTOOL_SOCKET": path}):
                with self.assertRaisesRegex(lp.DesktopError, "ydotoold is unavailable"):
                    lp.check_ydotool()

                server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    server.bind(path)
                    server.listen(1)
                    lp.check_ydotool()
                finally:
                    server.close()


if __name__ == "__main__":
    unittest.main()
