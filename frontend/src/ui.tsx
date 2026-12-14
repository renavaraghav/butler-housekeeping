import { useEffect, useRef, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import {
  Globe2,
  ChevronDown,
  X,
  ConciergeBell,
  Check,
  LockKeyhole,
  Sparkles,
  BrushCleaning,
  MessageSquare,
  Wrench,
  NotebookPen,
  BedDouble,
} from "lucide-react";
import { languages } from "./i18n";
import type { Kind, Room } from "./data";

export function Brand({ hotel }: { hotel?: string }) {
  return (
    <span className="brand" lang="en">
      <span className="brand-icon">
        <ConciergeBell size={27} strokeWidth={2.1} />
      </span>
      <span>Butler{hotel && <small>{hotel}</small>}</span>
    </span>
  );
}
export function LanguageSelect() {
  const { i18n, t } = useTranslation();
  return (
    <label className="language">
      <Globe2 size={16} />
      <select
        aria-label={t("Language")}
        value={i18n.language}
        onChange={(e) => void i18n.changeLanguage(e.target.value)}
      >
        {languages.map((l) => (
          <option key={l.code} value={l.code}>
            {l.label}
          </option>
        ))}
      </select>
      <ChevronDown size={13} />
    </label>
  );
}
export function StatusIcon({
  status,
  size = 16,
}: {
  status: Room["status"];
  size?: number;
}) {
  const Icon = { ready: Check, occupied: LockKeyhole, dirty: Sparkles }[status];
  return <Icon size={size} aria-hidden="true" />;
}
export function KindIcon({ kind, size = 18 }: { kind: Kind; size?: number }) {
  const Icon = {
    request: MessageSquare,
    complaint: Wrench,
    cleaning: BrushCleaning,
    note: NotebookPen,
  }[kind];
  return <Icon size={size} aria-hidden="true" />;
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <BedDouble size={23} />
      <p>{children}</p>
    </div>
  );
}
export function Modal({
  title,
  close,
  children,
  wide = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const { t } = useTranslation();
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
      el.close();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="dialog-title"
      className={"modal " + (wide ? "wide" : "")}
      onCancel={close}
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          const r = e.currentTarget.getBoundingClientRect();
          if (
            e.clientX < r.left ||
            e.clientX > r.right ||
            e.clientY < r.top ||
            e.clientY > r.bottom
          )
            close();
        }
      }}
    >
      <div className="modal-head">
        <h2 id="dialog-title">{title}</h2>
        <button
          className="icon-btn"
          type="button"
          aria-label={t("Close")}
          onClick={close}
        >
          <X size={18} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
