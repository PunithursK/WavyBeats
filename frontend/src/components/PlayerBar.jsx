import { Pause, Play, SkipBack, SkipForward, Volume2 } from "lucide-react";

function formatTime(seconds = 0) {
  const safe = Math.max(0, Math.floor(Number(seconds) || 0));
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`;
}

export default function PlayerBar({ playback, onAction, onVolume }) {
  const progress = playback?.duration
    ? Math.min((playback.position / playback.duration) * 100, 100)
    : 0;

  return (
    <footer className="player-bar">
      <div className="bar-track">
        <div className="bar-art"><span>♫</span></div>
        <div className="bar-song">
          <strong>{playback?.current_song || "Nothing playing"}</strong>
          <span>{playback?.playing ? "Now playing" : "Ready when you are"}</span>
        </div>
      </div>
      <div className="bar-controls">
        <div className="transport">
          <button className="icon-button secondary" aria-label="Previous track" onClick={() => onAction("/api/previous")}><SkipBack size={18} /></button>
          <button className="play-button" aria-label={playback?.playing ? "Pause" : "Play"} onClick={() => onAction(playback?.playing ? "/api/pause" : "/api/play")}>
            {playback?.playing ? <Pause size={17} fill="currentColor" /> : <Play size={17} fill="currentColor" />}
          </button>
          <button className="icon-button secondary" aria-label="Next track" onClick={() => onAction("/api/next")}><SkipForward size={18} /></button>
        </div>
        <div className="timeline">
          <span>{formatTime(playback?.position)}</span>
          <div className="progress-track" aria-label="Playback progress">
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
          <span>{formatTime(playback?.duration)}</span>
        </div>
      </div>
      <div className="bar-volume">
        <Volume2 size={17} />
        <input
          aria-label="Playback volume"
          type="range"
          min="0"
          max="1"
          step="0.01"
          value={playback?.volume ?? 0.7}
          onChange={(event) => onVolume(Number(event.target.value))}
        />
      </div>
    </footer>
  );
}
