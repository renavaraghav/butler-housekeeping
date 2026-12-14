import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import {
  BedDouble,
  CheckCheck,
  Check,
  ChevronRight,
  Clock3,
  Plus,
  Trash2,
  UserRound,
} from "lucide-react";
import {
  kindText,
  titleCase,
  type Kind,
  type Message,
  type Task,
  type Workspace,
  type Copy,
} from "./data";
import { Empty, KindIcon } from "./ui";

export type TaskCopy = (task: Task) => Copy;
export type Draft = {
  room_id: number;
  type: Kind;
  title: string;
  description: string;
  assigned_to: string;
  priority: string;
  language: string;
};
export function TaskList({
  tasks,
  data,
  copy,
  open,
  compact = false,
}: {
  tasks: Task[];
  data: Workspace;
  copy: TaskCopy;
  open: (id: number) => void;
  compact?: boolean;
}) {
  const { t, i18n } = useTranslation();
  if (!tasks.length) return <Empty>{t("No matching tasks.")}</Empty>;
  return (
    <div className={"task-list " + (compact ? "compact" : "")}>
      {tasks.map((task) => {
        const text = copy(task);
        return (
          <button
            className={
              "task-card " + (task.status === "completed" ? "finished" : "")
            }
            onClick={() => open(task.id)}
            key={task.id}
          >
            <span className={"type-icon " + task.type}>
              <KindIcon kind={task.type} />
            </span>
            <span className="task-main">
              <b>{text.title}</b>
              {!compact && (
                <span className="task-description">{text.description}</span>
              )}
              <span className="task-meta">
                <span>
                  {t("Room")}{" "}
                  {data.rooms.find((r) => r.id === task.room_id)?.room_number}
                </span>
                <i /> <span>{t(task.assigned_to)}</span>
              </span>
              {!compact && (
                <span className="task-extra">
                  <span className={"priority " + task.priority}>
                    {t(titleCase(task.priority))}
                  </span>
                  {new Date(
                    task.completed_at || task.created_at,
                  ).toLocaleString(i18n.language, {
                    dateStyle: "medium",
                    timeStyle: "short",
                  })}
                </span>
              )}
            </span>
            <span className={"task-state " + task.status}>
              {task.status === "completed" ? (
                <Check size={14} />
              ) : task.status === "pending" ? (
                <i />
              ) : null}
              {(!compact || task.status === "cancelled") &&
                t(titleCase(task.status))}
            </span>
            <ChevronRight className="row-chevron" size={15} />
          </button>
        );
      })}
    </div>
  );
}

