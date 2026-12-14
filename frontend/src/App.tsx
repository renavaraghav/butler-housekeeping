import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { useTranslation } from "react-i18next";
import {
  ArrowUpRight,
  BedDouble,
  Bell,
  BrushCleaning,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  DoorOpen,
  House,
  Inbox,
  ListChecks,
  LoaderCircle,
  LogOut,
  MessageSquare,
  MessagesSquare,
  Plus,
  Send,
  Sparkles,
  UserRoundPlus,
  Volume2,
  VolumeX,
  Wrench,
  X,
} from "lucide-react";
import {
  ApiError,
  api,
  errorText,
  initials,
  roleText,
  statusText,
  titleCase,
  type Workspace,
  type Task,
  type Room,
  type Page,
  type Dialog,
  type Flash,
  type Outcome,
  type Copy,
  type Message,
} from "./data";
import { Brand, Empty, LanguageSelect, Modal, StatusIcon } from "./ui";
import { Login } from "./Login";
import { RoomBoard, RoomKey } from "./RoomBoard";
import { ThemeButton } from "./Theme";
import { Calendar } from "./Calendar";
import { BookingIssues } from "./BookingIssues";
import { clickSound, play, setSoundEnabled } from "./sounds";
import { TaskList, TaskDetails, TaskFilters, TaskForm } from "./TaskViews";

const navigation = [
  { name: "Home", Icon: House },
  { name: "Rooms", Icon: BedDouble },
  { name: "Requests", Icon: MessageSquare },
  { name: "Complaints", Icon: CircleAlert },
] as const;
const validPage = (): Page =>
  navigation.find((n) => n.name.toLowerCase() === window.location.hash.slice(1))
    ?.name ?? "Home";

