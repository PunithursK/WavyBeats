"""Thread-safe camera, gesture-recognition, and music-playback controller."""

import os
import sys
import threading
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import pygame
from mutagen import MutagenError
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from mutagen.mp3 import MP3

try:
    import miniaudio
    from scipy.signal import sosfilt, sosfilt_zi
except (ImportError, OSError) as error:
    miniaudio = None
    sosfilt = None
    sosfilt_zi = None
    EQUALIZER_DEPENDENCY_ERROR = str(error)
else:
    EQUALIZER_DEPENDENCY_ERROR = None


ROOT_DIR = Path(__file__).resolve().parent
SONGS_DIR = Path(os.environ.get("WAVYBEATS_SONGS_DIR", str(ROOT_DIR / "Songs")))
MODEL_PATH = ROOT_DIR / "hand_landmarker.task"
GESTURE_COOLDOWN = 3
STABLE_FRAMES = 5
CAMERA_INDEX_LIMIT = 10
EQUALIZER_BANDS = (60, 230, 910, 3600, 14000)
EQUALIZER_PRESETS = {
    "Normal": {str(band): 0.0 for band in EQUALIZER_BANDS},
    "Bass Boost": {"60": 6.0, "230": 4.0, "910": 0.0, "3600": 0.0, "14000": 0.0},
    "Treble Boost": {"60": 0.0, "230": 0.0, "910": 0.0, "3600": 4.0, "14000": 6.0},
    "Vocal": {"60": -3.0, "230": 1.0, "910": 4.0, "3600": 3.0, "14000": -2.0},
    "Balanced": {"60": 2.0, "230": 1.0, "910": -1.0, "3600": 1.0, "14000": 2.0},
}
EQUALIZER_CHUNK_FRAMES = 4096


class RealtimeEqualizer:
    def __init__(self):
        self._states = {}
        self._gains = {}

    @staticmethod
    def _peaking_filter(frequency, gain_db, sample_rate):
        quality = 1.0
        amplitude = 10 ** (gain_db / 40)
        omega = 2 * np.pi * frequency / sample_rate
        alpha = np.sin(omega) / (2 * quality)
        cosine = np.cos(omega)
        a0 = 1 + alpha / amplitude
        return np.array([[
            (1 + alpha * amplitude) / a0,
            -2 * cosine / a0,
            (1 - alpha * amplitude) / a0,
            1.0,
            -2 * cosine / a0,
            (1 - alpha / amplitude) / a0,
        ]], dtype=np.float64)

    def process(self, samples, gains, sample_rate):
        pcm = np.asarray(samples, dtype=np.int16)
        if pcm.ndim != 2 or not pcm.shape[0]:
            raise ValueError("Equalizer input must be non-empty interleaved PCM.")
        if all(gains[str(band)] == 0 for band in EQUALIZER_BANDS):
            self._states.clear()
            self._gains = dict(gains)
            return pcm.tobytes()

        channels = pcm.shape[1]
        processed = pcm.astype(np.float64) / 32768.0
        for band in EQUALIZER_BANDS:
            key = str(band)
            gain = gains[key]
            if gain == 0:
                self._states[key] = None
                self._gains[key] = gain
                continue
            coefficients = self._peaking_filter(band, gain, sample_rate)
            state = self._states.get(key)
            if state is None or self._gains.get(key) != gain:
                initial = sosfilt_zi(coefficients)[:, :, None]
                state = initial * processed[0][None, None, :]
                if state.shape[2] != channels:
                    state = np.repeat(initial, channels, axis=2) * processed[0][None, None, :]
            processed, state = sosfilt(
                coefficients,
                processed,
                axis=0,
                zi=state,
            )
            self._states[key] = state
            self._gains[key] = gain

        processed = np.nan_to_num(processed, nan=0.0, posinf=1.0, neginf=-1.0)
        return (np.clip(processed, -1.0, 1.0) * 32767).astype(np.int16).tobytes()