export function TaskFilters({
  data,
  copy,
  open,
}: {
  data: Workspace;
  copy: TaskCopy;
  open: (id: number) => void;
}) {
  const { t } = useTranslation();
  const [filter, setFilter] = useState<Kind | "all">("all");
  return (
    <>
      <div className="filter-tabs">
        {(
          [
            ["all", "All"],
            ["request", "Requests"],
            ["complaint", "Complaints"],
            ["cleaning", "Cleaning"],
            ["note", "Notes"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            aria-pressed={filter === id}
            onClick={() => setFilter(id)}
          >
            {t(label)}
          </button>
        ))}
      </div>
      <TaskList
        tasks={data.tasks.filter((x) => filter === "all" || x.type === filter)}
        data={data}
        copy={copy}
        open={open}
      />
    </>
  );
}

export function TaskDetails({
  task,
  data,
  copy,
  complete,
  busy,
}: {
  task: Task;
  data: Workspace;
  copy: TaskCopy;
  complete: () => void;
  busy: boolean;
}) {
  const { t, i18n } = useTranslation();
  const source = data.messages.find((m) => m.id === task.guest_request_id);
  return (
    <div className="form-stack">
      <div className="task-detail-title">
        <span className={"type-icon " + task.type}>
          <KindIcon kind={task.type} />
        </span>
        <span>{t(kindText[task.type])}</span>
      </div>
      <h3 className="detail-title">{copy(task).title}</h3>
      <p className="prose">{copy(task).description}</p>
      <dl className="metadata">
        <div>
          <dt>
            <BedDouble />
            {t("Room")}
          </dt>
          <dd>{data.rooms.find((r) => r.id === task.room_id)?.room_number}</dd>
        </div>
        <div>
          <dt>
            <UserRound />
            {t("Assigned to")}
          </dt>
          <dd>{t(task.assigned_to)}</dd>
        </div>
        <div>
          <dt>{t("Priority")}</dt>
          <dd className={"priority " + task.priority}>
            {t(titleCase(task.priority))}
          </dd>
        </div>
        <div>
          <dt>
            <Clock3 />
            {t("Created at")}
          </dt>
          <dd>{new Date(task.created_at).toLocaleString(i18n.language)}</dd>
        </div>
        <div>
          <dt>
            <CheckCheck />
            {t("Task")}
          </dt>
          <dd>{t(titleCase(task.status))}</dd>
        </div>
        {task.completed_at && (
          <div>
            <dt>{t("Completed at")}</dt>
            <dd>{new Date(task.completed_at).toLocaleString(i18n.language)}</dd>
          </div>
        )}
      </dl>
      {source && (
        <div className="original">
          <small>
            {t("Original guest message")}
            {source.guest_name && " · " + source.guest_name}
          </small>
          <p>{source.original_message}</p>
        </div>
      )}
      {task.status === "pending" && (
        <button
          className="primary"
          data-cue="confirm"
          disabled={busy}
          onClick={complete}
        >
          <Check size={17} />
          {t(task.turnover ? "Mark as cleaned" : "Mark complete")}
        </button>
      )}
    </div>
  );
}

export function TaskForm({
  data,
  kind,
  busy,
  review,
  submit,
}: {
  data: Workspace;
  kind: Kind;
  busy: boolean;
  review?: Message;
  submit: (items: Draft[]) => void;
}) {
  const { t, i18n } = useTranslation();
  const blank = (): Draft => ({
    room_id:
      data.rooms.find((room) => room.room_number === review?.room_number)?.id ??
      0,
    type: kind,
    title: "",
    description: "",
    assigned_to: kind === "complaint" ? "Maintenance" : "Housekeeping",
    priority: "normal",
    language: i18n.language,
  });
  const [items, setItems] = useState<Draft[]>([blank()]);
  const patch = (index: number, values: Partial<Draft>) =>
    setItems((current) =>
      current.map((item, i) => (i === index ? { ...item, ...values } : item)),
    );
  const save = (e: FormEvent) => {
    e.preventDefault();
    submit(items);
  };
  return (
    <form className="form-stack" onSubmit={save}>
      {review && (
        <div className="original">
          <small>{t("Original guest message")}</small>
          <p>{review.original_message}</p>
        </div>
      )}
      {items.map((item, i) => (
        <fieldset className="draft form-stack" key={i}>
          {items.length > 1 && (
            <div className="spread">
              <b>
                {t("Task")} {i + 1}
              </b>
              <button
                className="icon-btn"
                type="button"
                aria-label={t("Remove")}
                onClick={() => setItems(items.filter((_, j) => j !== i))}
              >
                <Trash2 size={15} />
              </button>
            </div>
          )}
          <div className="form-row">
            <label>
              {t("Room number")}
              <select
                required
                value={item.room_id || ""}
                onChange={(e) => patch(i, { room_id: Number(e.target.value) })}
              >
                <option value="">{t("Select room")}</option>
                {data.rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.room_number}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Type")}
              <select
                value={item.type}
                onChange={(e) =>
                  patch(i, {
                    type: e.target.value as Kind,
                    assigned_to:
                      e.target.value === "complaint"
                        ? "Maintenance"
                        : "Housekeeping",
                  })
                }
              >
                {Object.entries(kindText).map(([k, v]) => (
                  <option value={k} key={k}>
                    {t(v)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label>
            {t("Title")}
            <input
              required
              maxLength={140}
              value={item.title}
              onChange={(e) => patch(i, { title: e.target.value })}
            />
          </label>
          <label>
            {t("Description")}
            <textarea
              required
              rows={2}
              maxLength={1000}
              value={item.description}
              onChange={(e) => patch(i, { description: e.target.value })}
            />
          </label>
          <div className="form-row">
            <label>
              {t("Assigned to")}
              <select
                value={item.assigned_to}
                onChange={(e) => patch(i, { assigned_to: e.target.value })}
              >
                {[
                  "Housekeeping",
                  "Maintenance",
                  "Front desk",
                  ...data.staff.map((s) => s.name),
                ].map((name) => (
                  <option key={name} value={name}>
                    {t(name)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Priority")}
              <select
                value={item.priority}
                onChange={(e) => patch(i, { priority: e.target.value })}
              >
                {["low", "normal", "high"].map((p) => (
                  <option key={p} value={p}>
                    {t(titleCase(p))}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </fieldset>
      ))}
      {review && items.length < 16 && (
        <button
          className="secondary"
          type="button"
          onClick={() => setItems([...items, blank()])}
        >
          <Plus size={16} />
          {t("Add another item")}
        </button>
      )}
      <button disabled={busy} className="primary">
        {t(busy ? "Please wait…" : review ? "Finish review" : "Create task")}
      </button>
    </form>
  );
}
