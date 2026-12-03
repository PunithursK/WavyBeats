import {
  AudioLines,
  CircleHelp,
  Disc3,
  Heart,
  LayoutDashboard,
  SlidersHorizontal,
  Settings2,
  Sparkles,
} from "lucide-react";

const navigation = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "library", label: "Music library", icon: Disc3 },
  { id: "favorites", label: "Favorites", icon: Heart },
  { id: "equalizer", label: "Equalizer", icon: SlidersHorizontal },
  { id: "gestures", label: "Gesture controls", icon: Sparkles },
];

export default function Sidebar({ page, onNavigate }) {
  return (
    <aside className="sidebar">
      <a className="brand" href="#" onClick={(event) => {
        event.preventDefault();
        onNavigate("dashboard");
      }}>
        <span className="brand-mark"><AudioLines size={19} strokeWidth={2.2} /></span>
        <span className="brand-copy"><strong>WavyBeats</strong><small>Control the Music. Feel the Motion.</small></span>
      </a>

      <p className="nav-caption">WORKSPACE</p>
      <nav className="nav-list" aria-label="Main navigation">
        {navigation.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={`nav-item ${page === id ? "active" : ""}`}
            onClick={() => onNavigate(id)}
            aria-current={page === id ? "page" : undefined}
          >
            <Icon size={18} />
            <span>{label}</span>
            {page === id && <span className="nav-active-mark" />}
          </button>
        ))}
      </nav>

      <p className="nav-caption nav-caption-lower">PREFERENCES</p>
      <nav className="nav-list" aria-label="Preferences">
        <button className={`nav-item ${page === "settings" ? "active" : ""}`} onClick={() => onNavigate("settings")}>
          <Settings2 size={18} /><span>Settings</span>
          {page === "settings" && <span className="nav-active-mark" />}
        </button>
        <button className={`nav-item ${page === "about" ? "active" : ""}`} onClick={() => onNavigate("about")}>
          <CircleHelp size={18} /><span>About</span>
          {page === "about" && <span className="nav-active-mark" />}
        </button>
      </nav>

      <div className="sidebar-bottom">
        <div className="sidebar-note-icon"><Sparkles size={16} /></div>
        <p>Make room for<br /><strong>the music.</strong></p>
        <span>Hands-free listening, made simple.</span>
      </div>
    </aside>
  );
}
