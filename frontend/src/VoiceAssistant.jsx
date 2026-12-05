import { useEffect, useRef, useState } from "react";
import { Bot, Mic, MicOff, Send, Volume2, VolumeX, X } from "lucide-react";
import { API, apiFetch } from "./api";
import "./VoiceAssistant.css";

const initialMessage = {
  role: "assistant",
  content: "Hi, I’m RoomSense. Ask about your room or tell me to switch a device.",
};

async function recordingToWav(blob) {
  const AudioContext = window.AudioContext || window.webkitAudioContext;
  if (!AudioContext) throw new Error("Audio conversion is not supported in this browser.");

  const context = new AudioContext();
  let decoded;
  try {
    decoded = await context.decodeAudioData(await blob.arrayBuffer());
  } finally {
    await context.close();
  }

  const sampleRate = 16000;
  const ratio = decoded.sampleRate / sampleRate;
  const sampleCount = Math.floor(decoded.length / ratio);
  if (!sampleCount) throw new Error("No audio was captured. Please try again.");

  const buffer = new ArrayBuffer(44 + sampleCount * 2);
  const view = new DataView(buffer);
  const writeText = (offset, text) => {
    for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i));
  };
  writeText(0, "RIFF");
  view.setUint32(4, 36 + sampleCount * 2, true);
  writeText(8, "WAVE");
  writeText(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeText(36, "data");
  view.setUint32(40, sampleCount * 2, true);

  const channels = Array.from({ length: decoded.numberOfChannels }, (_, i) => decoded.getChannelData(i));
  for (let i = 0; i < sampleCount; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(decoded.length, Math.max(start + 1, Math.floor((i + 1) * ratio)));
    let value = 0;
    for (const channel of channels) {
      for (let j = start; j < end; j++) value += channel[j];
    }
    value /= (end - start) * channels.length;
    value = Math.max(-1, Math.min(1, value));
    view.setInt16(44 + i * 2, value < 0 ? value * 32768 : value * 32767, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}

export default function VoiceAssistant({ onRefresh, compact = false, visible = true, onClose }) {
  const [messages, setMessages] = useState([initialMessage]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [speechEnabled, setSpeechEnabled] = useState(true);
  const [error, setError] = useState("");
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const recordingChunksRef = useRef([]);
  const recordingTimerRef = useRef(null);
  const visibleRef = useRef(visible);
  const mountedRef = useRef(true);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);
  visibleRef.current = visible;

  useEffect(() => {
    if (visible) messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy, visible]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (recordingTimerRef.current) clearTimeout(recordingTimerRef.current);
      if (recorderRef.current?.state === "recording") {
        recorderRef.current.onstop = null;
        recorderRef.current.stop();
      }
      streamRef.current?.getTracks().forEach(track => track.stop());
      window.speechSynthesis?.cancel();
    };
  }, []);

  useEffect(() => {
    if (!visible) {
      if (recorderRef.current?.state === "recording") recorderRef.current.stop();
      streamRef.current?.getTracks().forEach(track => track.stop());
      window.speechSynthesis?.cancel();
    } else if (compact) {
      inputRef.current?.focus();
    }
  }, [visible, compact]);

  function speak(text) {
    if (!visible || !speechEnabled || !window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "en-US";
    window.speechSynthesis.speak(utterance);
  }

  async function sendMessage(text = input) {
    const message = text.trim();
    if (!message || busy) return;
    setInput("");
    setError("");
    setMessages(current => [...current, { role: "user", content: message }]);
    setBusy(true);
    try {
      const response = await apiFetch(`${API}/api/assistant`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : "Assistant request failed.");
      }
      const applied = result.actions?.map(action =>
        `${action.device_name} turned ${action.is_on ? "on" : "off"}.`
      ).join(" ");
      const answer = [result.reply, applied].filter(Boolean).join(" ");
      setMessages(current => [...current, { role: "assistant", content: answer }]);
      speak(answer);
      if (result.actions?.length) await onRefresh();
    } catch (requestError) {
      setError(requestError.message || "Could not reach the assistant.");
    } finally {
      setBusy(false);
    }
  }

  async function sendAudio(blob) {
    if (busy) return;
    setError("");
    setMessages(current => [...current, { role: "user", content: "Voice request" }]);
    setBusy(true);
    try {
      const bytes = new Uint8Array(await blob.arrayBuffer());
      if (bytes.length > 2_000_000) throw new Error("Voice clips must be 20 seconds or shorter.");
      let binary = "";
      const chunkSize = 0x8000;
      for (let i = 0; i < bytes.length; i += chunkSize) {
      binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
      }
      const audio_base64 = btoa(binary);
      const response = await apiFetch(`${API}/api/assistant/audio`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ audio_base64 }),
      });
      const result = await response.json();
      if (!response.ok) {
      throw new Error(typeof result.detail === "string" ? result.detail : "Assistant request failed.");
      }
      const applied = result.actions?.map(action =>
      `${action.device_name} turned ${action.is_on ? "on" : "off"}.`
      ).join(" ");
      const answer = [result.reply, applied].filter(Boolean).join(" ");
      setMessages(current => [...current, { role: "assistant", content: answer }]);
      speak(answer);
      if (result.actions?.length) await onRefresh();
    } catch (requestError) {
      setError(requestError.message || "Could not send the voice request.");
    } finally {
      setBusy(false);
    }
  }

  function stopRecording() {
    if (recordingTimerRef.current) {
      clearTimeout(recordingTimerRef.current);
      recordingTimerRef.current = null;
    }
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
  }

  async function toggleListening() {
    if (listening) {
      stopRecording();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError("Voice recording is not supported in this browser. You can still type a message.");
      return;
    }

    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
      if (!mountedRef.current || !visibleRef.current) {
      stream.getTracks().forEach(track => track.stop());
      return;
      }
      const mimeType = typeof window.MediaRecorder.isTypeSupported === "function"
      ? ["audio/webm;codecs=opus", "audio/mp4", "audio/webm"]
        .find(type => window.MediaRecorder.isTypeSupported(type))
      : undefined;
      const recorder = mimeType
      ? new window.MediaRecorder(stream, { mimeType })
      : new window.MediaRecorder(stream);
      streamRef.current = stream;
      recorderRef.current = recorder;
      recordingChunksRef.current = [];
      recorder.ondataavailable = event => {
      if (event.data.size) recordingChunksRef.current.push(event.data);
      };
      recorder.onerror = event => {
      setError(`Microphone recording failed: ${event.error?.message || "please try again"}.`);
      stopRecording();
      };
      recorder.onstop = async () => {
      if (recordingTimerRef.current) clearTimeout(recordingTimerRef.current);
      recordingTimerRef.current = null;
      stream.getTracks().forEach(track => track.stop());
      streamRef.current = null;
      recorderRef.current = null;
      setListening(false);
      if (!visibleRef.current) return;
      const clip = new Blob(recordingChunksRef.current, { type: recorder.mimeType || "audio/webm" });
      recordingChunksRef.current = [];
      if (!clip.size) {
        setError("No audio was captured. Please try again.");
        return;
      }
      try {
        await sendAudio(await recordingToWav(clip));
      } catch (recordingError) {
        setError(recordingError.message || "Could not process the voice recording.");
      }
      };
      recorder.start();
      setListening(true);
      recordingTimerRef.current = setTimeout(stopRecording, 20000);
    } catch (recordingError) {
      streamRef.current?.getTracks().forEach(track => track.stop());
      streamRef.current = null;
      if (!mountedRef.current) return;
      setListening(false);
      setError(recordingError.name === "NotAllowedError"
      ? "Microphone access was denied. Allow microphone access and try again."
      : `Could not start microphone recording: ${recordingError.message || "please try again"}.`);
    }
  }

  function toggleSpeech() {
    setSpeechEnabled(value => {
      if (value) window.speechSynthesis?.cancel();
      return !value;
    });
  }

  return (
    <section className={`card panel voice-assistant${compact ? " voice-assistant--compact" : ""}`}>
      <div className="voice-heading">
        <div className="voice-brand">
          <span className="voice-mark"><Bot size={21} /></span>
          <div>
            <h2>RoomSense Assistant</h2>
            <p className="muted">Ask about your room or control a device</p>
          </div>
        </div>
        <div className="voice-header-actions">
          <button className="voice-icon-button" type="button" onClick={toggleSpeech}
            aria-label={speechEnabled ? "Mute spoken replies" : "Enable spoken replies"}>
            {speechEnabled ? <Volume2 size={18} /> : <VolumeX size={18} />}
          </button>
          {compact && <button className="voice-icon-button" type="button" onClick={onClose}
            aria-label="Close RoomSense chat"><X size={18} /></button>}
        </div>
      </div>

      <div className="voice-messages" aria-live="polite">
        {messages.map((message, index) => (
          <div className={`voice-message ${message.role}`} key={`${message.role}-${index}`}>
            <span>{message.role === "assistant" ? <Bot size={16} /> : "You"}</span>
            <p>{message.content}</p>
          </div>
        ))}
        {busy && <div className="voice-thinking">Thinking…</div>}
        <div ref={messagesEndRef} />
      </div>

      {error && <div className="voice-error" role="alert">{error}</div>}

      <form className="voice-compose" onSubmit={event => { event.preventDefault(); sendMessage(); }}>
        <button className={`voice-icon-button ${listening ? "listening" : ""}`} type="button"
          onClick={toggleListening} disabled={busy}
          aria-label={listening ? "Stop recording and send voice request" : "Start voice input"}>
          {listening ? <MicOff size={18} /> : <Mic size={18} />}
        </button>
        <input ref={inputRef} value={input} onChange={event => setInput(event.target.value)}
          placeholder={listening ? "Recording… tap the microphone to send" : "Type a message or use the microphone"}
          aria-label="Message the RoomSense assistant" maxLength={1200} />
        <button className="voice-send" type="submit" disabled={busy || !input.trim()}
          aria-label="Send message">
          <Send size={17} />
        </button>
      </form>

      <p className="voice-disclaimer">
        Messages, voice clips (up to 20 seconds), and current room readings/devices are sent to the configured AI provider.
      </p>
    </section>
  );
}
