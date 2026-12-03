import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from GestureController import (
    EQUALIZER_BANDS,
    EQUALIZER_DEPENDENCY_ERROR,
    EQUALIZER_PRESETS,
    GestureMusicController,
    RealtimeEqualizer,
)


class EqualizerTests(unittest.TestCase):
    @unittest.skipIf(EQUALIZER_DEPENDENCY_ERROR, "audio-processing dependencies are unavailable")
    def test_bass_gain_changes_processed_pcm(self):
        sample_rate = 44100
        times = np.arange(sample_rate) / sample_rate
        tone = (np.sin(2 * np.pi * 60 * times) * 3000).astype(np.int16)
        stereo = np.column_stack((tone, tone))
        gains = dict(EQUALIZER_PRESETS["Normal"])
        baseline = RealtimeEqualizer().process(stereo, gains, sample_rate)

        gains["60"] = 9.0
        equalized = RealtimeEqualizer().process(stereo, gains, sample_rate)
        baseline_rms = np.sqrt(np.mean(np.frombuffer(baseline, dtype=np.int16).astype(np.float64) ** 2))
        equalized_rms = np.sqrt(np.mean(np.frombuffer(equalized, dtype=np.int16).astype(np.float64) ** 2))

        self.assertGreater(equalized_rms, baseline_rms * 1.5)

    def test_normal_preset_preserves_pcm(self):
        samples = np.array([[100, -100], [200, -200]], dtype=np.int16)
        output = RealtimeEqualizer().process(
            samples,
            EQUALIZER_PRESETS["Normal"],
            44100,
        )
        self.assertEqual(output, samples.tobytes())

    def test_removing_current_song_stops_and_deletes_only_song_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            songs_directory = Path(temporary_directory)
            song_path = songs_directory / "current.mp3"
            song_path.write_bytes(b"mp3 bytes")
            controller = GestureMusicController.__new__(GestureMusicController)
            controller._lock = threading.RLock()
            controller._playback_lifecycle_lock = threading.RLock()
            controller._songs = [{"name": song_path.name, "path": song_path, "duration": 2.0}]
            controller._stream_threads = {}
            controller._current_song_index = 0
            controller._equalizer_available = False
            controller._is_playing = True
            controller._play_started_at = 1.0
            controller._position_seconds = 0.5

            with patch("GestureController.SONGS_DIR", songs_directory):
                with patch("pygame.mixer.get_init", return_value=(44100, -16, 2)):
                    with patch("pygame.mixer.music.stop") as stop:
                        with patch("pygame.mixer.music.unload") as unload:
                            self.assertEqual(controller.remove_song(song_path.name), [])

            stop.assert_called_once_with()
            unload.assert_called_once_with()
            self.assertFalse(song_path.exists())
            self.assertFalse(controller._is_playing)
            self.assertIsNone(controller._current_song_index)

    def test_removing_file_outside_songs_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            songs_directory = root / "Songs"
            songs_directory.mkdir()
            external_song = root / "outside.mp3"
            external_song.write_bytes(b"mp3 bytes")
            controller = GestureMusicController.__new__(GestureMusicController)
            controller._lock = threading.RLock()
            controller._playback_lifecycle_lock = threading.RLock()
            controller._songs = [{"name": external_song.name, "path": external_song, "duration": 2.0}]
            controller._current_song_index = None
            controller._equalizer_available = False

            with patch("GestureController.SONGS_DIR", songs_directory):
                with self.assertRaises(ValueError):
                    controller.remove_song(external_song.name)

            self.assertTrue(external_song.exists())

    def test_equalizer_presets_cover_all_five_bands(self):
        expected = {str(band) for band in EQUALIZER_BANDS}
        for gains in EQUALIZER_PRESETS.values():
            self.assertEqual(set(gains), expected)

    def test_controller_applies_presets_and_rejects_out_of_range_gains(self):
        controller = GestureMusicController.__new__(GestureMusicController)
        controller._lock = threading.RLock()
        controller._playback_lifecycle_lock = threading.RLock()
        controller._equalizer_available = True
        controller._equalizer_error = None
        controller._equalizer_gains = dict(EQUALIZER_PRESETS["Normal"])

        controller.set_equalizer_preset("Vocal")
        self.assertEqual(controller._equalizer_gains, EQUALIZER_PRESETS["Vocal"])
        invalid = dict(EQUALIZER_PRESETS["Normal"])
        invalid["60"] = 13
        with self.assertRaises(ValueError):
            controller.set_equalizer(invalid)


if __name__ == "__main__":
    unittest.main()
