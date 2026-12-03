import { RotateCcw, SlidersHorizontal, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

const BANDS = [
  { key: "60", label: "60 Hz", name: "Bass" },
  { key: "230", label: "230 Hz", name: "Low Mid" },
  { key: "910", label: "910 Hz", name: "Mid" },
  { key: "3600", label: "3.6 kHz", name: "Upper Mid" },
  { key: "14000", label: "14 kHz", name: "Treble" },
];
const PRESETS = ["Normal", "Bass Boost", "Treble Boost", "Vocal", "Balanced"];
const ZERO_GAINS = Object.fromEntries(BANDS.map(({ key }) => [key, 0]));

export default function Equalizer({ status, onAction }) {
  const equalizer = status?.equalizer;
  const backendGains = equalizer?.gains || ZERO_GAINS;
  const gain60 = backendGains["60"];
  const gain230 = backendGains["230"];
  const gain910 = backendGains["910"];
  const gain3600 = backendGains["3600"];
  const gain14000 = backendGains["14000"];
  const [draft, setDraft] = useState(backendGains);
  const [feedback, setFeedback] = useState("");
  const [saving, setSaving] = useState(false);
  const timeout = useRef(null);
  const draftRef = useRef(draft);
  const dirty = useRef(false);

  useEffect(() => {
    if (!dirty.current) {
      const current = {
        "60": gain60,
        "230": gain230,
        "910": gain910,
        "3600": gain3600,
        "14000": gain14000,
      };
      draftRef.current = current;
      setDraft(current);
    }
  }, [
    gain60,
    gain230,
    gain910,
    gain3600,
    gain14000,
  ]);

  useEffect(() => () => window.clearTimeout(timeout.current), []);

  const saveGains = async (gains) => {
    setSaving(true);
    try {
      const result = await onAction("/api/equalizer", { gains });
      const saved = result?.equalizer?.gains || gains;
      draftRef.current = saved;
      setDraft(saved);
      dirty.current = false;
      setFeedback("Equalizer settings applied to playback.");
    } catch (saveError) {
      setFeedback(saveError.message);
    } finally {
      setSaving(false);
    }
  };

  const changeGain = (key, value) => {
    const next = { ...draftRef.current, [key]: Number(value) };
    draftRef.current = next;
    dirty.current = true;
    setDraft(next);
    setFeedback("");
    window.clearTimeout(timeout.current);
    timeout.current = window.setTimeout(() => saveGains(next), 180);
  };

  const choosePreset = async (preset) => {
    window.clearTimeout(timeout.current);
    dirty.current = true;
    setSaving(true);
    setFeedback("");
    try {
      const result = await onAction("/api/equalizer", { preset });
      const saved = result?.equalizer?.gains || ZERO_GAINS;
      draftRef.current = saved;
      setDraft(saved);
      dirty.current = false;
      setFeedback(`${preset} preset applied to playback.`);
    } catch (saveError) {
      setFeedback(saveError.message);
    } finally {
      setSaving(false);
    }
  };

  const available = Boolean(equalizer?.available);

  return (
    <div className="page-content">
      <div className="page-heading compact-heading">
        <div><span className="eyebrow">SHAPE YOUR SOUND</span><h1>Audio equalizer</h1><p>Fine-tune five frequency bands for the music you love.</p></div>
        <div className="heading-art"><SlidersHorizontal size={32} strokeWidth={1.4} /></div>
      </div>

      <section className="panel equalizer-panel">
        {!available && (
          <div className="equalizer-unavailable" role="status">
            <Volume2 size={19} />
            <div>
              <strong>Equalizer processing is unavailable</strong>
              <span>{equalizer?.error || "Waiting for audio-processing status from the backend."}</span>
            </div>
          </div>
        )}
        <div className="equalizer-toolbar">
          <div><span className="eyebrow">PRESETS</span><strong>{equalizer?.preset || "Normal"}</strong></div>
          <button className="text-button equalizer-reset" disabled={!available || saving} onClick={() => choosePreset("Normal")}><RotateCcw size={14} />Reset</button>
        </div>
        <div className="equalizer-presets" aria-label="Equalizer presets">
          {PRESETS.map((preset) => (
            <button
              key={preset}
              className={`equalizer-preset ${equalizer?.preset === preset ? "active" : ""}`}
              disabled={!available || saving}
              aria-pressed={equalizer?.preset === preset}
              onClick={() => choosePreset(preset)}
            >
              {preset}
            </button>
          ))}
        </div>
        <div className="equalizer-bands">
          {BANDS.map(({ key, label, name }) => (
            <label className="equalizer-band" key={key}>
              <span className="equalizer-gain">{draft[key] > 0 ? "+" : ""}{draft[key]}<small> dB</small></span>
              <input
                type="range"
                min="-12"
                max="12"
                step="1"
                value={draft[key]}
                disabled={!available || saving}
                aria-label={`${label} ${name} gain`}
                onChange={(event) => changeGain(key, event.target.value)}
              />
              <strong>{label}</strong>
              <span>{name}</span>
            </label>
          ))}
        </div>
        <div className="equalizer-range-note"><span>-12 dB</span><span>Adjustments are processed by the backend and applied during playback.</span><span>+12 dB</span></div>
        {feedback && <div className={`equalizer-feedback ${feedback.includes("could not") || feedback.includes("failed") || feedback.includes("unavailable") ? "error" : ""}`} role="status">{feedback}</div>}
      </section>
    </div>
  );
}
