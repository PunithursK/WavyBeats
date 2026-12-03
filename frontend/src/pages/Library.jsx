import { Disc3, Heart, ListMusic, Music2, Play, Plus, Search, Sparkles, Trash2, Upload, X } from "lucide-react";
import { useMemo, useState } from "react";

function formatTime(seconds = 0) {
  const safe = Math.max(0, Math.floor(Number(seconds) || 0));
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`;
}

export default function Library({
  songs,
  playback,
  onAction,
  onUpload,
  onRemoveSong,
  favoriteNames = [],
  onToggleFavorite,
  favoritesOnly = false,
  onNavigate,
}) {
  const [query, setQuery] = useState("");
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [feedback, setFeedback] = useState(null);
  const [deletingSong, setDeletingSong] = useState("");
  const filteredSongs = useMemo(
    () => songs.filter((song) => song.name.toLowerCase().includes(query.trim().toLowerCase())),
    [songs, query],
  );

  const selectFiles = (event) => {
    const files = Array.from(event.target.files || []);
    if (!files.length) return;
    const seen = new Set();
    const hasInvalidFile = files.some((file) => !file.name.toLowerCase().endsWith(".mp3"));
    const validFiles = files.filter((file) => {
      if (!file.name.toLowerCase().endsWith(".mp3")) return false;
      const key = `${file.name}:${file.size}:${file.lastModified}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    setSelectedFiles(validFiles);
    setProgress(0);
    setFeedback(hasInvalidFile ? { type: "error", message: "Only MP3 files can be selected." } : null);
    event.target.value = "";
  };

  const startUpload = async () => {
    setUploading(true);
    setProgress(0);
    setFeedback(null);
    try {
      const result = await onUpload(selectedFiles, setProgress);
      const summary = [
        result.uploaded.length ? `Added ${result.uploaded.length} song${result.uploaded.length === 1 ? "" : "s"}` : "",
        result.duplicates.length ? `skipped ${result.duplicates.length} duplicate${result.duplicates.length === 1 ? "" : "s"}` : "",
        result.failed.length ? `${result.failed.length} failed` : "",
      ].filter(Boolean).join("; ");
      const details = result.failed.map((item) => `${item.name}: ${item.error}`).join(" ");
      setFeedback({
        type: result.failed.length ? "error" : "success",
        message: [summary || "No songs were added.", details].filter(Boolean).join(". "),
      });
      setSelectedFiles([]);
    } catch (uploadError) {
      setFeedback({ type: "error", message: uploadError.message });
    } finally {
      setUploading(false);
    }
  };

  const removeSong = async (song) => {
    if (!window.confirm(`Remove "${song.name}" from your library and delete its file?`)) return;
    setDeletingSong(song.name);
    setFeedback(null);
    try {
      await onRemoveSong(song.name);
      setFeedback({ type: "success", message: `${song.name} was removed from your library.` });
    } catch (removeError) {
      setFeedback({ type: "error", message: removeError.message });
    } finally {
      setDeletingSong("");
    }
  };

  return (
    <div className="page-content">
      <div className="page-heading compact-heading">
        <div><span className="eyebrow">{favoritesOnly ? "SAVED FOR LATER" : "THE GOOD STUFF"}</span><h1>{favoritesOnly ? "Your favorites" : "Your music library"}</h1><p>{favoritesOnly ? "The tracks you have saved close to heart." : "Every track is already here, on your device."}</p></div>
        <div className="library-heading-actions">
          {!favoritesOnly && <>
            <label className="button button-accent add-songs-button" htmlFor="song-upload"><Plus size={15} />Add Songs</label>
            <input id="song-upload" className="visually-hidden" type="file" accept=".mp3,audio/mpeg" multiple onChange={selectFiles} />
          </>}
          <div className="heading-art">{favoritesOnly ? <Heart size={32} strokeWidth={1.4} /> : <Disc3 size={34} strokeWidth={1.4} />}</div>
        </div>
      </div>

      <section className="panel library-page-panel">
        {!favoritesOnly && selectedFiles.length > 0 && (
          <div className="upload-selection">
            <div className="upload-selection-heading"><strong>{selectedFiles.length} MP3 file{selectedFiles.length === 1 ? "" : "s"} selected</strong><button className="text-button" disabled={uploading} onClick={() => setSelectedFiles([])}><X size={14} />Clear</button></div>
            <ul>{selectedFiles.map((file) => <li key={`${file.name}:${file.size}:${file.lastModified}`}>{file.name}</li>)}</ul>
            {uploading && <div className="upload-progress" role="progressbar" aria-valuenow={progress} aria-valuemin="0" aria-valuemax="100"><span style={{ width: `${progress}%` }} /></div>}
            <button className="button button-accent upload-button" disabled={uploading} onClick={startUpload}><Upload size={14} />{uploading ? `Uploading ${progress}%` : "Upload selected songs"}</button>
          </div>
        )}
        {feedback && <div className={`upload-feedback ${feedback.type}`} role="status">{feedback.message}</div>}
        <div className="library-toolbar">
          <div className="library-total"><div className="mini-card-icon green"><ListMusic size={18} /></div><div><strong>{songs.length} {favoritesOnly ? "favorites" : "tracks"}</strong><span>{favoritesOnly ? "Saved on this device" : "From your local Songs folder"}</span></div></div>
          <label className="search-box"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Find a track…" aria-label="Search tracks" /></label>
        </div>
        <div className="song-table-header"><span>#</span><span>TITLE</span><span>PLAY TIME</span><span /><span /><span /></div>
        {filteredSongs.length ? (
          <div className="song-list">
            {filteredSongs.map((song) => {
              const isCurrent = playback?.current_song === song.name;
              const isFavorite = favoriteNames.includes(song.name);
              return (
                <div className={`song-row ${isCurrent ? "current-song" : ""}`} key={song.name}>
                  <span className="song-number">{isCurrent && playback?.playing ? <span className="playing-bars"><i /><i /><i /></span> : <Music2 size={16} />}</span>
                  <div className="song-title"><span className="song-cover"><Music2 size={16} /></span><strong title={song.name}>{song.name}</strong>{isCurrent && <span className="now-tag">NOW PLAYING</span>}</div>
                  <span className="song-duration">{formatTime(song.duration)}</span>
                  <button className={`song-icon-button favorite-button ${isFavorite ? "is-favorite" : ""}`} aria-label={`${isFavorite ? "Remove" : "Add"} ${song.name} ${isFavorite ? "from" : "to"} favorites`} aria-pressed={isFavorite} onClick={() => onToggleFavorite(song.name)}><Heart size={17} fill={isFavorite ? "currentColor" : "none"} /></button>
                  <button className="song-icon-button remove-button" aria-label={`Remove ${song.name}`} disabled={deletingSong === song.name} onClick={() => removeSong(song)}><Trash2 size={16} /></button>
                  <button className="song-play" aria-label={`Play ${song.name}`} onClick={() => onAction("/api/play", { song: song.name })}><Play size={15} fill="currentColor" /></button>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="empty-library">
            <div className="empty-icon">{favoritesOnly ? <Heart size={23} /> : <Music2 size={23} />}</div>
            <strong>{songs.length ? "No tracks match that search" : favoritesOnly ? "No favorites yet" : "Your library is empty. Upload your first song to get started."}</strong>
            <span>{songs.length ? "Try a different title." : favoritesOnly ? "Tap the heart beside a song in your Music Library to save it here." : "Use Add Songs above to choose MP3 files from your device."}</span>
            {favoritesOnly && <button className="button button-accent" onClick={() => onNavigate("library")}>Browse music library</button>}
          </div>
        )}
        {!favoritesOnly && songs.length > 0 && <div className="library-footnote"><Sparkles size={14} /> Your music stays in the local Songs folder on this device.</div>}
      </section>
    </div>
  );
}