class GestureMusicController:
    def __init__(self):
        SONGS_DIR.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._playback_lifecycle_lock = threading.RLock()
        self._camera_lifecycle_lock = threading.RLock()
        self._camera_thread = None
        self._camera_stop = threading.Event()
        self._capture = None
        self._camera_id = None
        self._available_cameras = []
        self._camera_connected = False
        self._camera_error = None
        self._gesture_error = None
        self._frame = None
        self._frame_version = 0
        self._hand_detected = False
        self._detected_gesture = None
        self._stable_gesture = None
        self._gesture_count = 0
        self._gestures_enabled = True
        self._preview_enabled = True
        self._last_gesture_time = time.monotonic()
        self._detector = None
        self._songs = self._discover_songs()
        self._current_song_index = 0 if self._songs else None
        self._is_playing = False
        self._volume = 0.7
        self._play_started_at = None
        self._position_seconds = 0.0
        self._audio_error = None
        self._playback_error = None
        self._equalizer_gains = dict(EQUALIZER_PRESETS["Normal"])
        self._equalizer_available = False
        self._equalizer_error = EQUALIZER_DEPENDENCY_ERROR
        self._stream_rate = None
        self._stream_channels = None
        self._stream_channel = None
        self._stream_generation = 0
        self._stream_stop = None
        self._stream_thread = None
        self._stream_threads = {}

        try:
            pygame.mixer.init()
            self._initialize_equalizer()
            pygame.mixer.music.set_volume(self._volume)
        except (pygame.error, RuntimeError) as error:
            if isinstance(error, pygame.error):
                self._audio_error = str(error)
            else:
                self._playback_error = str(error)

    def _initialize_equalizer(self):
        if EQUALIZER_DEPENDENCY_ERROR:
            self._equalizer_error = (
                "Install miniaudio and scipy to enable equalizer processing: "
                + EQUALIZER_DEPENDENCY_ERROR
            )
            return
        mixer_format = pygame.mixer.get_init()
        if not mixer_format:
            self._equalizer_error = "The Pygame audio mixer is not initialized."
            return
        sample_rate, sample_format, channels = mixer_format
        if sample_format != -16 or channels not in (1, 2):
            self._equalizer_error = (
                "Equalizer processing requires signed 16-bit mono or stereo audio."
            )
            return
        if sample_rate <= 2 * max(EQUALIZER_BANDS):
            self._equalizer_error = (
                "Equalizer processing requires an audio sample rate above 28 kHz."
            )
            return
        self._stream_rate = sample_rate
        self._stream_channels = channels
        self._stream_channel = pygame.mixer.Channel(0)
        self._equalizer_available = True
        self._equalizer_error = None

    @staticmethod
    def _discover_songs():
        if not SONGS_DIR.is_dir():
            return []
        songs = sorted(
            (path for path in SONGS_DIR.iterdir()
             if path.is_file() and path.suffix.lower() == ".mp3"),
            key=lambda path: path.name.casefold(),
        )
        return [
            {
                "name": path.name,
                "path": path,
                "duration": GestureMusicController._song_duration(path),
            }
            for path in songs
        ]

    def refresh_songs(self):
        with self._playback_lifecycle_lock:
            songs = self._discover_songs()
            with self._lock:
                current_song = self._current_song_locked()
                current_name = current_song["name"] if current_song else None
                self._songs = songs
                self._current_song_index = next(
                    (index for index, song in enumerate(songs) if song["name"] == current_name),
                    0 if songs else None,
                )
                if not songs:
                    self._is_playing = False
                    self._play_started_at = None
                    self._position_seconds = 0.0
                return self.songs()

    def remove_song(self, song_name):
        threads = []
        with self._playback_lifecycle_lock:
            with self._lock:
                index = next(
                    (i for i, song in enumerate(self._songs) if song["name"] == song_name),
                    None,
                )
                if index is None:
                    raise ValueError("The selected song is not in the Songs folder.")
                song = self._songs[index]
                song_path = Path(song["path"])
                songs_root = SONGS_DIR.resolve()
                try:
                    resolved_path = song_path.resolve(strict=True)
                except OSError as error:
                    raise RuntimeError("The selected song file is unavailable: " + str(error)) from error
                if (
                    song_path.suffix.lower() != ".mp3"
                    or resolved_path.parent != songs_root
                    or resolved_path.is_dir()
                ):
                    raise ValueError("Only MP3 files inside the Songs folder can be removed.")

                if index == self._current_song_index:
                    if self._equalizer_available:
                        self._cancel_stream_locked()
                    elif pygame.mixer.get_init():
                        try:
                            pygame.mixer.music.stop()
                            pygame.mixer.music.unload()
                        except pygame.error as error:
                            raise RuntimeError("Could not stop the selected song: " + str(error)) from error
                    self._is_playing = False
                    self._play_started_at = None
                    self._position_seconds = 0.0
                threads = [
                    stream["thread"]
                    for stream in self._stream_threads.values()
                    if stream["path"] == song_path
                ]

            for thread in threads:
                if thread is not threading.current_thread():
                    thread.join(timeout=10)
                if thread.is_alive():
                    raise RuntimeError("Audio playback did not release the song file in time.")

            with self._lock:
                index = next(
                    (i for i, song in enumerate(self._songs) if song["name"] == song_name),
                    None,
                )
                if index is None:
                    raise ValueError("The selected song is no longer in the library.")
                path = Path(self._songs[index]["path"])
                try:
                    resolved_path = path.resolve(strict=True)
                except OSError as error:
                    raise RuntimeError("The selected song file is unavailable: " + str(error)) from error
                if (
                    path.suffix.lower() != ".mp3"
                    or resolved_path.parent != SONGS_DIR.resolve()
                    or resolved_path.is_dir()
                ):
                    raise ValueError("Only files inside the Songs folder can be removed.")
                try:
                    path.unlink()
                except OSError as error:
                    raise RuntimeError("Could not remove " + song_name + ": " + str(error)) from error

                self._songs.pop(index)
                if not self._songs:
                    self._current_song_index = None
                    self._is_playing = False
                    self._play_started_at = None
                    self._position_seconds = 0.0
                elif self._current_song_index is not None:
                    if self._current_song_index == index:
                        self._current_song_index = min(index, len(self._songs) - 1)
                    elif self._current_song_index > index:
                        self._current_song_index -= 1
                return self.songs()

    @staticmethod
    def _song_duration(path):
        try:
            return float(MP3(path).info.length)
        except (MutagenError, OSError, ValueError, TypeError):
            return 0.0

    def _require_audio(self):
        if self._audio_error:
            raise RuntimeError("Audio playback is unavailable: " + self._audio_error)
        if not self._songs:
            raise RuntimeError("No MP3 files were found in the Songs folder.")

    def _play_song_locked(self, index):
        self._require_audio()
        song = self._songs[index]
        if self._equalizer_available:
            self._cancel_stream_locked()
        else:
            try:
                pygame.mixer.music.load(str(song["path"]))
                pygame.mixer.music.play()
                pygame.mixer.music.set_volume(self._volume)
            except pygame.error as error:
                self._is_playing = False
                self._play_started_at = None
                self._playback_error = str(error)
                raise RuntimeError("Could not play " + song["name"] + ": " + str(error)) from error
        self._playback_error = None
        self._current_song_index = index
        self._is_playing = True
        self._position_seconds = 0.0
        self._play_started_at = time.monotonic()
        if self._equalizer_available:
            self._start_stream_locked(song["path"], 0.0)

    def play(self, song_name=None):
        with self._playback_lifecycle_lock:
            with self._lock:
                self._require_audio()
                if song_name is not None:
                    match = next(
                        (i for i, song in enumerate(self._songs) if song["name"] == song_name),
                        None,
                    )
                    if match is None:
                        raise ValueError("The selected song is not in the Songs folder.")
                    if match != self._current_song_index or not self._is_playing:
                        self._play_song_locked(match)
                elif self._is_playing:
                    return
                elif self._current_song_index is not None and self._position_seconds > 0:
                    try:
                        if self._equalizer_available:
                            self._stream_channel.unpause()
                        else:
                            pygame.mixer.music.unpause()
                    except pygame.error as error:
                        raise RuntimeError("Could not resume playback: " + str(error)) from error
                    self._is_playing = True
                    self._play_started_at = time.monotonic()
                else:
                    self._play_song_locked(self._current_song_index or 0)

    def pause(self):
        with self._playback_lifecycle_lock:
            with self._lock:
                self._require_audio()
                if self._is_playing:
                    self._position_seconds = self._current_position_locked()
                    try:
                        if self._equalizer_available:
                            self._stream_channel.pause()
                        else:
                            pygame.mixer.music.pause()
                    except pygame.error as error:
                        raise RuntimeError("Could not pause playback: " + str(error)) from error
                    self._is_playing = False
                    self._play_started_at = None

    def toggle_playback(self):
        with self._playback_lifecycle_lock:
            with self._lock:
                playing = self._is_playing
            if playing:
                self.pause()
            else:
                self.play()

    def next_song(self):
        with self._playback_lifecycle_lock:
            with self._lock:
                self._require_audio()
                index = 0 if self._current_song_index is None else (
                    self._current_song_index + 1
                ) % len(self._songs)
                self._play_song_locked(index)

    def previous_song(self):
        with self._playback_lifecycle_lock:
            with self._lock:
                self._require_audio()
                index = 0 if self._current_song_index is None else (
                    self._current_song_index - 1
                ) % len(self._songs)
                self._play_song_locked(index)

    def set_volume(self, volume):
        with self._playback_lifecycle_lock:
            with self._lock:
                if self._audio_error:
                    raise RuntimeError("Audio playback is unavailable: " + self._audio_error)
                try:
                    if self._equalizer_available:
                        self._stream_channel.set_volume(volume)
                    else:
                        pygame.mixer.music.set_volume(volume)
                except pygame.error as error:
                    raise RuntimeError("Could not update volume: " + str(error)) from error
                self._volume = volume

    def set_equalizer(self, gains):
        with self._playback_lifecycle_lock:
            with self._lock:
                if not self._equalizer_available:
                    raise RuntimeError(
                        "Equalizer is unavailable: " + (self._equalizer_error or "unsupported audio output.")
                    )
                if set(gains) != {str(band) for band in EQUALIZER_BANDS}:
                    raise ValueError("Equalizer settings must include all five frequency bands.")
                validated = {}
                for band in EQUALIZER_BANDS:
                    key = str(band)
                    gain = gains[key]
                    if isinstance(gain, bool) or not isinstance(gain, (int, float)):
                        raise ValueError("Equalizer gains must be numeric.")
                    if not np.isfinite(gain) or not -12 <= gain <= 12:
                        raise ValueError("Equalizer gains must be between -12 and +12 dB.")
                    validated[key] = float(gain)
                self._equalizer_gains = validated

    def set_equalizer_preset(self, preset):
        if preset not in EQUALIZER_PRESETS:
            raise ValueError("Unknown equalizer preset.")
        self.set_equalizer(EQUALIZER_PRESETS[preset])

    def _cancel_stream_locked(self):
        stop_event = self._stream_stop
        thread = self._stream_thread
        if stop_event is not None:
            stop_event.set()
        if self._stream_channel is not None:
            self._stream_channel.stop()
        self._stream_generation += 1
        self._stream_stop = None
        self._stream_thread = None
        return thread

    def _start_stream_locked(self, path, start_position):
        stop_event = threading.Event()
        generation = self._stream_generation
        thread = threading.Thread(
            target=self._stream_audio,
            args=(Path(path), start_position, generation, stop_event),
            name="gesture-audio-stream",
            daemon=True,
        )
        self._stream_stop = stop_event
        self._stream_thread = thread
        self._stream_threads[generation] = {"path": Path(path), "thread": thread}
        thread.start()

    def _stream_audio(self, path, start_position, generation, stop_event):
        stream = miniaudio.stream_file(
            str(path),
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=self._stream_channels,
            sample_rate=self._stream_rate,
            frames_to_read=EQUALIZER_CHUNK_FRAMES,
            seek_frame=int(start_position * self._stream_rate),
        )
        equalizer = RealtimeEqualizer()
        try:
            for samples in stream:
                if stop_event.is_set():
                    break
                pcm = np.asarray(samples, dtype=np.int16).reshape((-1, self._stream_channels))
                if not pcm.shape[0]:
                    continue
                with self._lock:
                    if generation != self._stream_generation or stop_event.is_set():
                        break
                    gains = dict(self._equalizer_gains)
                sound = pygame.mixer.Sound(
                    buffer=equalizer.process(pcm, gains, self._stream_rate)
                )
                while not stop_event.is_set():
                    with self._lock:
                        if generation != self._stream_generation or stop_event.is_set():
                            break
                        if not self._is_playing:
                            wait_for_audio = True
                        elif self._stream_channel.get_queue() is not None:
                            wait_for_audio = True
                        else:
                            wait_for_audio = False
                            if self._stream_channel.get_sound() is None:
                                self._stream_channel.play(sound)
                            else:
                                self._stream_channel.queue(sound)
                            self._stream_channel.set_volume(self._volume)
                    if not wait_for_audio:
                        break
                    stop_event.wait(0.005)
        except (
            OSError,
            RuntimeError,
            ValueError,
            pygame.error,
            miniaudio.MiniaudioError,
        ) as error:
            with self._lock:
                if generation == self._stream_generation and not stop_event.is_set():
                    self._is_playing = False
                    self._play_started_at = None
                    self._playback_error = "Audio stream failed: " + str(error)
        finally:
            try:
                stream.close()
            finally:
                with self._lock:
                    self._stream_threads.pop(generation, None)
                    if self._stream_thread is threading.current_thread():
                        self._stream_thread = None

    def _current_position_locked(self):
        if not self._is_playing or self._play_started_at is None:
            return self._position_seconds
        position = self._position_seconds + (time.monotonic() - self._play_started_at)
        duration = self._current_song_locked()["duration"]
        return min(position, duration) if duration else position

    def _current_song_locked(self):
        if self._current_song_index is None:
            return None
        return self._songs[self._current_song_index]

    def songs(self):
        with self._lock:
            return [
                {"name": song["name"], "duration": song["duration"]}
                for song in self._songs
            ]

    def status(self):
        with self._lock:
            position = self._current_position_locked()
            if self._is_playing:
                song = self._current_song_locked()
                if song and song["duration"] and position >= song["duration"]:
                    self._is_playing = False
                    self._play_started_at = None
                    self._position_seconds = song["duration"]
            song = self._current_song_locked()
            return {
                "backend": True,
                "camera": {
                    "connected": self._camera_connected,
                    "running": self._camera_thread is not None
                    and self._camera_thread.is_alive(),
                    "camera_id": self._camera_id,
                    "state": (
                        "error" if self._camera_error else
                        "connected" if self._camera_connected else
                        "starting" if self._camera_thread is not None
                        and self._camera_thread.is_alive() else "stopped"
                    ),
                    "error": self._camera_error,
                    "preview_enabled": self._preview_enabled,
                    "hand_detected": self._hand_detected,
                    "gesture": self._detected_gesture,
                    "stable_gesture": self._stable_gesture,
                    "gesture_count": self._gesture_count,
                    "gestures_enabled": self._gestures_enabled,
                    "gesture_error": self._gesture_error,
                },
                "playback": {
                    "playing": self._is_playing,
                    "current_song": song["name"] if song else None,
                    "track_index": self._current_song_index,
                    "track_count": len(self._songs),
                    "duration": song["duration"] if song else 0,
                    "position": position,
                    "volume": self._volume,
                    "error": self._audio_error or self._playback_error,
                },
                "equalizer": {
                    "available": self._equalizer_available,
                    "error": self._equalizer_error,
                    "gains": dict(self._equalizer_gains),
                    "preset": next(
                        (
                            name for name, gains in EQUALIZER_PRESETS.items()
                            if gains == self._equalizer_gains
                        ),
                        "Custom",
                    ),
                    "presets": list(EQUALIZER_PRESETS),
                },
            }

    def start_camera(self):
        with self._camera_lifecycle_lock:
            if self._camera_thread is not None and self._camera_thread.is_alive():
                return
            with self._lock:
                self._camera_error = None
                self._gesture_error = None
            self._camera_stop.clear()
            self._camera_thread = threading.Thread(
                target=self._camera_loop,
                name="gesture-camera",
                daemon=True,
            )
            self._camera_thread.start()

    def stop_camera(self):
        with self._camera_lifecycle_lock:
            thread = self._camera_thread
            if thread is None:
                with self._lock:
                    self._camera_connected = False
                return
            self._camera_stop.set()
            with self._lock:
                capture = self._capture
            if capture is not None:
                capture.release()
            if thread is not threading.current_thread():
                thread.join(timeout=10)
            if thread.is_alive():
                raise RuntimeError("Camera worker did not stop; refusing to start another camera.")
            with self._lock:
                self._camera_thread = None
                self._camera_connected = False
                self._frame = None
                self._hand_detected = False
                self._detected_gesture = None
                self._stable_gesture = None
                self._gesture_count = 0

    def set_camera_id(self, camera_id):
        with self._lock:
            should_restart = self._camera_thread is not None
            changed = self._camera_id != camera_id
        if not changed:
            return
        if should_restart:
            self.stop_camera()
        with self._lock:
            self._camera_id = camera_id
        if should_restart:
            self.start_camera()

    def discover_cameras(self):
        with self._camera_lifecycle_lock:
            was_running = self._camera_thread is not None and self._camera_thread.is_alive()
            if was_running:
                self.stop_camera()

            cameras = []
            try:
                for camera_id in range(CAMERA_INDEX_LIMIT + 1):
                    capture = None
                    try:
                        capture, _ = self._open_camera(camera_id)
                        cameras.append({"id": camera_id, "name": "Camera " + str(camera_id + 1)})
                    except RuntimeError:
                        pass
                    finally:
                        if capture is not None:
                            capture.release()
                with self._lock:
                    self._available_cameras = cameras
                    if self._camera_id is None and cameras:
                        self._camera_id = cameras[0]["id"]
                return cameras
            finally:
                if was_running:
                    self.start_camera()

    def configure(self, gestures_enabled=None, preview_enabled=None):
        with self._lock:
            if gestures_enabled is not None:
                self._gestures_enabled = gestures_enabled
                if not gestures_enabled:
                    self._detected_gesture = None
                    self._stable_gesture = None
                    self._gesture_count = 0
            if preview_enabled is not None:
                self._preview_enabled = preview_enabled
                if not preview_enabled:
                    self._frame = None

    def latest_frame(self):
        with self._lock:
            return self._frame, self._frame_version

    def _load_detector(self):
        if not MODEL_PATH.is_file():
            raise FileNotFoundError("MediaPipe model not found: " + str(MODEL_PATH))
        options = vision.HandLandmarkerOptions(
            base_options=python.BaseOptions(model_asset_path=str(MODEL_PATH)),
            num_hands=1,
        )
        return vision.HandLandmarker.create_from_options(options)

    @staticmethod
    def _camera_backends():
        if sys.platform == "win32":
            return (
                (cv2.CAP_DSHOW, "DirectShow"),
                (cv2.CAP_MSMF, "Media Foundation"),
                (cv2.CAP_ANY, "automatic"),
            )
        return ((cv2.CAP_ANY, "automatic"),)

    @staticmethod
    def _release_capture(capture):
        if capture is not None:
            try:
                capture.release()
            except cv2.error:
                pass

    def _open_camera(self, camera_id, register_capture=False):
        opened_without_frames = False
        failures = []
        for backend, backend_name in self._camera_backends():
            if register_capture and self._camera_stop.is_set():
                raise RuntimeError("Camera start was cancelled.")
            capture = None
            try:
                capture = cv2.VideoCapture(camera_id, backend)
                if register_capture:
                    with self._lock:
                        self._capture = capture
                if not capture.isOpened():
                    failures.append(backend_name + " could not open the device")
                    self._release_capture(capture)
                    if register_capture:
                        with self._lock:
                            if self._capture is capture:
                                self._capture = None
                    continue
                capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                success, frame = capture.read()
                if register_capture and self._camera_stop.is_set():
                    self._release_capture(capture)
                    with self._lock:
                        if self._capture is capture:
                            self._capture = None
                    raise RuntimeError("Camera start was cancelled.")
                if success and frame is not None and frame.size:
                    return capture, frame
                opened_without_frames = True
                failures.append(backend_name + " opened but did not return a frame")
            except (cv2.error, OSError) as error:
                failures.append(str(error))
            self._release_capture(capture)
            if register_capture:
                with self._lock:
                    if self._capture is capture:
                        self._capture = None

        message = "Selected camera " + str(camera_id) + " is unavailable."
        details = " ".join(failures).casefold()
        if any(term in details for term in ("permission", "access denied", "denied")):
            message = "Camera permission was denied. Allow camera access for this app in Windows privacy settings."
        elif any(term in details for term in ("in use", "busy", "resource busy")):
            message = "Camera is already in use by another application. Close that app and retry."
        elif opened_without_frames:
            message = "Camera opened but no frames could be captured. Check its connection and privacy permissions."
        elif failures:
            message += " It may be disconnected, permission-restricted, or in use by another application."
        raise RuntimeError(message)

    def _camera_loop(self):
        capture = None
        first_frame = None
        with self._lock:
            detector = self._detector
        try:
            if detector is None:
                try:
                    detector = self._load_detector()
                    with self._lock:
                        self._detector = detector
                except (OSError, RuntimeError, ValueError) as error:
                    with self._lock:
                        self._gesture_error = str(error)
            with self._lock:
                camera_id = self._camera_id
            if camera_id is None:
                camera_errors = []
                for candidate_id in range(CAMERA_INDEX_LIMIT + 1):
                    if self._camera_stop.is_set():
                        return
                    try:
                        capture, first_frame = self._open_camera(
                            candidate_id, register_capture=True
                        )
                        camera_id = candidate_id
                        with self._lock:
                            self._camera_id = camera_id
                        break
                    except RuntimeError as error:
                        camera_errors.append(str(error))
                if capture is None:
                    error_details = " ".join(camera_errors).casefold()
                    if "permission was denied" in error_details:
                        raise RuntimeError(
                            "Camera permission was denied. Allow camera access for this app in Windows privacy settings."
                        )
                    if "already in use" in error_details:
                        raise RuntimeError(
                            "Camera is already in use by another application. Close that app and retry."
                        )
                    raise RuntimeError(
                        "No camera was detected. Connect a camera and check its privacy permissions."
                    )
            else:
                capture, first_frame = self._open_camera(
                    camera_id, register_capture=True
                )
            with self._lock:
                self._capture = capture
                self._camera_connected = True
                self._camera_error = None

            while not self._camera_stop.is_set():
                if first_frame is not None:
                    frame = first_frame
                    first_frame = None
                else:
                    success, frame = capture.read()
                    if not success or frame is None or not frame.size:
                        raise RuntimeError("Camera connected but stopped returning frames.")
                frame = cv2.flip(frame, 1)
                if detector is not None:
                    try:
                        self._process_frame(frame, detector)
                    except (RuntimeError, ValueError, OSError) as error:
                        with self._lock:
                            self._gesture_error = "Gesture detection unavailable: " + str(error)
                            self._hand_detected = False
                            self._detected_gesture = None
                        detector = None
                with self._lock:
                    preview_enabled = self._preview_enabled
                if preview_enabled:
                    resized = cv2.resize(frame, (640, 480))
                    encoded, jpeg = cv2.imencode(
                        ".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 65]
                    )
                    if not encoded:
                        raise RuntimeError("Camera frame could not be JPEG-encoded.")
                    with self._lock:
                        self._frame = jpeg.tobytes()
                        self._frame_version += 1
        except (cv2.error, RuntimeError, OSError, ValueError) as error:
            if not self._camera_stop.is_set():
                with self._lock:
                    self._camera_error = str(error)
        finally:
            self._release_capture(capture)
            with self._lock:
                if self._capture is capture:
                    self._capture = None
                self._camera_connected = False
                self._frame = None
                self._hand_detected = False
                self._detected_gesture = None

    def _process_frame(self, frame, detector):
        image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image)
        results = detector.detect(mp_image)
        gesture = None
        hand_detected = bool(results.hand_landmarks)
        if hand_detected:
            landmarks = results.hand_landmarks[0]
            thumb_up = landmarks[4].x - landmarks[3].x + 0.04
            index_up = landmarks[8].y < landmarks[6].y - 0.03
            middle_up = landmarks[12].y < landmarks[10].y - 0.03
            ring_up = landmarks[16].y < landmarks[14].y - 0.03
            pinky_up = landmarks[20].y < landmarks[18].y - 0.03

            if thumb_up and not index_up and not middle_up and not ring_up and not pinky_up:
                if abs(landmarks[4].y - landmarks[8].y) > 0.1:
                    gesture = "thumbs_up"
            elif index_up and not middle_up:
                gesture = "next"
            elif index_up and middle_up:
                gesture = "previous"

        now = time.monotonic()
        action = None
        with self._lock:
            enabled = self._gestures_enabled
            self._hand_detected = hand_detected
            self._detected_gesture = gesture if enabled else None
            if not enabled:
                self._stable_gesture = None
                self._gesture_count = 0
                return
            if gesture == self._stable_gesture:
                self._gesture_count += 1
            else:
                self._stable_gesture = gesture
                self._gesture_count = 1
            if (
                self._gesture_count >= STABLE_FRAMES
                and gesture is not None
                and now - self._last_gesture_time > GESTURE_COOLDOWN
            ):
                action = gesture
        if action is not None:
            try:
                if action == "thumbs_up":
                    self.toggle_playback()
                elif action == "next":
                    self.next_song()
                elif action == "previous":
                    self.previous_song()
                with self._lock:
                    self._last_gesture_time = now
            except (RuntimeError, ValueError) as error:
                with self._lock:
                    self._gesture_error = str(error)

    def shutdown(self):
        try:
            self.stop_camera()
        finally:
            with self._playback_lifecycle_lock:
                with self._lock:
                    camera_running = (
                        self._camera_thread is not None
                        and self._camera_thread.is_alive()
                    )
                    if self._detector is not None and not camera_running:
                        self._detector.close()
                        self._detector = None
                    if self._equalizer_available:
                        self._cancel_stream_locked()
                        threads = [
                            stream["thread"]
                            for stream in self._stream_threads.values()
                        ]
                    else:
                        threads = []
                    self._is_playing = False
                    self._play_started_at = None
                for thread in threads:
                    if thread is not threading.current_thread():
                        thread.join(timeout=10)
                    if thread.is_alive():
                        raise RuntimeError(
                            "Audio playback worker did not stop; refusing to close the mixer."
                        )
                if pygame.mixer.get_init():
                    pygame.mixer.music.stop()
                    pygame.mixer.quit()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000)
