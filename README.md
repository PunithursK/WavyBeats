# WavyBeats

**Control the Music. Feel the Motion.**

A local music player controlled by hand gestures. The WavyBeats React desktop-style interface talks to a Python FastAPI service; OpenCV, MediaPipe, and Pygame remain responsible for camera capture, gesture recognition, and audio playback. Camera and music data stay on your computer.

## Screenshots

| Dashboard | Music library |
| --- | --- |
| Screenshot placeholder | Screenshot placeholder |

## Features

- Discover and play MP3 files in `Songs/`.
- Use the existing MediaPipe model and gesture mappings:
  - Thumbs up — play / pause.
  - Index finger only — next track.
  - Index and middle fingers — previous track.
- Keep the original gesture thresholds, five-frame stability check, and three-second cooldown.
- Control playback, volume, camera, preview, and gesture detection from the React interface.
- Upload and safely remove MP3 tracks from the Music Library.
- Save Favorites in browser local storage and use them from the dedicated Favorites section.
- Adjust five real-time audio bands with equalizer presets and a reset control.
- Receive playback, gesture, and compressed camera-frame updates over a local WebSocket.

## Project structure

```text
WavyBeats/
├── backend/main.py             # FastAPI HTTP and WebSocket API
├── frontend/                   # React + Vite application
│   └── src/
├── tests/                      # Python unit and API integration tests
├── Songs/.gitkeep              # Empty local music-library directory
├── GestureController.py        # Audio, camera, and gesture controller
├── hand_landmarker.task        # MediaPipe hand-landmark model asset
├── package.json                # Root npm workspace and start command
├── package-lock.json           # Root workspace dependency lockfile
└── requirements.txt            # Python backend dependencies
```

`npm install` from the repository root installs the frontend workspace and startup dependencies. The root `package-lock.json` is the single npm lockfile.

## Requirements

- Python 3.10 through 3.13.
- Node.js 18 or later and npm.
- A webcam for gesture control.
- An audio output device for music playback.

The MediaPipe model is included at the project root as `hand_landmarker.task`. No sample or music files are bundled. WavyBeats creates the local `Songs/` folder automatically when it starts.

## Install

Install Python 3.10–3.13, Node.js 18 or later, and npm. From the project root in PowerShell, create the Python environment and install the backend and frontend dependencies once. The example uses Python 3.13; substitute your installed supported version in the `py -3.13` command if needed:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
npm install
```

The root npm workspace installs the React/Vite dependencies and `concurrently`. The Python `python-multipart` dependency enables MP3 upload requests. The Python environment is stored in `.venv` and is used by the root startup command. `miniaudio` decodes MP3 audio into PCM and `scipy` applies the equalizer filters before Pygame outputs audio; both are required for equalizer processing.

## Start the application

After installation, launch the backend and frontend together from the project root:

```powershell
npm start
```

The terminal labels backend and frontend output separately. If either process exits, `concurrently` reports its output and stops the other process; Ctrl+C also stops both.

Open the local address printed by Vite, normally `http://127.0.0.1:5173`.

## Add your music

1. Open **Music library** in the WavyBeats sidebar.
2. Select **Add Songs**, choose one or more MP3 files from your device, then select **Upload selected songs**.
3. Uploaded tracks appear in the library as soon as the upload completes. No restart is needed.

Uploads are stored locally in `Songs/`; WavyBeats does not bundle sample music or send your tracks to a remote service. The application currently accepts valid MP3 files (up to 50 MB each). Git ignores music files and all `Songs/` contents except the empty `.gitkeep`, so personal music is not included when publishing the project.

## Validate changes

Run the backend tests and build the frontend from the project root:

```powershell
python -m unittest discover -s tests -v
npm --workspace frontend run build
```

## MediaPipe model and licensing

