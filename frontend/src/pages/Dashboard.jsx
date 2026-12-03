import {
  ArrowUpRight,
  Camera,
  CircleHelp,
  Hand,
  Music2,
  Pause,
  Play,
  Radio,
  SkipBack,
  SkipForward,
  Sparkles,
  Volume2,
} from "lucide-react";
import CameraPreview from "../components/CameraPreview.jsx";

function formatTime(seconds = 0) {
  const safe = Math.max(0, Math.floor(Number(seconds) || 0));
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`;
}

function CoverArt({ large = false }) {
  return <div className={`cover-art ${large ? "cover-art-large" : ""}`}><div className="cover-orbit" /><Music2 size={large ? 36 : 20} strokeWidth={1.5} /></div>;
}

export default function Dashboard({ status, songs, connection, onAction, onNavigate }) {
  const playback = status?.playback;
  const camera = status?.camera;
  const progress = playback?.duration ? Math.min(playback.position / playback.duration * 100, 100) : 0;
  const cameraStatus = connection !== "online"
    ? "Backend disconnected"
    : camera?.state === "error"
      ? "Camera error"
      : camera?.connected
        ? "Connected"
        : camera?.running
          ? "Starting"
          : "Stopped";

  return (
    <div className="page-content dashboard-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">WAVYBEATS</span>
          <h1>Good music.<br /><span>No buttons required.</span></h1>
          <p>Control the Music. Feel the Motion.</p>
        </div>
        <div className="heading-stamp"><span className="stamp-dot" /> LOCAL & PRIVATE</div>
      </div>

      <section className="dashboard-grid">
        <article className="panel now-playing-panel">
          <div className="panel-heading">
            <div><span className="eyebrow">ON THE DECKS</span><h2>Now playing</h2></div>
            <span className={`live-badge ${playback?.playing ? "live" : ""}`}><span />{playback?.playing ? "LIVE" : "READY"}</span>
          </div>
          <div className="track-feature">
            <CoverArt large />
            <div className="track-copy">
              <span className="track-kicker">CURRENT TRACK</span>
              <h3 title={playback?.current_song || ""}>{playback?.current_song || "Choose a track"}</h3>
              <p>{playback?.playing ? "A little rhythm goes a long way." : "Your next favorite is one gesture away."}</p>
              <div className="track-index">TRACK <strong>{playback?.track_index == null ? "—" : String(playback.track_index + 1).padStart(2, "0")}</strong><i />{String(playback?.track_count ?? songs.length).padStart(2, "0")} IN LIBRARY</div>
            </div>
          </div>
          <div className="dashboard-timeline">
            <div className="progress-track"><div className="progress-fill" style={{ width: `${progress}%` }} /></div>
            <div className="timeline-labels"><span>{formatTime(playback?.position)}</span><span>{formatTime(playback?.duration)}</span></div>
          </div>
          <div className="feature-controls">
            <button className="icon-button secondary" aria-label="Previous track" onClick={() => onAction("/api/previous")}><SkipBack size={19} /></button>
            <button className="feature-play" aria-label={playback?.playing ? "Pause" : "Play"} onClick={() => onAction(playback?.playing ? "/api/pause" : "/api/play")}>
              {playback?.playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}
            </button>
            <button className="icon-button secondary" aria-label="Next track" onClick={() => onAction("/api/next")}><SkipForward size={19} /></button>
            <div className="feature-volume"><Volume2 size={16} /><span>Volume</span><strong>{Math.round((playback?.volume ?? 0.7) * 100)}%</strong></div>
          </div>
        </article>

        <article className="panel camera-panel">
          <div className="panel-heading">
            <div><span className="eyebrow">GESTURE STUDIO</span><h2>Camera</h2></div>
            <span className={`camera-state ${camera?.connected ? "connected" : ""}`}><span />{cameraStatus}</span>
          </div>
          <CameraPreview camera={camera} connection={connection} />
          <div className="camera-controls">
            <div className="detection-state"><Hand size={17} /><span>{connection !== "online" ? "Backend unavailable" : camera?.gesture_error ? "Gesture detection unavailable" : camera?.hand_detected ? "Hand detected" : camera?.connected ? "No hand detected" : "Hand detection off"}</span></div>
            <div className="camera-actions">
              {camera?.error && <button className="button button-quiet" disabled={connection !== "online"} onClick={() => onAction("/api/camera/retry")}><CircleHelp size={15} /> Retry</button>}
              <button className={`button ${camera?.running ? "button-quiet" : "button-accent"}`} disabled={connection !== "online"} onClick={() => onAction(camera?.running ? "/api/camera/stop" : "/api/camera/start")}>
                {camera?.running ? <><Pause size={15} /> Stop camera</> : <><Camera size={15} /> Start camera</>}
              </button>
            </div>
          </div>
          <div className="camera-selection">Selected: {camera?.camera_id == null ? "No camera selected" : `Camera ${camera.camera_id + 1}`}</div>
          {camera?.gesture_error && <div className="camera-warning"><CircleHelp size={14} />{camera.gesture_error}</div>}
        </article>

        <article className="panel gesture-card">
          <div className="mini-card-icon"><Sparkles size={18} /></div>
          <div className="mini-card-copy"><span className="eyebrow">GESTURE DETECTED</span><strong>{camera?.gesture ? camera.gesture.replace("_", " ") : "Waiting for a gesture"}</strong><span>{camera?.stable_gesture ? "Gesture is being recognized" : "Hold a gesture steady to activate"}</span></div>
          <div className={`gesture-indicator ${camera?.gesture ? "active" : ""}`}><span /></div>
        </article>

        <article className="panel library-card">
          <div className="mini-card-icon green"><Music2 size={18} /></div>
          <div className="mini-card-copy"><span className="eyebrow">YOUR LIBRARY</span><strong>{songs.length} {songs.length === 1 ? "track" : "tracks"} ready</strong><span>Discovered from your Songs folder</span></div>
          <button className="round-arrow" aria-label="Open music library" onClick={() => onNavigate("library")}><ArrowUpRight size={17} /></button>
        </article>
      </section>

      <section className="gesture-guide">
        <div className="guide-heading">
          <div><span className="eyebrow">A LITTLE HAND MAGIC</span><h2>Play it your way</h2></div>
          <button className="text-button" onClick={() => onNavigate("gestures")}>All gestures <ArrowUpRight size={15} /></button>
        </div>
        <div className="gesture-tiles">
          <div className="gesture-tile"><span className="gesture-emoji">👍</span><div><strong>Thumbs up</strong><span>Play or pause</span></div><Radio size={16} /></div>
          <div className="gesture-tile"><span className="gesture-emoji">☝️</span><div><strong>Index finger</strong><span>Next track</span></div><Radio size={16} /></div>
          <div className="gesture-tile"><span className="gesture-emoji">✌️</span><div><strong>Peace sign</strong><span>Previous track</span></div><Radio size={16} /></div>
        </div>
      </section>
    </div>
  );
}
