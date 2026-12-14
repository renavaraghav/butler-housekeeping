import type { MouseEvent } from "react";

export type Cue =
  | "morning"
  | "evening"
  | "dark"
  | "lobby"
  | "rooms"
  | "request"
  | "complaint"
  | "assistant"
  | "notify"
  | "profile"
  | "key"
  | "floor"
  | "page"
  | "close"
  | "tap"
  | "done"
  | "checkout"
  | "tidy"
  | "clean"
  | "undo"
  | "send"
  | "reply"
  | "review";

let context: AudioContext | undefined;
let current: AudioBufferSourceNode | undefined;
let generation = 0;
let lastSend = 0;
let enabled = localStorage.getItem("butler-sound") !== "off";
const buffers = new Map<Cue, Promise<AudioBuffer>>();

// Only a deliberate gesture opens the audio output. Later server confirmations
// may arrive well after the tap, including while a different panel is open.
function unlock() {
  if (!enabled || !window.AudioContext) return;
  try {
    context ??= new AudioContext();
    if (context.state === "suspended") void context.resume().catch(() => {});
  } catch {
    /* Audio may be disabled by the browser. */
  }
}

export function setSoundEnabled(value: boolean) {
  enabled = value;
  localStorage.setItem("butler-sound", value ? "on" : "off");
  generation++;
  current?.stop();
  if (value) {
    unlock();
    void play("done");
  }
}

export async function play(cue: Cue) {
  const audio = context;
  if (!enabled || !audio || document.hidden) return;
  if (cue === "send") lastSend = performance.now();
  if (cue === "reply" || cue === "review") {
    // Let the outgoing whoosh finish even on instant responses.
    const delay = 260 - (performance.now() - lastSend);
    if (delay > 0) await new Promise((resolve) => setTimeout(resolve, delay));
    if (!enabled || document.hidden) return;
  }
  const id = ++generation;
  try {
    let buffer = buffers.get(cue);
    if (!buffer) {
      buffer = fetch("/sounds/" + cue + ".wav")
        .then((r) => r.arrayBuffer())
        .then((bytes) => audio.decodeAudioData(bytes));
      buffers.set(cue, buffer);
    }
    const decoded = await buffer;
    if (!enabled || id !== generation || document.hidden) return;
    const source = audio.createBufferSource();
    const gain = audio.createGain();
    gain.gain.value = 0.43;
    source.buffer = decoded;
    source.connect(gain).connect(audio.destination);
    current?.stop();
    current = source;
    source.start();
  } catch {
    buffers.delete(cue);
  }
}

const controls: [string, Cue][] = [
  [".brand-button, .stat.mint", "lobby"],
  [".stat.amber", "rooms"],
  [".stat.blue", "request"],
  [".stat.coral", "complaint"],
  [".room-tile", "key"],
  [".floor-tabs button", "floor"],
  [".pager button, .filter-tabs button, .task-card, summary", "page"],
  [".desktop-ai, .assistant-orb, .assistant-launch", "assistant"],
  [".notify-btn, .inbox-link", "notify"],
  [".profile-btn", "profile"],
  [".modal-head .icon-btn, .toast button, .logout", "close"],
];

// Capture native button activations (including keyboard activations) once.
// Mutations marked "confirm" play only after the server accepts the action.
export function clickSound(event: MouseEvent) {
  const button = (event.target as Element).closest<HTMLElement>(
    "button, summary, select, input, textarea",
  );
  if (!button || button.matches(":disabled, .switch")) return;
  unlock();
  const cue = button.dataset.cue as Cue | "confirm" | undefined;
  if (cue === "confirm") return;
  void play(
    cue ??
      controls.find(([selector]) => button.matches(selector))?.[1] ??
      "tap",
  );
}
