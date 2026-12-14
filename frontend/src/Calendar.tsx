import { useState, useRef } from "react";
import { useTranslation } from "react-i18next";
import { ChevronLeft, ChevronRight, Plus, BedDouble } from "lucide-react";
import {
  api,
  errorText,
  statusText,
  type Workspace,
  type Task,
  type Copy,
} from "./data";
import { play } from "./sounds";

const zone = "Asia/Kolkata";
function hotelDate(value = new Date()) {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: zone }).format(value);
}
const at = (key: string) => new Date(key + "T12:00:00+05:30");
const addDay = (key: string) =>
  hotelDate(new Date(at(key).getTime() + 86400000));

export function Calendar({
  data,
  refresh,
  copy,
  review,
}: {
  data: Workspace;
  refresh: () => Promise<Workspace>;
  copy: (task: Task) => Copy;
  review: () => void;
}) {
  const { t, i18n } = useTranslation();
  const today = hotelDate();
  const [day, setDay] = useState(today),
    [departure, setDeparture] = useState(addDay(today)),
    [room, setRoom] = useState("");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [cancel, setCancel] = useState(0);
  const [year, month] = day.split("-").map(Number);
  const first = new Date(Date.UTC(year, month - 1, 1, 6));
  const days = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const fmt = (value: Date, options: Intl.DateTimeFormatOptions) =>
    value.toLocaleString(i18n.language, { ...options, timeZone: zone });
  const roomLabel = (id: number) =>
    t("Room") + " " + data.rooms.find((r) => r.id === id)?.room_number;
  const stays = (date: string) =>
    data.bookings.filter((b) => b.arrival <= date && date < b.departure);
  const schedule = stays(day);
  const [guest, setGuest] = useState("");
  const request = useRef({ key: "", id: "" });
  const conflict = data.bookings.some(
    (b) =>
      b.room_id === Number(room) && b.arrival < departure && b.departure > day,
  );
  const entries = [
    ...data.events.map((e) => ({
      date: e.created_at,
      label: roomLabel(e.room_id) + " · " + t(statusText[e.status]),
    })),
    ...data.tasks.flatMap((task) => {
      const label = roomLabel(task.room_id) + " · " + copy(task).title;
      const result = [
        { date: task.created_at, label: t("New task") + " · " + label },
      ];
      if (task.completed_at)
        result.push({
          date: task.completed_at,
          label: t("Completed") + " · " + label,
        });
      return result;
    }),
    ...data.messages
      .filter((m) => m.guest_name)
      .map((m) => ({
        date: m.created_at,
        label:
          t("Guest message") +
          " · " +
          m.guest_name +
          " · " +
          t("Room") +
          " " +
          m.room_number,
      })),
  ]
    .map((e) => ({ ...e, day: hotelDate(new Date(e.date)) }))
    .sort((a, b) => b.date.localeCompare(a.date));
  const activity = entries.filter((e) => e.day === day);
  function pick(key: string) {
    setDay(key);
    setDeparture(addDay(key));
    setRoom("");
    setGuest("");
    setError("");
    setCancel(0);
  }
  function changeMonth(delta: number) {
    pick(hotelDate(new Date(Date.UTC(year, month - 1 + delta, 1, 6))));
  }
  async function save(id?: number) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      if (id) await api("/bookings/" + id + "/cancel", {});
      else {
        const key = JSON.stringify([room, day, departure, guest]);
        if (request.current.key !== key)
          request.current = { key, id: crypto.randomUUID() };
        await api("/bookings", {
          room_id: Number(room),
          arrival: day,
          departure,
          guest,
          request_id: request.current.id,
        });
      }
      request.current = { key: "", id: "" };
      setGuest("");
      setRoom("");
      setCancel(0);
      await refresh();
      void play("done");
    } catch (err) {
      setError(errorText(err));
      await refresh().catch(() => {});
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="calendar form-stack">
      <div className="spread">
        <button
          className="icon-btn"
          data-cue="page"
          aria-label={t("Previous")}
          onClick={() => changeMonth(-1)}
        >
          <ChevronLeft size={18} />
        </button>
        <b>{fmt(first, { month: "long", year: "numeric" })}</b>
        <button
          className="icon-btn"
          data-cue="page"
          aria-label={t("Next")}
          onClick={() => changeMonth(1)}
        >
          <ChevronRight size={18} />
        </button>
      </div>
      <div className="month-grid">
        {Array.from({ length: 7 }, (_, i) => (
          <small key={i}>
            {fmt(new Date(Date.UTC(2026, 0, 4 + i, 6)), { weekday: "short" })}
          </small>
        ))}
        {Array.from({ length: days }, (_, i) => {
          const key = day.slice(0, 8) + String(i + 1).padStart(2, "0");
          return (
            <button
              key={key}
              type="button"
              style={
                i === 0 ? { gridColumnStart: first.getUTCDay() + 1 } : undefined
              }
              aria-label={key}
              aria-pressed={key === day}
              aria-current={key === today ? "date" : undefined}
              onClick={() => pick(key)}
            >
              {(i + 1).toLocaleString(i18n.language)}
              {(entries.some((e) => e.day === key) ||
                stays(key).length > 0) && <i />}
            </button>
          );
        })}
      </div>
      <div className="spread">
        <b>
          {fmt(at(day), { day: "numeric", month: "long", year: "numeric" })}
        </b>
        <button className="text-btn" onClick={() => pick(today)}>
          {t("Today")}
        </button>
      </div>
      <div className="form-stack">
        {day === today && (
          <small>
            {t("Occupied")} ·{" "}
            {data.rooms
              .filter((r) => r.status === "occupied")
              .map((r) => r.room_number)
              .join(", ") || "0"}
          </small>
        )}
        <div className="heading-icon">
          <BedDouble size={18} />
          <b>
            {t("Booked rooms")} · {schedule.length}
          </b>
        </div>
        {schedule.length === 0 && <small>{t("No bookings")}</small>}
        {schedule.map((b) => (
          <div className="spread booking" key={b.id}>
            <div>
              <b>
                {roomLabel(b.room_id)}
                {b.guest && " · " + b.guest}
              </b>
              <br />
              <small>
                {b.arrival} → {b.departure}
              </small>
            </div>
            {data.user.role === "manager" && b.arrival >= today && (
              <button
                className="text-btn"
                disabled={busy}
                onClick={() =>
                  cancel === b.id ? void save(b.id) : setCancel(b.id)
                }
              >
                {t(cancel === b.id ? "Confirm" : "Cancel booking")}
              </button>
            )}
          </div>
        ))}
        {day >= today && data.user.role === "manager" && (
          <form
            className="form-stack"
            onSubmit={(e) => {
              e.preventDefault();
              void save();
            }}
          >
            <div className="form-row">
              <label>
                {t("Room number")}
                <select
                  required
                  aria-label={t("Room number")}
                  value={room}
                  onChange={(e) => setRoom(e.target.value)}
                >
                  <option value="">{t("Select room")}</option>
                  {data.rooms.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.room_number}
                      {schedule.some((s) => s.room_id === r.id)
                        ? " · " + t("Already booked")
                        : ""}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("Check-out date")}
                <input
                  type="date"
                  min={addDay(day)}
                  value={departure}
                  onChange={(e) => setDeparture(e.target.value)}
                  required
                />
              </label>
            </div>
            <label>
              {t("Guest name (optional)")}
              <input
                maxLength={60}
                value={guest}
                onChange={(e) => setGuest(e.target.value)}
              />
            </label>
            {conflict && <small>{t("Already booked")}</small>}
            <button className="secondary" disabled={busy || !room}>
              <Plus size={16} />
              {t(conflict ? "Send for review" : "Book room")}
            </button>
          </form>
        )}
        {error && (
          <p role="alert" className="error-inline">
            {t(error)}
            {error === "Booking sent for review" && (
              <button className="text-btn" onClick={review}>
                {t("Booking review")} <span aria-hidden="true">→</span>
              </button>
            )}
          </p>
        )}
      </div>
      {day <= today && (
        <section className="activity">
          <b>{t("History")}</b>
          {!activity.length && (
            <p>
              <small>{t("No recorded activity")}</small>
            </p>
          )}
          {activity.map((e, i) => (
            <div key={i}>
              <small>
                {fmt(new Date(e.date), { hour: "2-digit", minute: "2-digit" })}
              </small>
              <span>{e.label}</span>
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
