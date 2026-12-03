import threading
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from GestureController import GestureMusicController


class CameraOpeningTests(unittest.TestCase):
    @patch("GestureController.sys.platform", "win32")
    @patch("GestureController.cv2.VideoCapture")
    def test_windows_tries_media_foundation_after_directshow_fails(self, video_capture):
        failed_capture = MagicMock()
        failed_capture.isOpened.return_value = False
        working_capture = MagicMock()
        working_capture.isOpened.return_value = True
        first_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        working_capture.read.return_value = (True, first_frame)

        def open_camera(_camera_id, backend):
            if backend == GestureMusicController._camera_backends()[0][0]:
                return failed_capture
            self.assertTrue(failed_capture.release.called)
            return working_capture

        video_capture.side_effect = open_camera
        capture, frame = GestureMusicController.__new__(
            GestureMusicController
        )._open_camera(1)

        self.assertIs(capture, working_capture)
        self.assertIs(frame, first_frame)
        self.assertEqual(video_capture.call_count, 2)

    @patch("GestureController.sys.platform", "win32")
    @patch("GestureController.cv2.VideoCapture")
    def test_opened_camera_without_frames_is_released_and_reported(self, video_capture):
        captures = []
        for _ in GestureMusicController._camera_backends():
            capture = MagicMock()
            capture.isOpened.return_value = True
            capture.read.return_value = (False, None)
            captures.append(capture)
        video_capture.side_effect = captures

        with self.assertRaisesRegex(RuntimeError, "opened but no frames"):
            GestureMusicController.__new__(GestureMusicController)._open_camera(2)

        for capture in captures:
            capture.release.assert_called_once()

    @patch.object(GestureMusicController, "_open_camera")
    def test_discovery_lists_only_devices_that_open_and_return_frames(self, open_camera):
        controller = GestureMusicController.__new__(GestureMusicController)
        controller._camera_lifecycle_lock = threading.RLock()
        controller._camera_thread = None
        controller._lock = threading.RLock()
        controller._camera_id = None
        controller._available_cameras = []
        captures = {2: MagicMock(), 5: MagicMock()}

        def probe(camera_id):
            if camera_id not in captures:
                raise RuntimeError("unavailable")
            return captures[camera_id], np.zeros((1, 1, 3), dtype=np.uint8)

        open_camera.side_effect = probe
        cameras = controller.discover_cameras()

        self.assertEqual(cameras, [
            {"id": 2, "name": "Camera 3"},
            {"id": 5, "name": "Camera 6"},
        ])
        self.assertEqual(controller._camera_id, 2)
        for capture in captures.values():
            capture.release.assert_called_once()


class SongRefreshTests(unittest.TestCase):
    @patch.object(GestureMusicController, "_discover_songs")
    def test_refresh_preserves_current_playing_song_and_position(self, discover):
        discover.return_value = [
            {"name": "added.mp3", "duration": 12.0},
            {"name": "current.mp3", "duration": 30.0},
        ]
        controller = GestureMusicController.__new__(GestureMusicController)
        controller._lock = threading.RLock()
        controller._playback_lifecycle_lock = threading.RLock()
        controller._songs = [{"name": "current.mp3", "duration": 30.0}]
        controller._current_song_index = 0
        controller._is_playing = True
        controller._play_started_at = 123.0
        controller._position_seconds = 4.5

        songs = controller.refresh_songs()

        self.assertEqual(controller._current_song_index, 1)
        self.assertTrue(controller._is_playing)
        self.assertEqual(controller._play_started_at, 123.0)
        self.assertEqual(controller._position_seconds, 4.5)
        self.assertEqual(len(songs), 2)


if __name__ == "__main__":
    unittest.main()
