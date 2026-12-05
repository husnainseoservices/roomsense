import { useEffect, useState } from "react";
import { MessageCircle } from "lucide-react";
import VoiceAssistant from "./VoiceAssistant";

export default function AssistantWidget({ onRefresh }) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return undefined;
    function closeOnEscape(event) {
      if (event.key === "Escape") setOpen(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [open]);

  return (
    <>
      <div className="assistant-widget-panel" id="roomsense-chat-popup" hidden={!open}
        role="dialog" aria-label="Chat with RoomSense">
        <VoiceAssistant compact visible={open} onClose={() => setOpen(false)} onRefresh={onRefresh} />
      </div>
      <button className="assistant-launcher" type="button" aria-controls="roomsense-chat-popup"
        aria-expanded={open} onClick={() => setOpen(value => !value)}>
        <MessageCircle size={19} />
        <span>{open ? "Close chat" : "Chat with RoomSense"}</span>
      </button>
    </>
  );
}
