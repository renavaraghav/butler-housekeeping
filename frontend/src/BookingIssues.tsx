import { useState } from "react";
import { CalendarClock } from "lucide-react";
import { useTranslation } from "react-i18next";
import {
  api,
  errorText,
  statusText,
  type Workspace,
  type BookingReview,
} from "./data";
import { play } from "./sounds";

type Props = { data: Workspace; refresh: () => Promise<Workspace> };
function BookingCard({
  data,
  refresh,
  issue,
}: { issue: BookingReview } & Props) {
  const { t, i18n } = useTranslation();
  const [room, setRoom] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const d = issue.details;
  const current = data.rooms.find((r) => r.room_number === issue.room_number);
  const canMove =
    issue.reason === "Already booked" && d.arrival && d.arrival >= data.today;
  const available = data.rooms.filter(
    (r) =>
      !data.bookings.some(
        (b) =>
          b.room_id === r.id &&
          b.arrival < (d.departure ?? "") &&
          b.departure > (d.arrival ?? ""),
      ),
  );
  async function resolve() {
    setBusy(true);
    setError("");
    try {
      await api("/booking-reviews/" + issue.id + "/resolve", {
        room_id: room ? Number(room) : null,
      });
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
    <article className="issue form-stack">
      <div>
        <b>
          {t("Room")} {issue.room_number} · {t(issue.reason)}
        </b>
        {current && <p>{t(statusText[current.status])}</p>}
        <small>
          {new Date(issue.created_at).toLocaleString(i18n.language)}
        </small>
      </div>
      {d.arrival && (
        <div>
          {d.existing_arrival && (
            <p>
              <b>{t("Booked rooms")}</b> · {d.existing_guest}{" "}
              {d.existing_arrival} → {d.existing_departure}
            </p>
          )}
          <p>
            <b>{t("Request")}</b> · {d.guest} {d.arrival} → {d.departure}
          </p>
        </div>
      )}
      {d.type && (
        <p>
          {t(d.type === "checkin" ? "Check guest in" : "Check guest out")}{" "}
          {d.event_id && " · " + d.event_id}
          {d.occurred_at && (
            <>
              <br />
              {new Date(d.occurred_at).toLocaleString(i18n.language)}
            </>
          )}
        </p>
      )}
      {data.user.role === "manager" && (
        <>
          {canMove && (
            <label>
              {t("Reassign room")}
              <select
                value={room}
                onChange={(e) => setRoom(e.target.value)}
                disabled={busy}
              >
                <option value="">{t("Keep current record")}</option>
                {available.map((r) => (
                  <option key={r.id} value={r.id}>
                    {t("Room")} {r.room_number}
                  </option>
                ))}
              </select>
            </label>
          )}
          {error && (
            <p className="error-inline" role="alert">
              {t(error)}
            </p>
          )}
          <button className="secondary" onClick={resolve} disabled={busy}>
            {t(
              busy
                ? "Please wait…"
                : room
                  ? "Reassign room"
                  : "Keep current record",
            )}
          </button>
        </>
      )}
    </article>
  );
}
export function BookingIssues(props: Props) {
  const { t } = useTranslation();
  return (
    <section className="form-stack">
      <h3 className="heading-icon mini-heading">
        <CalendarClock size={19} />
        {t("Booking review")} · {props.data.booking_reviews.length}
      </h3>
      {props.data.booking_reviews.map((issue) => (
        <BookingCard key={issue.id} issue={issue} {...props} />
      ))}
    </section>
  );
}