export default function App() {
  const { t, i18n } = useTranslation();
  const [data, setData] = useState<Workspace | null>(null),
    [boot, setBoot] = useState(true),
    [bootError, setBootError] = useState("");
  const [page, setPage] = useState<Page>(validPage),
    [floor, setFloor] = useState(1),
    [dialog, setDialog] = useState<Dialog | null>(null);
  const [busy, setBusy] = useState(false),
    [flash, setFlash] = useState<Flash | null>(null),
    [formError, setFormError] = useState("");
  const [sound, setSound] = useState(
    () => localStorage.getItem("butler-sound") !== "off",
  );
  const [motion, setMotion] = useState<{ id: number; action: string } | null>(
    null,
  );
  const [statusFilter, setStatusFilter] = useState("all");
  const [mode, setMode] = useState(() => localStorage.getItem("butler-theme"));
  const [guestText, setGuestText] = useState(""),
    [guestRoom, setGuestRoom] = useState(""),
    [processing, setProcessing] = useState(false),
    [messageError, setMessageError] = useState(""),
    [lastMessage, setLastMessage] = useState<number | null>(null);
  const messageId = useRef(crypto.randomUUID()),
    sequence = useRef(0),
    inFlight = useRef(false);
  const [translationRetry, setTranslationRetry] = useState(0),
    [translationError, setTranslationError] = useState(false);
  const [liveError, setLiveError] = useState("");
  const knownReviews = useRef<Set<number> | null>(null);
  const refresh = useCallback(async () => {
    const id = ++sequence.current;
    const workspace = await api<Workspace>("/workspace");
    if (id === sequence.current) {
      setData(workspace);
      setLiveError("");
    }
    return workspace;
  }, []);
  const start = useCallback(async () => {
    setBoot(true);
    setBootError("");
    const demo = location.pathname.replace(/\/$/, "") === "/demo";
    try {
      if (demo) await api("/auth/demo", {});
      await refresh();
    } catch (e) {
      if (demo || !(e instanceof ApiError && e.status === 401))
        setBootError(errorText(e));
    } finally {
      setBoot(false);
    }
  }, [refresh]);
  useEffect(() => {
    void start();
  }, [start]);
  useEffect(() => {
    const update = () => {
      setPage(validPage());
      setDialog(null);
      setStatusFilter("all");
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  const signedIn = data?.user.id;
  const waiting = data?.messages.some(
    (m) => m.ai_processing_status === "processing",
  );
  const lastReply = data?.messages.find(
    (m) => m.id === lastMessage,
  )?.ai_processing_status;
  const heard = useRef<number | null>(null);
  useEffect(() => {
    if (
      !lastMessage ||
      !lastReply ||
      lastReply === "processing" ||
      heard.current === lastMessage
    )
      return;
    heard.current = lastMessage;
    void play(lastReply === "review" ? "review" : "reply");
  }, [lastMessage, lastReply]);
  const [seen, setSeen] = useState(0);
  const guestKey = "butler-inbox-" + signedIn;
  useEffect(
    () => setSeen(Number(localStorage.getItem(guestKey) || 0)),
    [guestKey],
  );
  useEffect(() => {
    if (dialog?.view !== "notifications" || !data) return;
    const newest = data.messages.find((m) => m.guest_name)?.id ?? 0;
    setSeen(newest);
    localStorage.setItem(guestKey, String(newest));
  }, [dialog, data, guestKey]);
  useEffect(() => {
    messageId.current = crypto.randomUUID();
    knownReviews.current = null;
    setProcessing(false);
    setGuestText("");
    setGuestRoom("");
    setLastMessage(null);
    setMessageError("");
  }, [signedIn]);
  useEffect(() => {
    if (!data) return;
    const ids = data.messages
      .filter((m) => m.guest_name || m.ai_processing_status === "review")
      .map((m) => m.id)
      .concat((data.booking_reviews ?? []).map((issue) => -issue.id));
    const previous = knownReviews.current;
    if (
      previous &&
      !processing &&
      ids.some((id) => !previous.has(id) && id !== lastMessage)
    ) {
      void play("notify");
    }
    knownReviews.current = new Set(ids);
  }, [data, processing, lastMessage]);
  useEffect(() => {
    if (!signedIn) return;
    const sync = () => {
      if (document.visibilityState === "visible" && !inFlight.current)
        void refresh().catch((e) => {
          if (e instanceof ApiError && e.status === 401) {
            setData(null);
            setDialog(null);
          } else setLiveError(errorText(e));
        });
    };
    const timer = window.setInterval(sync, waiting ? 900 : 2500);
    document.addEventListener("visibilitychange", sync);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", sync);
    };
  }, [signedIn, refresh, waiting]);
  useEffect(() => {
    if (flash) {
      const timer = setTimeout(() => setFlash(null), flash.undo ? 15000 : 6000);
      return () => clearTimeout(timer);
    }
  }, [flash]);
  useEffect(() => {
    if (motion) {
      const timer = setTimeout(() => setMotion(null), 950);
      return () => clearTimeout(timer);
    }
  }, [motion]);

  // Seeded text is in the UI catalog. User-authored text keeps its source and gets cached translations per language.
  const missing =
    data?.tasks
      .filter((task) => task.translations && !task.translations[i18n.language])
      .map((x) => x.id)
      .join(",") ?? "";
  useEffect(() => {
    let active = true;
    setTranslationError(false);
    const lang = i18n.language;
    async function load() {
      for (const id of missing.split(",").filter(Boolean)) {
        try {
          const translated = await api<Copy>(
            "/tasks/" + id + "/translate/" + lang,
            {},
          );
          if (!active) return;
          setData(
            (old) =>
              old && {
                ...old,
                tasks: old.tasks.map((task) =>
                  task.id === +id
                    ? {
                        ...task,
                        translations: {
                          ...task.translations,
                          [lang]: translated,
                        },
                      }
                    : task,
                ),
              },
          );
          // The updated missing set restarts this effect with the remaining records.
          return;
        } catch {
          if (active) setTranslationError(true);
          return;
        }
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [i18n.language, missing, translationRetry]);
  const copy = (task: Task): Copy =>
    task.translations?.[i18n.language] ??
    (task.translations
      ? task
      : { title: t(task.title), description: t(task.description) });
  const open = (d: Dialog) => {
    setFormError("");
    setFlash(null);
    setDialog(d);
  };
  const close = () => {
    setDialog(null);
    setFormError("");
  };
  const go = (p: Page, filter: "all" | "pending" = "all") => {
    setPage(p);
    setFlash((current) => (current?.undo ? current : null));
    setDialog(null);
    setStatusFilter(filter);
    const hash = "#" + p.toLowerCase();
    if (location.hash !== hash) history.pushState(null, "", hash);
    window.scrollTo({ top: 0 });
  };
  const run = async (fn: () => Promise<void>) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setFormError("");
    try {
      await fn();
    } catch (e) {
      const msg = errorText(e);
      setFormError(msg);
      setFlash({ text: msg, error: true });
      if (e instanceof ApiError && e.status === 409)
        await refresh().catch(() => {});
      if (e instanceof ApiError && e.status === 401) {
        setData(null);
        setDialog(null);
      }
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };
  const mutate = (
    path: string,
    body: unknown,
    notice: string,
    dismiss = true,
  ) =>
    run(async () => {
      await api(path, body);
      if (dismiss) close();
      await refresh();
      setFlash({ text: notice });
    });
  const roomAction = (room: Room, action: string) =>
    run(async () => {
      const result = await api<Outcome>(
        "/rooms/" + room.id + "/status/" + action,
        { version: room.version },
      );
      await refresh();
      setFloor(room.floor);
      close();
      setMotion({ id: room.id, action });
      void play(
        action === "clean"
          ? "clean"
          : action === "checkin"
            ? "key"
            : action === "checkout"
              ? "checkout"
              : "tidy",
      );
      setFlash({ text: "Room updated", undo: result.undo });
    });
  const complete = (task: Task) =>
    run(async () => {
      const result = await api<Outcome>("/tasks/" + task.id + "/complete", {});
      await refresh();
      close();
      if (result.room) {
        setFloor(result.room.floor);
        setMotion({ id: result.room.id, action: "clean" });
        play("clean");
      } else play("done");
      setFlash({ text: "Task completed", undo: result.undo });
    });
  const editGuestDraft = () => {
    messageId.current = crypto.randomUUID();
    setMessageError("");
    setLastMessage(null);
  };
  const submitGuest = async (e: FormEvent) => {
    e.preventDefault();
    if (processing || !guestText.trim()) return;
    const clientId = messageId.current;
    void play("send");
    setProcessing(true);
    setLastMessage(null);
    setMessageError("");
    try {
      const result = await api<Message>("/messages?defer=true", {
        text: guestText,
        room_number: guestRoom ? Number(guestRoom) : null,
        language: i18n.language,
        client_id: clientId,
      });
      if (clientId !== messageId.current) return;
      setLastMessage(result.id);
      messageId.current = crypto.randomUUID();
      setProcessing(false);
      setGuestText("");
      setGuestRoom("");
      setFlash({ text: "Message saved" });
      await refresh().catch((e) => setLiveError(errorText(e)));
    } catch (error) {
      if (clientId === messageId.current) {
        setMessageError(errorText(error));
        setFlash({ text: errorText(error), error: true });
      }
    } finally {
      if (clientId === messageId.current) setProcessing(false);
    }
  };
  if (boot || bootError)
    return (
      <main className="boot">
        <Brand />
        {bootError ? (
          <>
            <p role="alert">{t(bootError)}</p>
            <button className="primary" onClick={() => void start()}>
              {t("Retry")}
            </button>
          </>
        ) : (
          <>
            <LoaderCircle className="spin" />
            <p>{t("Loading your workspace…")}</p>
          </>
        )}
      </main>
    );
  if (!data)
    return (
      <Login
        enter={(workspace, demo) => {
          setData(workspace);
          setPage("Home");
          history.replaceState({}, "", demo ? "/demo#home" : "/login#home");
        }}
      />
    );
  const pending = data.tasks.filter((task) => task.status === "pending"),
    reviews = data.messages.filter((m) => m.ai_processing_status === "review");
  const selectedRoom =
    dialog?.view === "room" ? data.rooms.find((r) => r.id === dialog.id) : null;
  const selectedTask =
    dialog?.view === "task"
      ? data.tasks.find((task) => task.id === dialog.id)
      : null;
  const selectedReview =
    dialog?.view === "review" ? reviews.find((m) => m.id === dialog.id) : null;
  const assistantResult = lastMessage
    ? data.messages.find((m) => m.id === lastMessage)
    : null;
  const heading =
    mode === "morning"
      ? "Good morning!"
      : mode
        ? "Good evening!"
        : new Date().getHours() < 12
          ? "Good morning!"
          : new Date().getHours() < 18
            ? "Good afternoon!"
            : "Good evening!";
  const sectionType = page === "Complaints" ? "complaint" : "request";
  const guestInbox = data.messages.filter(
    (m) => m.guest_name && m.ai_processing_status !== "review",
  );
  const bookingIssues = data.booking_reviews ?? [];
  const reviewCount = reviews.length + bookingIssues.length;
  const badge = reviewCount + guestInbox.filter((m) => m.id > seen).length;
  const arrivals = new Set(
    data.bookings.filter((b) => b.arrival === data.today).map((b) => b.room_id),
  );
  const onTask = (id: number) => open({ view: "task", id });
  const listProps = { data, copy, open: onTask };
  const board = (
    <RoomBoard
      key={page}
      arrivals={arrivals}
      rooms={data.rooms}
      open={(r) => open({ view: "room", id: r.id })}
      all={page === "Home" ? () => go("Rooms") : undefined}
      floor={floor}
      setFloor={setFloor}
      animation={motion}
    />
  );
  const stats = [
    {
      label: "Total rooms",
      value: data.rooms.length,
      Icon: BedDouble,
      tone: "mint",
      click: () => go("Rooms"),
    },
    {
      label: "Needs cleaning",
      value: data.rooms.filter((r) => r.status === "dirty").length,
      Icon: BrushCleaning,
      tone: "amber",
      click: () => go("Rooms"),
    },
    {
      label: "Pending requests",
      value: pending.filter((t) => t.type === "request").length,
      Icon: MessageSquare,
      tone: "blue",
      click: () => go("Requests", "pending"),
    },
    {
      label: "Open complaints",
      value: pending.filter((t) => t.type === "complaint").length,
      Icon: CircleAlert,
      tone: "coral",
      click: () => go("Complaints", "pending"),
    },
  ];
  const modalTitle =
    dialog?.view === "calendar"
      ? t("Calendar")
      : selectedRoom
        ? t("Room") + " " + selectedRoom.room_number
        : dialog?.view === "task"
          ? t("Task details")
          : dialog?.view === "tasks"
            ? t("Shift tasks")
            : dialog?.view === "review"
              ? t("Review message")
              : dialog?.view === "newTask"
                ? t("New task")
                : dialog?.view === "staff"
                  ? t("Create staff account")
                  : dialog?.view === "settings"
                    ? t("Profile")
                    : dialog?.view === "notifications"
                      ? t("Notifications")
                      : "Butler AI";
  return (
    <div className="app-shell" onClickCapture={clickSound}>
      <header className="topbar">
        <div className="nav-inner">
          <button
            className="brand-button"
            aria-label="Butler"
            onClick={() => go("Home")}
          >
            <Brand hotel={data.hotel.name} />
          </button>
          <nav className="main-nav" aria-label={t("Menu")}>
            {navigation.map(({ name, Icon }) => (
              <button
                key={name}
                data-cue={
                  {
                    Home: "lobby",
                    Rooms: "rooms",
                    Requests: "request",
                    Complaints: "complaint",
                  }[name]
                }
                className={page === name ? "selected" : ""}
                aria-current={page === name ? "page" : undefined}
                onClick={() => go(name)}
              >
                <span className="nav-symbol">
                  <Icon size={19} />
                </span>
                <span>{t(name)}</span>
              </button>
            ))}
            <button
              className="assistant-orb"
              aria-label={t("Guest assistant")}
              onClick={() => open({ view: "assistant" })}
            >
              {processing ? (
                <LoaderCircle className="spin" size={25} />
              ) : (
                <Sparkles size={25} />
              )}
            </button>
          </nav>
          <div className="nav-right">
            <button
              className="desktop-ai"
              onClick={() => open({ view: "assistant" })}
              aria-haspopup="dialog"
            >
              {processing ? (
                <LoaderCircle className="spin" size={17} />
              ) : (
                <Sparkles size={17} />
              )}
              Butler AI
            </button>
            <button
              className="icon-btn notify-btn"
              aria-label={t("Notifications")}
              onClick={() => open({ view: "notifications" })}
            >
              <Bell size={19} />
              {badge > 0 && <i>{badge}</i>}
            </button>
            <button
              className="profile-btn"
              aria-label={t("Profile")}
              onClick={() => open({ view: "settings" })}
            >
              <span className="avatar">{initials(data.user.name)}</span>
              <ChevronDown size={13} />
            </button>
          </div>
        </div>
      </header>
      <main className={page === "Home" ? "workspace lobby" : "workspace"}>
        {(liveError || translationError) && (
          <div className="error-inline spread" role="alert">
            {t(liveError || "Something went wrong. Please try again.")}
            <button
              className="text-btn"
              onClick={() => {
                setTranslationRetry((n) => n + 1);
                void refresh().catch((e) => setLiveError(errorText(e)));
              }}
            >
              {t("Retry")}
            </button>
          </div>
        )}
        {page === "Home" ? (
          <>
            <section className="welcome">
              <h1>
                {t(heading)}
                <ThemeButton onMode={setMode} />
              </h1>
              <button
                className="date"
                data-cue="page"
                onClick={() => open({ view: "calendar" })}
                aria-label={t("Calendar")}
              >
                <CalendarDays size={14} />
                {new Date().toLocaleDateString(i18n.language, {
                  weekday: "long",
                  month: "long",
                  day: "numeric",
                  timeZone: "Asia/Kolkata",
                })}
                <ChevronDown size={14} />
              </button>
            </section>
            <div className="stats">
              {stats.map(({ label, value, Icon, tone, click }) => (
                <button key={label} className={"stat " + tone} onClick={click}>
                  <span className="stat-icon">
                    <Icon size={24} strokeWidth={2.3} />
                  </span>
                  <span className="stat-label">{t(label)}</span>
                  <b className="count-bubble">
                    {value.toLocaleString(i18n.language)}
                    <span className="bubble-action">
                      <ArrowUpRight size={14} strokeWidth={2.7} />
                    </span>
                  </b>
                </button>
              ))}
            </div>
            {board}
            <section className="panel shifts">
              <div className="section-head">
                <div className="heading-icon">
                  <span className="section-icon">
                    <ListChecks size={21} />
                  </span>
                  <h2>{t("Shift tasks")}</h2>
                </div>
                <button
                  className="text-btn"
                  onClick={() => open({ view: "tasks" })}
                >
                  {t("View all")}
                  <ArrowUpRight size={15} />
                </button>
              </div>
              <TaskList {...listProps} tasks={pending.slice(0, 3)} compact />
            </section>
            <section
              className="assistant-panel"
              aria-label={t("Guest assistant")}
            >
              <button
                className="assistant-launch"
                onClick={() => open({ view: "assistant" })}
              >
                <span className="quick-icon">
                  <Sparkles size={20} />
                </span>
                <span>{t("New message")}</span>
              </button>
              <button
                className="inbox-link"
                onClick={() => open({ view: "notifications" })}
              >
                <span className="quick-icon">
                  <Inbox size={20} />
                </span>
                {t("Manual review")}
                {reviewCount > 0 && <b>{reviewCount}</b>}
              </button>
            </section>
          </>
        ) : page === "Rooms" ? (
          <>
            <div className="page-heading">
              <h1>{t("Rooms")}</h1>
              <button
                className="secondary"
                onClick={() => open({ view: "tasks" })}
              >
                <ListChecks size={17} />
                {t("View tasks")}
              </button>
            </div>
            {board}
            <section className="panel below">
              <div className="section-head">
                <div className="heading-icon">
                  <span className="section-icon">
                    <BrushCleaning size={19} />
                  </span>
                  <h2>{t("Needs cleaning")}</h2>
                </div>
              </div>
              <TaskList
                {...listProps}
                tasks={pending
                  .filter((x) => x.turnover)
                  .sort(
                    (a, b) =>
                      Number(arrivals.has(b.room_id)) -
                      Number(arrivals.has(a.room_id)),
                  )}
              />
            </section>
          </>
        ) : (
          <>
            <div className="page-heading">
              <h1>{t(page)}</h1>
              <button
                className="primary"
                onClick={() => open({ view: "newTask" })}
              >
                <Plus size={17} />
                {t(page === "Requests" ? "New request" : "New complaint")}
              </button>
            </div>
            <section className="panel records">
              <div className="section-head">
                <div className="heading-icon">
                  <span className="section-icon">
                    {page === "Requests" ? (
                      <MessagesSquare size={19} />
                    ) : (
                      <Wrench size={19} />
                    )}
                  </span>
                  <h2>
                    {t(
                      page === "Requests"
                        ? "Guest requests"
                        : "Guest complaints",
                    )}
                  </h2>
                </div>
              </div>
              <div className="filter-tabs">
                {["all", "pending", "completed"].map((s) => (
                  <button
                    key={s}
                    aria-pressed={statusFilter === s}
                    onClick={() => setStatusFilter(s)}
                  >
                    {t(titleCase(s))}
                  </button>
                ))}
              </div>
              <TaskList
                {...listProps}
                tasks={data.tasks.filter(
                  (task) =>
                    task.type === sectionType &&
                    (statusFilter === "all" || task.status === statusFilter),
                )}
              />
            </section>
          </>
        )}
      </main>
      {dialog && (
        <Modal
          key={dialog.view}
          title={modalTitle}
          close={close}
          wide={dialog.view === "tasks"}
        >
          {formError && (
            <p role="alert" className="error-inline">
              {t(formError)}
            </p>
          )}
          {dialog.view === "calendar" && (
            <Calendar
              data={data}
              copy={copy}
              refresh={refresh}
              review={() => open({ view: "notifications" })}
            />
          )}
          {selectedRoom && (
            <div className="form-stack">
              <div className={"room-summary " + selectedRoom.status}>
                <RoomKey number={selectedRoom.room_number} />
                <div>
                  <span className="tile-eyebrow">
                    {t("Floor")} {selectedRoom.floor}
                  </span>
                  <h3>{selectedRoom.room_number}</h3>
                </div>
                <span className="status-pill">
                  <StatusIcon status={selectedRoom.status} />
                  {t(statusText[selectedRoom.status])}
                </span>
              </div>
              <label>
                {t("Assigned cleaner")}
                <select
                  aria-label={t("Assign cleaner")}
                  value={selectedRoom.assigned_cleaner_id ?? ""}
                  disabled={busy}
                  onChange={(e) =>
                    void mutate(
                      "/rooms/" + selectedRoom.id + "/assign",
                      {
                        version: selectedRoom.version,
                        cleaner_id: e.target.value
                          ? Number(e.target.value)
                          : null,
                      },
                      "Saved",
                      false,
                    )
                  }
                >
                  <option value="">{t("Unassigned")}</option>
                  {data.staff
                    .filter((s) => s.role === "cleaner")
                    .map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                </select>
              </label>
              {selectedRoom.status === "ready" &&
                data.user.role === "manager" && (
                  <button
                    className="primary"
                    data-cue="confirm"
                    disabled={busy}
                    onClick={() => void roomAction(selectedRoom, "checkin")}
                  >
                    <DoorOpen size={17} />
                    {t("Check guest in")}
                  </button>
                )}
              <button
                className={
                  selectedRoom.status === "ready" ? "secondary" : "primary"
                }
                data-cue="confirm"
                disabled={busy}
                onClick={() =>
                  void roomAction(
                    selectedRoom,
                    { occupied: "checkout", dirty: "clean", ready: "tidy" }[
                      selectedRoom.status
                    ],
                  )
                }
              >
                {selectedRoom.status === "occupied" ? (
                  <DoorOpen size={17} />
                ) : (
                  <BrushCleaning size={17} />
                )}
                {t(
                  {
                    occupied: "Check guest out",
                    dirty: "Mark as cleaned",
                    ready: "Mark dirty",
                  }[selectedRoom.status],
                )}
              </button>
              <details className="room-tasks" open>
                <summary>
                  {t("View tasks")}
                  <span>
                    {
                      data.tasks.filter((x) => x.room_id === selectedRoom.id)
                        .length
                    }
                  </span>
                </summary>
                <TaskList
                  {...listProps}
                  compact
                  tasks={data.tasks.filter(
                    (x) => x.room_id === selectedRoom.id,
                  )}
                />
              </details>
            </div>
          )}
          {selectedTask && (
            <TaskDetails
              data={data}
              task={selectedTask}
              copy={copy}
              busy={busy}
              complete={() => void complete(selectedTask)}
            />
          )}
          {dialog.view === "tasks" && (
            <>
              <TaskFilters {...listProps} />
              <button
                className="secondary full below"
                onClick={() => open({ view: "newTask" })}
              >
                <Plus size={16} />
                {t("New task")}
              </button>
            </>
          )}
          {dialog.view === "newTask" && (
            <TaskForm
              data={data}
              kind={sectionType}
              busy={busy}
              submit={(items) => void mutate("/tasks", items[0], "Saved")}
            />
          )}
          {selectedReview && (
            <TaskForm
              data={data}
              kind="request"
              review={selectedReview}
              busy={busy}
              submit={(items) =>
                void mutate(
                  "/reviews/" + selectedReview.id,
                  { items },
                  "Added to the task list.",
                )
              }
            />
          )}
          {dialog.view === "notifications" && (
            <div className="form-stack">
              {bookingIssues.length > 0 && (
                <BookingIssues data={data} refresh={refresh} />
              )}
              <h3 className="mini-heading">
                {t("Guest messages awaiting review")}
              </h3>
              {!reviews.length ? (
                <Empty>{t("No pending reviews.")}</Empty>
              ) : (
                reviews.map((m) => (
                  <button
                    className="review-card"
                    key={m.id}
                    onClick={() => open({ view: "review", id: m.id })}
                  >
                    <span className="eyebrow">
                      {t("Review required")}
                      {m.guest_name && " · " + m.guest_name}
                      {m.room_number && ` · ${t("Room")} ${m.room_number}`}
                    </span>
                    <b>{m.original_message}</b>
                    <small>
                      {new Date(m.created_at).toLocaleString(i18n.language)}
                    </small>
                    <span className="text-btn">
                      {t("Review message")}
                      <ChevronRight size={14} />
                    </span>
                  </button>
                ))
              )}
            </div>
          )}
          {dialog.view === "notifications" && guestInbox.length > 0 && (
            <section className="form-stack guest-inbox">
              <h3 className="mini-heading">{t("Guest messages")}</h3>
              {guestInbox.map((m) => (
                <article key={m.id} className="original">
                  <b>
                    {m.guest_name} · {t("Room")} {m.room_number}
                  </b>
                  <p>{m.original_message}</p>
                  <small>
                    {new Date(m.created_at).toLocaleString(i18n.language)}
                  </small>
                  {m.ai_processing_status === "processing" ? (
                    <p>{t("Processing…")}</p>
                  ) : (
                    <TaskList
                      {...listProps}
                      tasks={data.tasks.filter(
                        (task) => task.guest_request_id === m.id,
                      )}
                      compact
                    />
                  )}
                </article>
              ))}
            </section>
          )}
          {dialog.view === "assistant" && (
            <div className="form-stack">
              <div className="assistant-hint">
                <Sparkles size={20} />
                <p>
                  {t("Classify requests, complaints and guest preferences.")}
                </p>
              </div>
              <form className="form-stack" onSubmit={submitGuest}>
                <label>
                  {t("Room number")}
                  <select
                    aria-label={t("Room number")}
                    value={guestRoom}
                    disabled={processing}
                    onChange={(e) => {
                      setGuestRoom(e.target.value);
                      editGuestDraft();
                    }}
                  >
                    <option value="">{t("Select room")}</option>
                    {data.rooms.map((room) => (
                      <option key={room.id} value={room.room_number}>
                        {t("Room")} {room.room_number}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("Guest message")}
                  <textarea
                    required
                    maxLength={2400}
                    value={guestText}
                    rows={4}
                    placeholder={t("Type or paste a guest message…")}
                    onChange={(e) => {
                      setGuestText(e.target.value);
                      editGuestDraft();
                    }}
                    disabled={processing}
                  />
                </label>
                {!guestRoom && (
                  <small>
                    {t("For example, Room 102 needs extra towels.")}
                  </small>
                )}
                {messageError && (
                  <p className="error-inline" role="alert">
                    {t(messageError)}
                  </p>
                )}
                <button
                  className="primary"
                  data-cue="confirm"
                  disabled={processing || !guestText.trim()}
                >
                  {processing ? (
                    <LoaderCircle className="spin" size={17} />
                  ) : (
                    <Send size={16} />
                  )}{" "}
                  {t(
                    processing
                      ? "Processing…"
                      : messageError
                        ? "Retry"
                        : "Process message",
                  )}
                </button>
              </form>
              {assistantResult && (
                <div className="assistant-result" role="status">
                  <b>
                    {t(
                      assistantResult.ai_processing_status === "review"
                        ? "Sent for manual review."
                        : assistantResult.ai_processing_status === "processing"
                          ? "Saved. Butler is checking the details. You can keep working."
                          : "Added to the task list.",
                    )}
                  </b>
                  {assistantResult.ai_processing_status === "review" ? (
                    <button
                      className="text-btn"
                      onClick={() =>
                        open({ view: "review", id: assistantResult.id })
                      }
                    >
                      {t("Review message")}
                      <ChevronRight size={14} />
                    </button>
                  ) : assistantResult.ai_processing_status === "processing" ? (
                    <p>{assistantResult.original_message}</p>
                  ) : (
                    <TaskList
                      {...listProps}
                      tasks={data.tasks.filter(
                        (x) => x.guest_request_id === assistantResult.id,
                      )}
                    />
                  )}
                </div>
              )}
              {!!data.messages.length && (
                <details className="history">
                  <summary>
                    {t("Guest messages")} ({data.messages.length})
                  </summary>
                  {data.messages.map((m) => (
                    <article key={m.id} className="original">
                      <small>
                        {m.room_number && `${t("Room")} ${m.room_number} · `}
                        {t(
                          m.ai_processing_status === "review"
                            ? "Review required"
                            : m.ai_processing_status === "processing"
                              ? "Processing…"
                              : "Added to the task list.",
                        )}
                      </small>
                      <p>{m.original_message}</p>
                      {m.ai_processing_status === "review" && (
                        <button
                          className="text-btn"
                          onClick={() => open({ view: "review", id: m.id })}
                        >
                          {t("Review message")}
                        </button>
                      )}
                    </article>
                  ))}
                </details>
              )}
            </div>
          )}
          {dialog.view === "settings" && (
            <div className="form-stack">
              <div className="profile-intro">
                <span className="avatar large">{initials(data.user.name)}</span>
                <div>
                  <h3>{data.user.name}</h3>
                  <p>
                    {t(roleText[data.user.role])} · {data.hotel.name}
                  </p>
                </div>
              </div>
              <div className="setting">
                <span>{t("Language")}</span>
                <LanguageSelect />
              </div>
              <a
                href="/guest"
                target="_blank"
                rel="noopener"
                className="text-btn"
              >
                {t("Guest login")} <ArrowUpRight size={16} />
              </a>
              <div className="setting">
                <span>{t("Sound effects")}</span>
                <button
                  className={"switch " + (sound ? "on" : "")}
                  role="switch"
                  aria-label={t("Sound effects")}
                  aria-checked={sound}
                  onClick={() => {
                    setSound(!sound);
                    setSoundEnabled(!sound);
                  }}
                >
                  {sound ? <Volume2 size={14} /> : <VolumeX size={14} />}
                  <i />
                </button>
              </div>
              {data.user.role === "manager" && (
                <button
                  className="secondary"
                  onClick={() => open({ view: "staff" })}
                >
                  <UserRoundPlus size={16} />
                  {t("Create staff account")}
                </button>
              )}
              <button
                className="text-btn logout"
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    await api("/auth/logout", {});
                    setData(null);
                    close();
                    setFlash(null);
                    setLastMessage(null);
                    setGuestText("");
                    history.replaceState({}, "", "/login");
                  })
                }
              >
                <LogOut size={16} />
                {t("Sign out")}
              </button>
            </div>
          )}
          {dialog.view === "staff" && (
            <StaffForm
              busy={busy}
              submit={(body) => void mutate("/staff", body, "Account created")}
            />
          )}
        </Modal>
      )}
      {flash && !dialog && (
        <div
          role={flash.error ? "alert" : "status"}
          className={"toast " + (flash.error ? "warning" : "")}
        >
          <span>
            {flash.error ? <CircleAlert size={17} /> : <Check size={17} />}
          </span>
          {t(flash.text)}
          {flash.undo && (
            <button
              data-cue="undo"
              disabled={busy}
              onClick={() =>
                void mutate("/undo/" + flash.undo, {}, "Room updated")
              }
            >
              {t("Undo")}
            </button>
          )}
          <button aria-label={t("Close")} onClick={() => setFlash(null)}>
            <X size={15} />
          </button>
        </div>
      )}
    </div>
  );
}

function StaffForm({
  busy,
  submit,
}: {
  busy: boolean;
  submit: (v: Record<string, unknown>) => void;
}) {
  const { t } = useTranslation();
  return (
    <form
      className="form-stack"
      onSubmit={(e) => {
        e.preventDefault();
        const values = Object.fromEntries(new FormData(e.currentTarget));
        submit({ ...values, phone: values.phone || null });
      }}
    >
      {(
        [
          ["name", "Name", "text"],
          ["email", "Email", "email"],
          ["phone", "Phone number", "tel"],
          ["password", "Password", "password"],
        ] as const
      ).map(([key, label, type]) => (
        <label key={key}>
          {t(label)}
          <input
            name={key}
            type={type}
            required={key !== "phone"}
            autoComplete={type === "password" ? "new-password" : "off"}
            minLength={key === "password" ? 10 : undefined}
            placeholder={
              key === "password" ? t("Minimum 10 characters") : undefined
            }
          />
        </label>
      ))}
      <label>
        {t("Role")}
        <select name="role">
          {Object.entries(roleText).map(([key, label]) => (
            <option key={key} value={key}>
              {t(label)}
            </option>
          ))}
        </select>
      </label>
      <button className="primary" disabled={busy}>
        {t("Create staff account")}
      </button>
    </form>
  );
}
