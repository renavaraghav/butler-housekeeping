import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  BedDouble,
  BrushCleaning,
  ChevronRight,
  ChevronLeft,
  Layers2,
  Clock3,
  ArrowUpRight,
  Sparkles,
} from "lucide-react";
import { StatusIcon } from "./ui";
import { statusText, type Room } from "./data";

// The fob is drawn at tile size so its number always matches the live room.
export function RoomKey({ number }: { number: number }) {
  return (
    <svg
      className="room-key"
      viewBox="0 0 112 84"
      aria-hidden="true"
      fill="none"
      stroke="#294538"
      strokeWidth="2.1"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <g transform="rotate(37 46 18)">
        <path fill="#b5c49d" d="M43 29h6v41h10v5h-4v4h-5v-4h-1v8h-6z" />
        <path d="M45.4 32v48" stroke="#fff8d8" strokeWidth="1.5" />
        <rect x="40.5" y="31" width="11" height="4.5" rx="2" fill="#ebdfb7" />
        <circle cx="46" cy="18" r="13.5" fill="#b5c49d" />
        <circle cx="46" cy="18" r="8.7" fill="var(--room-bg)" />
        <path d="M35 18a11 11 0 0 1 15-10" stroke="#fffce3" strokeWidth="1.4" />
      </g>
      <g transform="rotate(-23 82 52)">
        <rect
          x="63"
          y="22"
          width="39"
          height="57"
          rx="19.5"
          fill="#e0d5bb"
          stroke="#9f8b68"
        />
        <rect
          x="64"
          y="22"
          width="36"
          height="54"
          rx="18"
          fill="#faf3e2"
          stroke="#c1ad88"
          strokeWidth="1.3"
        />
        <path d="M67 42q0-14 13-17" stroke="white" />
        <circle cx="82" cy="29" r="3" fill="#9e936d" strokeWidth="1.4" />
        <text
          x="82"
          y="57"
          fill="#263f30"
          fontFamily="Georgia, serif"
          fontWeight="bold"
          fontSize="17"
          stroke="none"
          textAnchor="middle"
        >
          {number}
        </text>
      </g>
      <path d="M46 16C45 -6 74 0 74 29" strokeWidth="5" />
      <path d="M46 16C45 -6 74 0 74 29" stroke="#e5d6a2" strokeWidth="1.8" />
    </svg>
  );
}

