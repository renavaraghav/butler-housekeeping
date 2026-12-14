import { useState, useRef, type FormEvent } from "react";
import {
  ArrowRight,
  Check,
  Droplets,
  LoaderCircle,
  LogOut,
  Send,
  Sparkles,
  Layers,
  BedSingle,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { api, ApiError, errorText } from "./data";
import { Brand, LanguageSelect } from "./ui";
import { clickSound, play, setSoundEnabled } from "./sounds";
import { ThemeButton } from "./Theme";

const quick = [
  { id: "towels", label: "Extra towels", Icon: Layers, tone: "mint" },
  { id: "water", label: "Water bottles", Icon: Droplets, tone: "blue" },
  { id: "pillows", label: "Extra pillows", Icon: BedSingle, tone: "amber" },
];

export default function Guest() {
  const { t } = useTranslation();
  const [name, setName] = useState(""),
    [room, setRoom] = useState("");
  const [token, setToken] = useState(""),
    [text, setText] = useState("");
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [sent, setSent] = useState(""),
    [sound, setSound] = useState(
      localStorage.getItem("butler-sound") !== "off",
    );
  const pending = useRef({ body: "", id: "" });
  function leave() {
    setToken("");
    setName("");
    setRoom("");
    setText("");
    setSent("");
    setError("");
    pending.current = { body: "", id: "" };
  }
  async function start(e: FormEvent) {
    e.preventDefault();
    if (busy || !name.trim()) return;
    setBusy(true);
    setError("");
    try {
      const result = await api<{ token: string }>("/guest/start", {
        name: name.trim(),
        room_number: Number(room),
      });
      setToken(result.token);
      void play("assistant");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }
  async function send(choice?: (typeof quick)[number]) {
    if (busy || (!choice && !text.trim())) return;
    const payload = choice ? { quick: choice.id } : { text };
    const body = JSON.stringify(payload);
    if (pending.current.body !== body)
      pending.current = { body, id: crypto.randomUUID() };
    setError("");
    setBusy(true);
    setSent("");
    void play("send");
    try {
      await api("/guest/messages", {
        token,
        ...payload,
        client_id: pending.current.id,
      });
      setSent(choice ? t(choice.label) : text);
      pending.current = { body: "", id: "" };
      if (!choice) setText("");
      void play("reply");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setToken("");
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="login-shell guest-shell" onClickCapture={clickSound}>
      <header className="login-nav">
        <Brand />
        <LanguageSelect />
      </header>
      <main className="login-card guest-card">
        <div className="spread">
          <span className="guest-label">
            <Sparkles size={18} /> {t(token ? "Help Agent" : "Guest login")}
          </span>
          <div className="nav-right">
            <button
              className="icon-btn switch-sound"
              data-cue="confirm"
              aria-label={t("Sound effects")}
              aria-pressed={sound}
              onClick={() => {
                setSoundEnabled(!sound);
                setSound(!sound);
              }}
            >
              {sound ? <Volume2 size={17} /> : <VolumeX size={17} />}
            </button>
            <ThemeButton />
          </div>
        </div>
        {!token ? (
          <form className="form-stack" onSubmit={start}>
            <h1>{t("How can we help?")}</h1>
            <label>
              {t("First name")}
              <input
                value={name}
                autoComplete="given-name"
                required
                maxLength={50}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            <label>
              {t("Room number")}
              <input
                value={room}
                inputMode="numeric"
                required
                pattern="[0-9]{3}"
                maxLength={3}
                onChange={(e) => setRoom(e.target.value)}
              />
            </label>
            <button className="primary" disabled={busy || !name.trim()}>
              {t(busy ? "Please wait…" : "Open Help Agent")}{" "}
              <ArrowRight size={17} />
            </button>
          </form>
        ) : (
          <>
            <div className="spread">
              <span className="eyebrow">
                {t("Room")} {room}
              </span>
              <button className="text-btn" disabled={busy} onClick={leave}>
                <LogOut size={15} />
                {t("Sign out")}
              </button>
            </div>
            <h1>
              {t("Hi, {{name}}!", { name: name.trim() })}
              <br />
              {t("How can we help?")}
            </h1>
            <div className="guest-options">
              {quick.map(({ Icon, tone, label, id }, i) => (
                <button
                  className={tone}
                  data-cue="confirm"
                  key={id}
                  disabled={busy}
                  onClick={() => void send(quick[i])}
                >
                  <span className="stat-icon">
                    <Icon size={20} />
                  </span>
                  {t(label)}
                </button>
              ))}
            </div>
            <form
              className="form-stack"
              onSubmit={(e) => {
                e.preventDefault();
                void send();
              }}
            >
              <label>
                {t("Your message")}
                <textarea
                  rows={3}
                  maxLength={2400}
                  value={text}
                  disabled={busy}
                  onChange={(e) => setText(e.target.value)}
                />
              </label>
              <button
                className="primary"
                data-cue="confirm"
                disabled={busy || !text.trim()}
              >
                {busy ? (
                  <LoaderCircle className="spin" size={17} />
                ) : (
                  <Send size={17} />
                )}
                {t("Send message")}
              </button>
            </form>
            {sent && (
              <div className="guest-receipt" role="status">
                <Check size={19} />
                <div>
                  <b>{t("Your message has reached the hotel team.")}</b>
                  <p>{sent}</p>
                </div>
              </div>
            )}
          </>
        )}
        {error && (
          <p className="error-inline" role="alert">
            {t(error)}
          </p>
        )}
        {!token && (
          <a href="/login" className="text-btn guest-link">
            {t("Hotel staff login")}
          </a>
        )}
      </main>
    </div>
  );
}
