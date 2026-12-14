export type Kind = "cleaning" | "request" | "complaint" | "note";
export type Page = "Home" | "Rooms" | "Requests" | "Complaints";
export type Staff = { id: number; name: string; role: string };
export type Room = {
  id: number;
  room_number: number;
  floor: number;
  status: "occupied" | "dirty" | "ready";
  assigned_cleaner_id: number | null;
  version: number;
};
export type Copy = { title: string; description: string };
export type Task = Copy & {
  id: number;
  type: Kind;
  room_id: number;
  guest_request_id: number | null;
  priority: string;
  assigned_to: string;
  status: "pending" | "completed" | "cancelled";
  turnover: boolean;
  created_at: string;
  completed_at: string | null;
  translations: Record<string, Copy> | null;
};
export type Message = {
  id: number;
  guest_name: string | null;
  room_number: number | null;
  original_message: string;
  ai_processing_status: string;
  reason: string | null;
  created_at: string;
};
export type BookingReview = {
  id: number;
  room_number: number;
  reason: string;
  created_at: string;
  details: {
    arrival?: string;
    departure?: string;
    guest?: string;
    existing_guest?: string;
    existing_arrival?: string;
    existing_departure?: string;
    event_id?: string;
    type?: string;
    occurred_at?: string;
  };
};
export type Workspace = {
  today: string;
  booking_reviews: BookingReview[];
  hotel: { name: string; demo: boolean };
  user: Staff;
  staff: Staff[];
  rooms: Room[];
  tasks: Task[];
  messages: Message[];
  events: { room_id: number; status: Room["status"]; created_at: string }[];
  bookings: {
    id: number;
    room_id: number;
    arrival: string;
    departure: string;
    guest: string | null;
  }[];
};
export type Dialog =
  | {
      view:
        | "calendar"
        | "assistant"
        | "settings"
        | "notifications"
        | "tasks"
        | "newTask"
        | "staff";
    }
  | { view: "room"; id: number }
  | { view: "task"; id: number }
  | { view: "review"; id: number };
export const statusText = {
  occupied: "Occupied",
  dirty: "Dirty",
  ready: "Ready",
};
export const kindText: Record<Kind, string> = {
  cleaning: "Cleaning",
  request: "Request",
  complaint: "Complaint",
  note: "Note",
};
export const roleText: Record<string, string> = {
  cleaner: "Cleaner",
  manager: "Manager",
  maintenance: "Maintenance",
  staff: "Staff",
};
export const titleCase = (v: string) => v.charAt(0).toUpperCase() + v.slice(1);
export const initials = (name: string) =>
  name
    .split(/\s+/)
    .map((s) => s[0])
    .slice(0, 2)
    .join("");
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(path: string, data?: unknown): Promise<T> {
  const response = await fetch(
    "/api" + path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: { "content-type": "application/json", "x-butler": "1" },
          body: JSON.stringify(data),
        },
  );
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new ApiError(
      response.status,
      typeof problem.detail === "string"
        ? problem.detail
        : "Check the details and try again.",
    );
  }
  return response.json() as Promise<T>;
}
export function errorText(error: unknown) {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}
export type Outcome = { room?: Room; undo?: string };
export type Flash = { text: string; undo?: string; error?: boolean };
