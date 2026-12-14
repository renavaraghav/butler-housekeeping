import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Eye, EyeOff, DoorOpen, KeyRound } from "lucide-react";
import { Brand, LanguageSelect } from "./ui";
import { clickSound } from "./sounds";
import { api, errorText, type Workspace } from "./data";

export function Login({
  enter,
}: {
  enter: (workspace: Workspace, demo: boolean) => void;
}) {
  const { t } = useTranslation();
  const [show, setShow] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const signIn = async (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault();
    const fields = event
      ? Object.fromEntries(new FormData(event.currentTarget))
      : {};
    setBusy(true);
    setError("");
    try {
      await api(event ? "/auth/login" : "/auth/demo", fields);
      enter(await api<Workspace>("/workspace"), !event);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="login-shell" onClickCapture={clickSound}>
      <header className="login-nav">
        <Brand />
        <LanguageSelect />
      </header>
      <main className="login-card">
        <div className="login-fields">
          <span className="eyebrow">
            <KeyRound size={14} />
            {t("Hotel staff login")}
          </span>
          <h1>{t("Welcome back.")}</h1>
          <p>{t("Sign in to your hotel workspace.")}</p>
          <form className="form-stack" onSubmit={signIn}>
            <label>
              {t("Email or phone number")}
              <input
                autoComplete="username"
                required
                name="identifier"
                maxLength={254}
              />
            </label>
            <label>
              {t("Password")}
              <span className="password-wrap">
                <input
                  autoComplete="current-password"
                  type={show ? "text" : "password"}
                  required
                  name="password"
                />
                <button
                  type="button"
                  aria-label={t(show ? "Hide password" : "Show password")}
                  onClick={() => setShow(!show)}
                >
                  {show ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </span>
            </label>
            {error && (
              <p role="alert" className="error-inline">
                {t(error)}
              </p>
            )}
            <button className="primary" disabled={busy}>
              {t(busy ? "Please wait…" : "Sign in")}
            </button>
          </form>
          <div className="or">
            <i />
            {t("or")}
            <i />
          </div>
          <button
            className="secondary demo"
            disabled={busy}
            onClick={() => void signIn()}
          >
            <DoorOpen size={17} />
            {t("Enter Demo")}
          </button>
          <a className="text-btn guest-link" href="/guest">
            {t("Guest login")} →
          </a>
        </div>
      </main>
    </div>
  );
}
