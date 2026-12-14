import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Sun, Sunset, MoonStar } from "lucide-react";
import { play } from "./sounds";

const modes = ["morning", "evening", "dark"] as const;
const icons = [Sun, Sunset, MoonStar];
const labels = ["Morning", "Evening", "Dark mode"];
let index = Math.max(
  0,
  modes.findIndex((m) => m === localStorage.getItem("butler-theme")),
);

function apply() {
  document.documentElement.dataset.theme = modes[index];
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute("content", ["#eef0f5", "#f7e5d8", "#1d2330"][index]);
}
apply();

export function ThemeButton({ onMode }: { onMode?: (mode: string) => void }) {
  const { t } = useTranslation();
  const [current, setCurrent] = useState(index);
  const Icon = icons[current];
  const label = t(labels[current]) + " → " + t(labels[(current + 1) % 3]);
  return (
    <button
      type="button"
      className="icon-btn theme-button"
      title={label}
      aria-label={label}
      data-cue="confirm"
      onClick={() => {
        index = (current + 1) % 3;
        localStorage.setItem("butler-theme", modes[index]);
        apply();
        setCurrent(index);
        onMode?.(modes[index]);
        void play(modes[index]);
      }}
    >
      <Icon key={current} size={21} />
    </button>
  );
}
