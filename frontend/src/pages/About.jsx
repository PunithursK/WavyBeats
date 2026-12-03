import { AudioLines, Camera, Code2, Hand, Music2, Radio, Waves } from "lucide-react";

const stack = [
  { icon: Code2, name: "React + Vite", description: "A quick, modern desktop-style web interface." },
  { icon: Radio, name: "FastAPI", description: "Local REST and WebSocket communication." },
  { icon: Camera, name: "OpenCV", description: "Live camera capture and image processing." },
  { icon: Hand, name: "MediaPipe", description: "Real-time hand landmark detection." },
  { icon: Music2, name: "Pygame", description: "Local audio playback and transport controls." },
  { icon: Waves, name: "NumPy", description: "Numerical tools for computer vision workflows." },
];

export default function About() {
  return (
    <div className="page-content">
      <div className="about-hero panel">
        <div className="about-logo"><AudioLines size={29} /></div>
        <span className="eyebrow">A MORE NATURAL WAY TO LISTEN</span>
        <h1>WavyBeats<span>.</span></h1>
        <p>Control the Music. Feel the Motion. A little local music player that lets your hands do the talking. Your webcam reads the gesture; your computer takes care of the music.</p>
        <div className="about-version">VERSION 1.0 <i /> BUILT FOR YOUR DESKTOP</div>
      </div>
      <div className="mapping-heading about-stack-heading"><span className="eyebrow">UNDER THE HOOD</span><h2>Thoughtfully local.</h2></div>
      <div className="technology-grid">
        {stack.map(({ icon: Icon, name, description }) => <article className="panel technology-card" key={name}><div className="mini-card-icon"><Icon size={18} /></div><strong>{name}</strong><span>{description}</span></article>)}
      </div>
      <div className="about-local-note"><span className="green-dot" />Private by design. Your camera feed and audio stay on your machine.</div>
    </div>
  );
}
