import asyncio
from contextlib import asynccontextmanager
from hashlib import sha256
from io import BytesIO
import re
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mutagen import MutagenError
from mutagen.mp3 import MP3
from pydantic import BaseModel, Field

from GestureController import GestureMusicController, SONGS_DIR


controller = GestureMusicController()
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_REQUEST_BYTES = 100 * 1024 * 1024
MAX_UPLOAD_FILES = 20
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


@asynccontextmanager
async def lifespan(_app):
    yield
    controller.shutdown()


app = FastAPI(title="WavyBeats API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def limit_song_upload_request(request: Request, call_next):
    if request.url.path == "/api/songs/upload" and request.method == "POST":
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                body_size = int(content_length)
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header."})
            if body_size > MAX_REQUEST_BYTES + 1024 * 1024:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "The total upload exceeds the 100 MB request limit."},
                )
    return await call_next(request)


class PlayRequest(BaseModel):
    song: str | None = None


class VolumeRequest(BaseModel):
    volume: float = Field(ge=0, le=1)


class CameraRequest(BaseModel):
    camera_id: int = Field(ge=0, le=10)


class SettingsRequest(BaseModel):
    gestures_enabled: bool | None = None
    preview_enabled: bool | None = None


class EqualizerRequest(BaseModel):
    preset: str | None = None
    gains: dict[str, float] | None = None


def run_controller_action(action):
    try:
        action()
        return controller.status()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.get("/api/status")
def get_status():
    return controller.status()


@app.get("/api/songs")
def get_songs():
    return {"songs": controller.songs()}


@app.delete("/api/songs")
def delete_song(request: PlayRequest):
    try:
        songs = controller.remove_song(request.song)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {
        "songs": songs,
        "track_count": len(songs),
        "status": controller.status(),
    }


def safe_song_filename(filename):
    base_name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    base_name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", base_name).strip(" .")
    if not base_name or Path(base_name).suffix.lower() != ".mp3":
        raise ValueError("Only files with an .mp3 extension are accepted.")
    stem = Path(base_name).stem.strip(" .")
    if not stem:
        raise ValueError("The uploaded filename must include a song name.")
    if stem.upper() in WINDOWS_RESERVED_NAMES:
        stem = "_" + stem
    return stem + ".mp3"


def existing_song_hashes():
    if not SONGS_DIR.exists():
        return {}
    hashes = {}
    for path in SONGS_DIR.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp3":
            digest = sha256()
            with path.open("rb") as song_file:
                for chunk in iter(lambda: song_file.read(1024 * 1024), b""):
                    digest.update(chunk)
            hashes[digest.hexdigest()] = path.name
    return hashes


def unique_song_path(filename):
    SONGS_DIR.mkdir(parents=True, exist_ok=True)
    root = SONGS_DIR.resolve()
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 0
    while True:
        candidate_name = filename if counter == 0 else f"{stem} ({counter}){suffix}"
        candidate = SONGS_DIR / candidate_name
        if candidate.parent.resolve() != root:
            raise ValueError("Invalid song filename.")
        try:
            return candidate, candidate.open("xb")
        except FileExistsError:
            counter += 1


@app.post("/api/songs/upload")
async def upload_songs(files: list[UploadFile] = File(...)):
    if len(files) > MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=413,
            detail=f"A maximum of {MAX_UPLOAD_FILES} files can be uploaded at once.",
        )

    uploaded = []
    duplicates = []
    failed = []
    total_bytes = 0
    known_hashes = existing_song_hashes()
    request_hashes = {}
    for upload in files:
        original_name = upload.filename or ""
        try:
            filename = safe_song_filename(original_name)
            content = await upload.read(MAX_UPLOAD_BYTES + 1)
            total_bytes += len(content)
            if len(content) > MAX_UPLOAD_BYTES:
                raise ValueError("File exceeds the 50 MB size limit.")
            if total_bytes > MAX_REQUEST_BYTES:
                raise ValueError("The total upload exceeds the 100 MB request limit.")
            if not content:
                raise ValueError("The uploaded file is empty.")
            try:
                audio = MP3(BytesIO(content))
            except (MutagenError, OSError, ValueError, TypeError) as error:
                raise ValueError("The file does not contain valid MP3 audio.") from error
            if not audio.info.length or audio.info.length <= 0:
                raise ValueError("The file does not contain playable MP3 audio.")

            content_hash = sha256(content).hexdigest()
            duplicate_name = known_hashes.get(content_hash) or request_hashes.get(content_hash)
            if duplicate_name:
                duplicates.append({"name": original_name, "existing_name": duplicate_name})
                continue

            candidate, destination = unique_song_path(filename)
            try:
                with destination:
                    destination.write(content)
            except OSError:
                candidate.unlink(missing_ok=True)
                raise
            request_hashes[content_hash] = candidate.name
            uploaded.append({"name": candidate.name})
        except (OSError, ValueError) as error:
            failed.append({"name": original_name, "error": str(error)})
        finally:
            await upload.close()

    songs = controller.refresh_songs() if uploaded else controller.songs()
    return {
        "uploaded": uploaded,
        "duplicates": duplicates,
        "failed": failed,
        "songs": songs,
        "track_count": len(songs),
    }


@app.post("/api/play")
def play(request: PlayRequest):
    return run_controller_action(lambda: controller.play(request.song))


@app.post("/api/pause")
def pause():
    return run_controller_action(controller.pause)


@app.post("/api/next")
def next_track():
    return run_controller_action(controller.next_song)


@app.post("/api/previous")
def previous_track():
    return run_controller_action(controller.previous_song)


@app.post("/api/volume")
def set_volume(request: VolumeRequest):
    return run_controller_action(lambda: controller.set_volume(request.volume))


@app.post("/api/equalizer")
def set_equalizer(request: EqualizerRequest):
    if (request.preset is None) == (request.gains is None):
        raise HTTPException(
            status_code=400,
            detail="Provide either a preset name or all five band gains.",
        )
    if request.preset is not None:
        return run_controller_action(
            lambda: controller.set_equalizer_preset(request.preset)
        )
    return run_controller_action(lambda: controller.set_equalizer(request.gains))


@app.post("/api/camera/start")
def start_camera():
    return run_controller_action(controller.start_camera)


@app.post("/api/camera/stop")
def stop_camera():
    return run_controller_action(controller.stop_camera)


@app.post("/api/camera/select")
def select_camera(request: CameraRequest):
    return run_controller_action(lambda: controller.set_camera_id(request.camera_id))


@app.get("/api/cameras")
def get_cameras():
    try:
        return {"cameras": controller.discover_cameras()}
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/api/camera/retry")
def retry_camera():
    def retry():
        controller.stop_camera()
        controller.start_camera()

    return run_controller_action(retry)


@app.post("/api/settings")
def update_settings(request: SettingsRequest):
    controller.configure(
        gestures_enabled=request.gestures_enabled,
        preview_enabled=request.preview_enabled,
    )
    return controller.status()


@app.websocket("/api/ws")
async def realtime_updates(websocket: WebSocket):
    await websocket.accept()
    last_frame_version = -1
    last_status_at = 0.0
    try:
        while True:
            now = asyncio.get_running_loop().time()
            if now - last_status_at >= 0.5:
                await websocket.send_json(controller.status())
                last_status_at = now
            frame, frame_version = controller.latest_frame()
            if frame is not None and frame_version != last_frame_version:
                await websocket.send_bytes(frame)
                last_frame_version = frame_version
            await asyncio.sleep(0.08)
    except WebSocketDisconnect:
        return