export function RoomBoard({
  rooms,
  open,
  all,
  floor,
  setFloor,
  animation,
  arrivals,
}: {
  rooms: Room[];
  arrivals: Set<number>;
  open: (r: Room) => void;
  all?: () => void;
  floor: number;
  setFloor: (f: number) => void;
  animation: { id: number; action: string } | null;
}) {
  const { t } = useTranslation();
  const [page, setPage] = useState(0);
  const [byStatus, setByStatus] = useState(true);
  const grouped = !all && byStatus;
  const renderTile = (room: Room) => {
    const number = room.room_number;
    const animated = room.id === animation?.id ? animation.action : "";
    return (
      <button
        key={number}
        aria-label={
          t("Room") + " " + number + " · " + t(statusText[room.status])
        }
        className={"room-tile " + room.status + " animation-" + animated}
        onClick={() => open(room)}
      >
        {arrivals.has(room.id) && (
          <span className="arrival" title={t("Arriving today")}>
            <Clock3 size={12} />
            {t("Today")}
          </span>
        )}
        <RoomKey number={number} />
        <strong>
          <span>{t("Room")} </span>
          {number}
        </strong>
        <span className="status-pill">
          <span className="tile-icon">
            <StatusIcon status={room.status} size={14} />
          </span>
          {t(statusText[room.status])}
        </span>
        {animated === "clean" && <BrushCleaning className="sweep" size={28} />}
        {["tidy", "checkout"].includes(animated) && (
          <Sparkles className="twinkle" size={24} />
        )}
      </button>
    );
  };
  const scroll = useRef<HTMLDivElement>(null);
  const floorRooms = rooms.filter((r) => r.floor === floor);
  const move = (to: number) => {
    const el = scroll.current;
    if (el)
      el.scrollTo({
        left: el.clientWidth * to,
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
      });
  };
  const changeFloor = (f: number) => {
    setFloor(f);
    setPage(0);
    scroll.current?.scrollTo({ left: 0, behavior: "instant" });
  };
  return (
    <section className="panel board">
      <div className="section-head">
        <div className="heading-icon">
          <span className="section-icon">
            <BedDouble size={21} />
          </span>
          <h2>{t("Room board")}</h2>
        </div>
        {all && (
          <button className="text-btn" onClick={all}>
            {t("All rooms")}
            <ArrowUpRight size={15} />
          </button>
        )}
      </div>
      {!all && (
        <div className="filter-tabs board-mode">
          <button aria-pressed={grouped} onClick={() => setByStatus(true)}>
            {t("By status")}
          </button>
          <button
            aria-pressed={!grouped}
            onClick={() => {
              setByStatus(false);
              setPage(0);
            }}
          >
            {t("By floor")}
          </button>
        </div>
      )}
      {grouped ? (
        <div className="status-board">
          {(["dirty", "ready", "occupied"] as const).map((status) => {
            const group = rooms
              .filter((r) => r.status === status)
              .sort(
                (a, b) =>
                  Number(arrivals.has(b.id)) - Number(arrivals.has(a.id)) ||
                  a.room_number - b.room_number,
              );
            return (
              <section
                key={status}
                className="room-group"
                aria-label={t(statusText[status])}
              >
                <h3>
                  <span className={"group-dot " + status} />
                  {t(statusText[status])}
                  <small>{group.length}</small>
                </h3>
                {group.length > 0 && (
                  <div className="group-grid">{group.map(renderTile)}</div>
                )}
              </section>
            );
          })}
        </div>
      ) : (
        <>
          <div className="board-tools">
            <div className="floor-tabs" aria-label={t("Choose a floor")}>
              {[1, 2, 3].map((f) => (
                <button
                  key={f}
                  aria-pressed={floor === f}
                  onClick={() => changeFloor(f)}
                >
                  {t("Floor")} {f}
                </button>
              ))}
            </div>
            <span className="floor-count">
              <Layers2 size={15} />
              {floorRooms.length} {t("Rooms").toLocaleLowerCase()}
            </span>
          </div>
          <div
            className="room-scroll"
            ref={scroll}
            onScroll={(e) =>
              setPage(
                Math.round(
                  e.currentTarget.scrollLeft / e.currentTarget.clientWidth,
                ),
              )
            }
          >
            {[0, 1].map((p) => (
              <div className="room-page" key={p}>
                {[1, 2, 3, 4].map((offset) => {
                  const number = floor * 100 + p * 4 + offset;
                  const room = floorRooms.find((r) => r.room_number === number);
                  if (!room)
                    return (
                      <div key={number} className="room-tile vacant">
                        <span className="tile-eyebrow">{t("Room")}</span>
                        <strong>{number}</strong>
                        <span>{t("Not configured")}</span>
                      </div>
                    );
                  return renderTile(room);
                })}
              </div>
            ))}
          </div>
          <div className="board-foot">
            <span>
              {t("Room positions")} {page * 4 + 1}–{page * 4 + 4} / 8
            </span>
            <div className="pager">
              <button
                aria-label={t("Previous rooms")}
                disabled={page === 0}
                onClick={() => move(0)}
              >
                <ChevronLeft size={17} />
              </button>
              <i className={page === 0 ? "on" : ""} />
              <i className={page === 1 ? "on" : ""} />
              <button
                aria-label={t("Next rooms")}
                disabled={page === 1}
                onClick={() => move(1)}
              >
                <ChevronRight size={17} />
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
