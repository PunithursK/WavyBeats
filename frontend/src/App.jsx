import { useEffect, useState } from "react";
import { AlertCircle, Headphones, X } from "lucide-react";
import Sidebar from "./components/Sidebar.jsx";
import PlayerBar from "./components/PlayerBar.jsx";
import StatusPill from "./components/StatusPill.jsx";
import About from "./pages/About.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Gestures from "./pages/Gestures.jsx";
import Library from "./pages/Library.jsx";
import Equalizer from "./pages/Equalizer.jsx";
import Settings from "./pages/Settings.jsx";
import { usePlayer } from "./hooks/usePlayer.js";

const pageTitles = {
  dashboard: "Overview",
  library: "Music library",
  favorites: "Favorites",
  equalizer: "Equalizer",
  gestures: "Gesture controls",
  settings: "Settings",
  about: "About",
};

export default function App() {
  const [page, setPage] = useState("dashboard");
  const {
    status,
    songs,
    cameras,
    camerasLoading,
    connection,
    error,
    favoriteNames,
    setError,
    act,
    upload,
    removeSong,
    toggleFavorite,
    refreshCameras,
  } = usePlayer();
  const playback = status?.playback;
  const visibleError = error || status?.playback?.error || status?.camera?.error || status?.camera?.gesture_error;

  useEffect(() => {
    if (page === "settings") {
      refreshCameras().catch((cameraError) => setError(cameraError.message));
    }
  }, [page, refreshCameras, setError]);

  const handleAction = (path, body) => {
    act(path, body).catch(() => {});
  };

  return (
    <div className="app-shell">
      <Sidebar page={page} onNavigate={setPage} />
      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb"><span>WAVYBEATS</span><i>/</i><strong>{pageTitles[page]}</strong></div>
          <div className="topbar-right"><StatusPill connection={connection} /><div className="topbar-avatar"><Headphones size={17} /></div></div>
        </header>
        {visibleError && <div className="error-banner" role="alert"><AlertCircle size={16} /><span>{visibleError}</span>{error && <button aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button>}</div>}
        <div className="scroll-area">
          {page === "dashboard" && <Dashboard status={status} songs={songs} connection={connection} onAction={handleAction} onNavigate={setPage} />}
          {(page === "library" || page === "favorites") && (
            <Library
              songs={page === "favorites" ? songs.filter((song) => favoriteNames.includes(song.name)) : songs}
              playback={playback}
              onAction={handleAction}
              onUpload={upload}
              onRemoveSong={removeSong}
              favoriteNames={favoriteNames}
              onToggleFavorite={toggleFavorite}
              favoritesOnly={page === "favorites"}
              onNavigate={setPage}
            />
          )}
          {page === "equalizer" && <Equalizer status={status} onAction={act} />}
          {page === "gestures" && <Gestures camera={status?.camera} />}
          {page === "settings" && <Settings status={status} connection={connection} cameras={cameras} camerasLoading={camerasLoading} onAction={handleAction} onRefreshCameras={() => refreshCameras().catch((cameraError) => setError(cameraError.message))} />}
          {page === "about" && <About />}
        </div>
        <PlayerBar playback={playback} onAction={handleAction} onVolume={(volume) => handleAction("/api/volume", { volume })} />
      </main>
    </div>
  );
}