The `hand_landmarker.task` file is the 7.8 MB MediaPipe Hand Landmarker float16 v1 model asset, available from [Google's model host](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) and documented in the [official Hand Landmarker guide](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker). The upstream [model card](https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full) identifies this asset and declares **Apache License 2.0**, citing the [Google model card](https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full/blob/main/Model%20Card%20Hand%20Tracking%20%28Lite_Full%29%20with%20Fairness%20Oct%202021.pdf). Preserve the upstream license notices and comply with the license when redistributing the model. The MediaPipe source repository also uses [Apache License 2.0](https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE).

The WavyBeats repository does not currently declare a project license. A `LICENSE` file is intentionally not included until the project owner confirms which license to use.

For direct backend-only development, the existing entry points remain available:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
# Or: .\.venv\Scripts\python.exe GestureController.py
```

## Local API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/status` | Playback, camera, gesture, and settings status |
| `GET` | `/api/songs` | Discover local MP3 files |
| `POST` | `/api/songs/upload` | Validate and add one or more MP3 files to `Songs/` |
| `DELETE` | `/api/songs` | Remove a named MP3 with `{"song":"filename.mp3"}` |
| `GET` | `/api/cameras` | Detect available camera devices |
| `POST` | `/api/play` | Play/resume, or play `{"song":"filename.mp3"}` |
| `POST` | `/api/pause` | Pause playback |
| `POST` | `/api/next` | Play the next track |
| `POST` | `/api/previous` | Play the previous track |
| `POST` | `/api/volume` | Set volume with `{"volume":0.0}` through `{"volume":1.0}` |
| `POST` | `/api/equalizer` | Apply a named preset or five frequency-band gains |
| `POST` | `/api/camera/start` | Start the single camera-processing worker |
| `POST` | `/api/camera/stop` | Stop the camera and release it |
| `POST` | `/api/camera/select` | Select a camera index with `{"camera_id":0}` |
| `POST` | `/api/camera/retry` | Safely stop and retry the selected camera |
| `POST` | `/api/settings` | Update `gestures_enabled` and/or `preview_enabled` |
| `WS` | `/api/ws` | Receive status JSON and compressed JPEG camera frames |

The API is bound to the loopback interface by default. Keep it local; it is not intended to be exposed to a network.

## Notes

- Camera processing runs on a dedicated Python thread, independently of the React interface. Windows tries DirectShow, Media Foundation, then OpenCV automatic backend selection. Each candidate must open and return a frame; failed capture handles are released before the next attempt.
- Open **Settings → Camera device → Detect** to scan device indices and choose a detected camera. The selection is retained for the current backend session. Selecting another camera safely restarts capture; **Retry** is available on the dashboard after a camera error.
- The camera preview is labelled live only while JPEG frames are arriving. Camera connection, startup, stopped, and error states are shown separately from backend connection status.
- The camera selector uses actual devices found through OpenCV probing, not placeholder indices. Scanning probes indices 0 through 10; unavailable devices are omitted.
- MP3 uploads are limited to 50 MB per file and 100 MB per request, validated as MP3 audio, and stored only in the project `Songs/` directory. Existing files are never overwritten; identical audio is skipped as a duplicate.
- To delete a song, use its trash button in the Music Library and confirm the prompt. If it is playing or paused, playback stops and releases the file before removal.
- Click a song's heart to add or remove it from Favorites. Favorites are saved in this browser's local storage; clearing browser storage clears the saved list.
- Open **Equalizer** to use Normal, Bass Boost, Treble Boost, Vocal, or Balanced, or adjust the 60 Hz, 230 Hz, 910 Hz, 3.6 kHz, and 14 kHz bands. Changes are processed on the backend and applied during playback. If the audio output format or processing dependencies are unsupported, the controls are disabled with the backend's reason rather than acting as cosmetic sliders.
- If the MediaPipe model is missing, camera preview can still run, and the gesture panel reports the model error.
- If an MP3 is invalid or audio is unavailable, the backend reports the playback error instead of silently substituting another track.
- If the backend is stopped, the interface shows a reconnecting state and retries its local WebSocket connection.
- No external account, remote API, or online service is required.

## Troubleshooting

- **No tracks appear:** upload MP3s from the Music Library with **+ Add Songs**, or check that existing tracks are in the root `Songs/` folder. Files must contain valid MP3 audio.
- **Camera not detected:** connect the webcam, open Settings and choose **Detect**, allow desktop-app camera access in Windows Privacy settings, then retry. Only detected devices are offered.
- **Camera permission denied:** enable camera access for desktop apps in Windows **Settings → Privacy & security → Camera** and restart the camera.
- **Camera already in use:** close video-call, recording, browser, or other camera applications, then use **Retry**.
- **Camera opens but no frames arrive:** reconnect the device, retry, and check Windows camera access. The status distinguishes this from the backend being disconnected.
- **Gesture detection unavailable:** confirm `hand_landmarker.task` is present in the project root. Preview can still operate without the model, but gesture control cannot.
- **Gestures are unreliable:** use good lighting, keep one hand visible, and hold each gesture steady.
- **Playback is unavailable:** check the system audio output and confirm the MP3 files are valid.
- **Equalizer is unavailable:** run `python -m pip install -r requirements.txt`, restart the backend, and check that the Pygame mixer is using signed 16-bit mono or stereo output.
