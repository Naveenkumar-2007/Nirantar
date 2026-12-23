"use client";
import { useEffect, useRef, useState } from "react";
import { Play, VolumeX } from "lucide-react";
const scripts = {
  "en-IN": [
    "Hello, I’m calling on behalf of Elevate Fitness. Your recent membership payment couldn’t be completed. Is now a convenient time to help you resolve it?",
    "Yes, please send me the payment link.",
    "Certainly. I’ll send you a secure link. Thank you for your time.",
  ],
  "hi-IN": [
    "नमस्ते, मैं एलीवेट फिटनेस से बोल रही हूँ। आपका भुगतान पूरा नहीं हुआ। क्या अभी बात कर सकते हैं?",
    "हाँ, कृपया भुगतान लिंक भेजिए।",
    "ज़रूर। मैं सुरक्षित लिंक भेजूँगी। धन्यवाद।",
  ],
  "te-IN": [
    "నమస్తే, ఎలివేట్ ఫిట్‌నెస్ నుండి మాట్లాడుతున్నాను. మీ చెల్లింపు పూర్తి కాలేదు. ఇప్పుడు మాట్లాడవచ్చా?",
    "అవును, దయచేసి చెల్లింపు లింక్ పంపండి.",
    "తప్పకుండా. సురక్షిత లింక్ పంపుతాను. ధన్యవాదాలు.",
  ],
};
export function Dialogue({ onSpeaker }: { onSpeaker: (i: number) => void }) {
  const [lang, setLang] = useState<keyof typeof scripts>("en-IN");
  const [line, setLine] = useState(-1);
  const [error, setError] = useState(false);
  const token = useRef(0);
  const active = useRef(false);
  useEffect(
    () => () => {
      token.current++;
      if (active.current) window.speechSynthesis?.cancel();
      onSpeaker(-1);
    },
    [onSpeaker],
  );
  function stop() {
    token.current++;
    if (active.current) window.speechSynthesis?.cancel();
    active.current = false;
    setLine(-1);
    onSpeaker(-1);
  }
  function play() {
    if (active.current) {
      stop();
      return;
    }
    const synth = window.speechSynthesis;
    const voices = synth
      ?.getVoices()
      .filter((v) => v.localService && v.lang.toLowerCase().startsWith(lang.slice(0, 2)));
    if (!voices?.length) {
      setError(true);
      return;
    }
    setError(false);
    const id = ++token.current;
    function say(i: number) {
      if (id !== token.current) return;
      if (i === 3) {
        stop();
        return;
      }
      const u = new SpeechSynthesisUtterance(scripts[lang][i]);
      u.voice = voices[i === 1 && voices.length > 1 ? 1 : 0];
      u.lang = u.voice.lang;
      u.onstart = () => {
        if (id === token.current) {
          setLine(i);
          onSpeaker(i);
        }
      };
      u.onend = () => say(i + 1);
      u.onerror = () => {
        if (id === token.current) {
          stop();
          setError(true);
        }
      };
      active.current = true;
      synth.speak(u);
    }
    say(0);
  }
  return (
    <div className="wf-voice">
      <div className="wf-actions">
        <button className="wf-secondary" onClick={play}>
          {line < 0 ? (
            <>
              <Play size={14} /> Play dialogue
            </>
          ) : (
            <>
              <VolumeX size={16} /> Mute & stop
            </>
          )}
        </button>
        <select
          aria-label="Caption and voice language"
          value={lang}
          onChange={(e) => {
            stop();
            setError(false);
            setLang(e.target.value as keyof typeof scripts);
          }}
        >
          <option value="en-IN">English</option>
          <option value="te-IN">తెలుగు</option>
          <option value="hi-IN">हिन्दी</option>
        </select>
        <span className="wf-wave" data-on={line >= 0} aria-hidden>
          {Array.from({ length: 14 }, (_, i) => (
            <i key={i} style={{ animationDelay: -i * 0.13 + "s" }} />
          ))}
        </span>
      </div>
      {scripts[lang].map((text, i) => (
        <p key={i} data-active={i === line} lang={lang}>
          <b>{i === 1 ? "Member" : "Voice assistant"} · </b>
          {text}
        </p>
      ))}
      <small role="status">
        {error
          ? "No matching local voice. Read the captions or choose another language."
          : "Device voice preview · Simulated call"}
      </small>
    </div>
  );
}
