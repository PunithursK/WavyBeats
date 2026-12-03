import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from GestureController import GestureMusicController


class StaticDetector:
    def __init__(self, gesture):
        landmarks = [SimpleNamespace(x=0.5, y=0.8) for _ in range(21)]
        if gesture == "thumbs_up":
            landmarks[3].x = 0.5
            landmarks[4].x = 0.6
            landmarks[4].y = 0.3
            landmarks[6].y = 0.5
            landmarks[8].y = 0.6
        else:
            landmarks[4].x = 0.36
            landmarks[6].y = 0.5
            landmarks[8].y = 0.2
            if gesture == "previous":
                landmarks[10].y = 0.5
                landmarks[12].y = 0.2
        self._landmarks = landmarks

    def detect(self, _image):
        return SimpleNamespace(hand_landmarks=[self._landmarks])


class GestureRecognitionTests(unittest.TestCase):
    def test_controller_creates_missing_songs_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            songs_directory = Path(temporary_directory) / "Songs"
            with patch("GestureController.SONGS_DIR", songs_directory):
                with patch("pygame.mixer.init", side_effect=RuntimeError("Audio unavailable")):
                    controller = GestureMusicController()

            self.assertTrue(songs_directory.is_dir())
            self.assertEqual(controller.songs(), [])

    def make_controller(self):
        controller = GestureMusicController.__new__(GestureMusicController)
        controller._lock = threading.RLock()
        controller._gestures_enabled = True
        controller._hand_detected = False
        controller._detected_gesture = None
        controller._stable_gesture = None
        controller._gesture_count = 0
        controller._last_gesture_time = time.monotonic() + 60
        controller._gesture_error = None
        return controller

    def test_existing_gestures_are_recognized(self):
        for expected in ("thumbs_up", "next", "previous"):
            with self.subTest(gesture=expected):
                controller = self.make_controller()
                controller._process_frame(
                    np.zeros((480, 640, 3), dtype=np.uint8),
                    StaticDetector(expected),
                )
                self.assertTrue(controller._hand_detected)
                self.assertEqual(controller._detected_gesture, expected)

    def test_gestures_wait_for_stability_and_cooldown(self):
        actions = {
            "thumbs_up": "toggle_playback",
            "next": "next_song",
            "previous": "previous_song",
        }
        for gesture, action_name in actions.items():
            with self.subTest(gesture=gesture):
                controller = self.make_controller()
                controller._last_gesture_time = time.monotonic() - 60
                triggered = []
                setattr(controller, action_name, lambda: triggered.append(gesture))
                detector = StaticDetector(gesture)
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                for _ in range(4):
                    controller._process_frame(frame, detector)
                self.assertEqual(triggered, [])
                controller._process_frame(frame, detector)
                self.assertEqual(triggered, [gesture])
                for _ in range(5):
                    controller._process_frame(frame, detector)
                self.assertEqual(triggered, [gesture])


if __name__ == "__main__":
    unittest.main()
