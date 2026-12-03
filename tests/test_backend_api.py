import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from websockets.sync.client import connect


ROOT = Path(__file__).resolve().parents[1]


def make_test_mp3(frame_count=50):
    frame_header = bytes.fromhex("FF FB 90 64")
    frame_size = 417
    return (frame_header + bytes(frame_size - len(frame_header))) * frame_count


class BackendApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]
        cls.base_url = "http://127.0.0.1:" + str(cls.port)
        cls.songs_temp = tempfile.TemporaryDirectory(prefix="wavybeats-api-tests-")
        cls.songs_directory = Path(cls.songs_temp.name) / "Songs"
        cls.songs_directory.mkdir()
        test_audio = make_test_mp3()
        (cls.songs_directory / "test-song-one.mp3").write_bytes(test_audio)
        (cls.songs_directory / "test-song-two.mp3").write_bytes(test_audio)
        cls._start_server()

    @classmethod
    def _start_server(cls):
        environment = os.environ.copy()
        environment["SDL_AUDIODRIVER"] = "dummy"
        environment["WAVYBEATS_SONGS_DIR"] = str(cls.songs_directory)
        cls.server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(cls.port),
            ],
            cwd=ROOT,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(60):
            if cls.server.poll() is not None:
                raise RuntimeError("The FastAPI server exited during startup.")
            try:
                cls.request("GET", "/api/status")
                break
            except (OSError, URLError):
                time.sleep(0.25)
        else:
            cls.server.terminate()
            raise RuntimeError("The FastAPI server did not become ready.")

    @classmethod
    def _stop_server(cls):
        if cls.server.poll() is None:
            cls.server.terminate()
            try:
                cls.server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.server.kill()
                cls.server.wait(timeout=5)

    @classmethod
    def tearDownClass(cls):
        cls._stop_server()
        cls.songs_temp.cleanup()

    @classmethod
    def request(cls, method, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            cls.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urlopen(request, timeout=20) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    @classmethod
    def upload(cls, files):
        boundary = "gesture-music-upload-boundary"
        body = bytearray()
        for filename, content in files:
            body.extend(("--" + boundary + "\r\n").encode("ascii"))
            body.extend(
                (
                    'Content-Disposition: form-data; name="files"; '
                    f'filename="{filename}"\r\n'
                    "Content-Type: audio/mpeg\r\n\r\n"
                ).encode("utf-8")
            )
            body.extend(content)
            body.extend(b"\r\n")
        body.extend(("--" + boundary + "--\r\n").encode("ascii"))
        request = Request(
            cls.base_url + "/api/songs/upload",
            data=bytes(body),
            headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
            method="POST",
        )
        try:
            with urlopen(request, timeout=20) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def test_automatic_playback_is_idle_on_launch_and_restart(self):
        for startup in ("fresh launch", "application restart"):
            with self.subTest(startup=startup):
                code, library = self.request("GET", "/api/songs")
                self.assertEqual(code, 200)
                self.assertTrue(library["songs"])

                code, result = self.request("GET", "/api/status")
                self.assertEqual(code, 200)
                self.assertFalse(result["playback"]["playing"])
                self.assertEqual(
                    result["playback"]["current_song"],
                    library["songs"][0]["name"],
                )

            if startup == "fresh launch":
                self._stop_server()
                self._start_server()

    def test_local_controls_songs_settings_camera_and_websocket(self):
        code, result = self.request("GET", "/api/songs")
        self.assertEqual(code, 200)
        self.assertEqual(len(result["songs"]), 2)

        code, result = self.request("GET", "/api/status")
        self.assertEqual(code, 200)
        self.assertEqual(result["playback"]["track_count"], 2)

        for method, path, payload in (
            ("POST", "/api/pause", {}),
            ("POST", "/api/play", {}),
            ("POST", "/api/volume", {"volume": 0.42}),
            ("POST", "/api/next", {}),
            ("POST", "/api/previous", {}),
        ):
            with self.subTest(path=path):
                self.assertEqual(self.request(method, path, payload)[0], 200)

        self.assertEqual(
            self.request("POST", "/api/play", {"song": "missing.mp3"})[0],
            400,
        )
        self.assertEqual(
            self.request(
                "POST",
                "/api/settings",
                {"gestures_enabled": False, "preview_enabled": False},
            )[0],
            200,
        )
        self.assertEqual(self.request("POST", "/api/camera/start", {})[0], 200)
        time.sleep(0.5)
        code, result = self.request("POST", "/api/camera/stop", {})
        self.assertEqual(code, 200)
        self.assertFalse(result["camera"]["running"])

        websocket_url = "ws://127.0.0.1:" + str(self.port) + "/api/ws"
        with connect(websocket_url, open_timeout=5) as websocket:
            message = json.loads(websocket.recv(timeout=5))
            self.assertTrue(message["backend"])

    def test_song_upload_validates_mp3_and_skips_existing_audio(self):
        existing_audio = (self.songs_directory / "test-song-one.mp3").read_bytes()
        title_one = b"api-upload-test-one".ljust(30, b"\0")
        title_two = b"api-upload-test-two".ljust(30, b"\0")
        title_three = b"api-upload-test-three".ljust(30, b"\0")
        id3v1_one = b"TAG" + title_one + b"\0" * 94 + b"\xff"
        id3v1_two = b"TAG" + title_two + b"\0" * 94 + b"\xff"
        id3v1_three = b"TAG" + title_three + b"\0" * 94 + b"\xff"
        before_status = self.request("GET", "/api/status")[1]
        code, result = self.upload(
            [
                ("api-upload-test.mp3", existing_audio + id3v1_one),
                ("api-upload-test.mp3", existing_audio + id3v1_two),
                ("another-name.mp3", existing_audio + id3v1_two),
                ("..\\..\\api-upload-test-traversal.mp3", existing_audio + id3v1_three),
                ("invalid.mp3", b"not an mp3"),
                ("not-a-song.txt", b"not an mp3"),
            ]
        )
        self.assertEqual(code, 200)
        self.assertEqual(
            [song["name"] for song in result["uploaded"]],
            [
                "api-upload-test.mp3",
                "api-upload-test (1).mp3",
                "api-upload-test-traversal.mp3",
            ],
        )
        self.assertEqual(len(result["duplicates"]), 1)
        self.assertEqual(result["duplicates"][0]["existing_name"], "api-upload-test (1).mp3")
        self.assertEqual(len(result["failed"]), 2)
        self.assertEqual(result["track_count"], 5)
        after_status = self.request("GET", "/api/status")[1]
        self.assertEqual(after_status["playback"]["current_song"], before_status["playback"]["current_song"])

        code, result = self.request(
            "DELETE",
            "/api/songs",
            {"song": "api-upload-test.mp3"},
        )
        self.assertEqual(code, 200)
        self.assertEqual(result["track_count"], 4)
        self.assertNotIn("api-upload-test.mp3", [song["name"] for song in result["songs"]])
        self.assertFalse((self.songs_directory / "api-upload-test.mp3").exists())

    def test_equalizer_api_applies_processing_or_reports_unsupported(self):
        status_code, status = self.request("GET", "/api/status")
        self.assertEqual(status_code, 200)
        code, result = self.request(
            "POST",
            "/api/equalizer",
            {"preset": "Bass Boost"},
        )
        if status["equalizer"]["available"]:
            self.assertEqual(code, 200)
            self.assertEqual(result["equalizer"]["preset"], "Bass Boost")
            self.assertEqual(
                self.request("POST", "/api/equalizer", {"preset": "Normal"})[0],
                200,
            )
        else:
            self.assertEqual(code, 503)
            self.assertIn("unavailable", result["detail"].lower())

if __name__ == "__main__":
    unittest.main()
