# Butler

A mobile-first housekeeping workspace for **The Marigold Hotel**, built for the Butler AI Engineering Internship Home Exercise.

**[Open the live demo](https://butler-housekeeping-xypz.onrender.com/demo)** · [Try the guest help agent](https://butler-housekeeping-xypz.onrender.com/guest) · [Watch the 1-minute walkthrough](demo/Butler-local-demo.mp4)

The live demo opens with one click and uses a fictional hotel. The first visit may take a moment while Render wakes up.

<table>
  <tr>
    <th scope="col">Laptop · Housekeeping lobby</th>
    <th scope="col">Phone · Room board</th>
  </tr>
  <tr>
    <td><a href="demo/live-laptop.png"><img src="demo/live-laptop.png" width="630" alt="Butler on a laptop showing the Marigold Hotel lobby, housekeeping summaries and staff navigation"></a></td>
    <td><a href="demo/live-phone.png"><img src="demo/live-phone.png" width="182" alt="Butler on a phone showing the room board grouped by dirty, ready and occupied status"></a></td>
  </tr>
</table>

[Exercise checklist](#exercise-checklist) · [Run locally](#run-locally) · [Tests](#tests-and-demo-recording) · [Submission note](SUBMISSION-NOTE.md)

## Exercise checklist

| Requirement | Where to try it |
| --- | --- |
| Ten rooms grouped by Occupied, Dirty and Ready | Open **Rooms**. The board includes 101, 102 and 103. Switch to **By floor** to browse the floor layout. |
| Room details, cleaner assignment and checkout | Open an occupied room. Choose a cleaner and check the guest out. The API makes the room dirty and creates one cleaning task. |
| Complete cleaning and make a room ready | Open a dirty room and select **Mark as cleaned**, or complete its turnover task. |
| Guest AI and manual review | In **Butler AI**, select room 102 and ask for extra towels and to skip cleaning. Check the request and note on the board. Send an unclear message to try **Manual review**. |
| Booking update stretch goals | [Run the sample events](#booking-review-and-updates) to verify duplicate and late updates. Today's arrivals are prioritized on the cleaning board. |

For local testing, open [the local demo](http://127.0.0.1:5173/demo), [staff login](http://127.0.0.1:5173/), or [API documentation](http://127.0.0.1:8000/docs).

### Guest access and staff notifications

Open [Guest login](http://127.0.0.1:5173/guest). Try **Asha** and **102**. Choose one of the eight languages and press **Open Help Agent**. A quick request sends immediately. Typing a custom message saves it before classification. A receipt confirms that the hotel received the message. Staff see new guest messages in the bell menu, with pending tasks or a manual review item. An active staff screen checks for updates every 2.5 seconds, every 0.9 seconds while a message is processing, and when returning to the tab.

For a side-by-side test, use a separate browser profile or private window for the guest. The guest page uses a write-only room token that lasts up to 12 hours and is invalidated on checkout. It does not authenticate the guest as staff. Guest login accepts any first name and any configured room in the seeded demo hotel. It does not verify a real reservation. The public demo and password-free guest page are intended for fictional data only.

### Appearance and calendar

The animated icon beside the greeting cycles through morning, evening and dark palettes with three sound cues. The preference is stored in this browser. The guest page also has appearance and sound controls.

Click the date on Home. Dots mark recorded activity or scheduled stays. Past dates show task creation, completion, guest messages and recorded room changes. Room status history starts when this version is installed. Managers can select a date, room and check-out date to reserve a stay. The arrival date is included and the departure date is excluded. Overlapping stays are blocked and the attempted booking is saved for review. Reservations can be cancelled before or on the arrival date. These plans leave current housekeeping status unchanged. Dates follow the hotel's India time zone.

## Run locally

Run the commands from the Butler project directory. Follow the installation steps below on a new machine.

Run this command from that directory to start both local models, the API and the frontend in hidden windows. Repeating it reuses healthy services.

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

For development with only the larger model, run these commands in three separate terminals from the project directory. Stop a foreground service with Ctrl+C.

```powershell
# Terminal 1 — local LLM
powershell -ExecutionPolicy Bypass -File .\local-ai\start.ps1

# Terminal 2 — backend
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 3 — frontend
cd frontend
npm.cmd run dev
```

| Service | Address |
| --- | --- |
| Demo | http://127.0.0.1:5173/demo |
| Guest Help Agent | http://127.0.0.1:5173/guest |
| Staff login | http://127.0.0.1:5173/ |
| FastAPI | http://127.0.0.1:8000/api/health |
| Interactive API reference | http://127.0.0.1:8000/docs |
| Local model health | http://127.0.0.1:8089/health |
| Small classifier health | http://127.0.0.1:8091/health |

Use the same hostname throughout a session so the session cookie is consistent. Background startup logs are in `data/logs`.

The seeded management login is `maya@marigold.example` with password `MarigoldDemo24!`. This account belongs to the fictional demo hotel. The manager can create staff accounts from **Profile → Create staff account**. New staff log in using their email or phone number and the password supplied by management.

## Install on another machine

Use Python 3.12 or newer, Node.js 22 or newer and Windows x64 for the bundled local model runner. The application itself uses portable Python and web dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm.cmd ci
cd ..
powershell -ExecutionPolicy Bypass -File .\local-ai\setup.ps1
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

The two model files total about 3.3 GB. Each Windows CPU runner uses four threads. Setup verifies the model and runtime hashes.

## AI configuration

Butler runs **Qwen3.5-4B** and **Qwen3.5-0.8B** on localhost through llama.cpp. Both run without a hosted API key.

The backend validates room numbers against the hotel on every submission, including cache hits. Each distinct submission creates its own pending work. A repeated client ID is safe to retry.

For common orders, Butler reuses [reviewed classifications](backend/common_routes.json) generated by Qwen from synthetic hotel messages. [Whole-clause matching](backend/common.py) accepts specific phrases and combinations, including the exercise example, with localized task text in all eight languages. Explicit quantities are kept. A match uses the stored type, team and priority without a new model call. To regenerate this data locally, run `.\.venv\Scripts\python.exe local-ai/build_catalog.py` with the model running and review the resulting classifications.

For new single-issue wording, [the small model](backend/rapid.py) checks equipment faults, supply deliveries and requests to skip cleaning. Butler looks for two supporting clues in the guest language. The model scores four possible actions including “other”. The selected action must agree with the clues and receive at least 60% of the four scores. This is a routing threshold. The task retains the original wording and the dashboard fetches a translation when the staff language differs.

Other messages, disagreements and small-model outages go to the larger model for full extraction. Single-room ASCII messages in English without urgency use compact typed arrays. Other cases use the multilingual schema. The backend validates both. Local in-memory caches expire on restart.

The original guest message is committed before inference and retained verbatim. Invalid output, absent or unknown room numbers, uncertainty, provider outages and incomplete responses create manual review items. The notification bell shows pending reviews. Staff can split a review into multiple tasks and assign each room, type, priority and team. Staff can close the assistant and keep working while the model processes a message. The local model timeout is seven minutes. Interrupted processing becomes reviewable after eight minutes when the workspace refreshes.

Generated task text is stored with its output language. Changing interface language translates user-authored task text through the server-side LLM and caches the translation. Seeded tasks and interface text use the eight i18next catalogs. Names and original guest messages retain their source text.

The Render demo uses Qwen 3.8 27B through Cloudflare Workers AI on the free plan. See [Render deployment](deploy/RENDER.md) for its server-side settings.

Staff submissions use `POST /api/messages?defer=true`. The app acknowledges the database save immediately, shows processing separately and plays the reply cue when the result arrives. Guest receipts likewise confirm delivery. These receipts do not imply that the work has been classified or completed. Run `.\.venv\Scripts\python.exe local-ai/check_latency.py --fresh` to time both the receipt and the committed results in a disposable local hotel. The [assignment checklist](ASSIGNMENT.md) records measured timings. A novel message can take longer than five seconds on the local CPU. Staff can inspect the original message if the model makes a mistake.

Open **Butler AI** beside the notification bell on desktop, or tap the center sparkle button on mobile. Select a room above the message box to send a request such as “Please bring extra towels.” The choice is saved separately from the original guest text and clears after submission. Conflicting room numbers go to manual review.

You can also leave the dropdown unselected and paste a message that already includes the room number, as in the example below.

> Room 102 needs extra towels. The AC is making a strange noise. Please skip cleaning today.

The expected result is a towel request, an AC complaint for Maintenance and a note to skip cleaning. Send “Please bring water.” to exercise manual review, then open the notification bell and assign a room. Use **Profile → Language** to change the interface independently of the guest’s message.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BUTLER_AI_PROVIDER` | `local` | The Render startup sets this to `workers_ai` |
| `BUTLER_LOCAL_AI_URL` | `http://127.0.0.1:8089/v1` | Server-side model endpoint |
| `BUTLER_LOCAL_MODEL` | `butler-local` | Local model alias |
| `BUTLER_FAST_LOCAL` | Enabled by `start.ps1` when the small model is available | Set the process variable to `0` before startup for the larger model alone |
| `BUTLER_DB_PATH` | `data/butler.sqlite3` | Persistent SQLite database location |
| `BUTLER_DEMO_PASSWORD` | `MarigoldDemo24!` | Demo manager password at first seeding |
| `BUTLER_SECURE_COOKIE` | `0` | Set `1` for HTTPS hosting |

The frontend receives session cookies and API data. Credentials stay in the backend environment.

## Room and task behavior

**Rooms → By status** groups the hotel into Dirty, Ready and Occupied. A clock marks scheduled arrivals today and those rooms come first within each group. **By floor** and the board on Home follow room number order. See the [mobile board](demo/Butler-mobile-rooms.png) and [desktop board](demo/Butler-rooms.png).

Exactly ten rooms are seeded once, spread across all three floors. Floor 1 has 101–106, floor 2 has 201–202, and floor 3 has 301–302. Each floor supports positions 1–8 with four tiles per page. Swipe the board or use its paging buttons. Unconfigured positions have an explicit label.

- **Occupied → Check guest out** changes the room to dirty and creates a pending turnover cleaning task in one transaction.
- **Dirty → Mark as cleaned** completes the turnover task and changes the room to ready together.
- **Ready → Check guest in** lets a manager mark the room occupied.
- **Ready → Mark dirty** creates another cleaning task if the room needs attention before check-in.
- Cleaner assignment updates the room and its pending turnover task.
- Independent requests, complaints and notes stay pending until staff explicitly complete them. Cleaning a room leaves other work open.
- Undo is offered after a status change. It restores the associated turnover state and is valid for 60 seconds, provided the room has had no intervening change.

Version checks reject stale updates. A partial unique SQLite index prevents duplicate open turnover tasks, including concurrent checkout attempts. Message submission IDs prevent duplicate tasks when a saved submission is retried. Staff accounts and all data access are scoped to a hotel.

## Booking review and updates

To try a conflict, click the date on Home and save a stay with a guest name. Choose the same room for overlapping dates, enter a different name and select **Send for review**. The first booking remains in place. Open **Notifications → Booking review** to compare the two stays. A manager can keep the current record or assign the new guest to a room with no overlapping reservation. Availability is checked again when saving. See the [review screen](demo/Butler-booking-review.png).

A manager session can also post a single event or an array of up to 100 events to `POST /api/booking-events` with the `X-Butler: 1` header. Each event has an `event_id`, `type` (checkin or checkout), `room` and timezone-aware `occurred_at`. The endpoint accepts updates directly. No external booking service is connected.

- Exact retries have no effect. Reusing an ID with changed data, a second check-in or an unknown room raises a review.
- An event at or before the most recent applied change goes to review and leaves the current state intact.
- An external check-in to a dirty room records the occupancy, cancels the pending turnover without recording a cleaning, and alerts management. Managers using the board must first confirm the room is clean.

Run the [exercise sample](backend/tests/events.jsonl) safely on a separate test database with `.\.venv\Scripts\python.exe -m pytest -q backend/tests/test_bookings.py`. Room 101 ends dirty with one cleaning task. Room 102 remains occupied after the late checkout.

## Design and implementation

React, TypeScript and Vite provide the frontend. Tailwind CSS and custom styles create softly raised cards with live count bubbles. DM Sans is bundled locally. Lucide icons and text labels distinguish sage, peach and grey room states. On phones the four summary cards stack above the room board, and the center button opens the guest assistant. Larger screens place the board and shift tasks beside the counts.

See the [mobile lobby](demo/Butler-mobile.png) and [desktop lobby](demo/Butler-desktop.png). Counts reflect the hotel state at capture time. Tap the pending requests or open complaints card to see only unfinished items. The four navigation choices remain available on mobile, with the assistant in the center.

Room tiles and details use a small inline SVG key with the live room number on the fob. Empty positions have no key. CSS brushing, sparkle and checkmark animations run after the backend confirms a change. Reduced-motion preferences suppress decorative movement. The 23 quiet WAV cues cover reception, keys, floors, navigation, housekeeping, message delivery, replies, alerts and theme changes. Playback begins only after interaction. Profile has a persistent sound toggle. Rebuild the assets with `python scripts/make_sounds.py`.

FastAPI, SQLAlchemy and Pydantic provide the backend. SQLite runs in WAL mode with foreign keys and transactional writes. Passwords are salted and hashed with scrypt. Sessions use expiring HttpOnly cookies, and write requests require a custom same-origin header.

The seed's hotel name, staff names and room distribution were chosen for the exercise. The standard room states remain `occupied`, `dirty` and `ready` in the database.

## Tests and demo recording

Run focused backend tests from the project directory.

```powershell
.\.venv\Scripts\python.exe -m pytest -q backend/tests
```

Build and run the browser suite. Chrome must be installed. The suite creates its own temporary database and server on port 8137.

```powershell
cd frontend
npm.cmd run build
cd ..
node scripts/browser-test.mjs
```

With the local model running, check fresh inference and record a walkthrough of the common three-part message.

```powershell
cd frontend
npx.cmd playwright install chromium ffmpeg
cd ..
.\.venv\Scripts\python.exe -m pip install imageio-ffmpeg
.\.venv\Scripts\python.exe local-ai/check_latency.py --fresh
.\.venv\Scripts\python.exe local-ai/check_latency.py --unseen
.\.venv\Scripts\python.exe local-ai/check_unfamiliar.py
node scripts/browser-test.mjs --record
.\.venv\Scripts\python.exe local-ai/check_languages.py
.\.venv\Scripts\python.exe local-ai/check_languages.py --native
```

The [walkthrough](demo/Butler-local-demo.mp4) shows demo access, the room cycle, the grouped board, conflicting bookings, request completion, the AI example, a new lamp complaint, manual review and language selection. The recording includes local feedback sounds and preserves the processing waits. Browser assertions also check viewport overflow at 320, 390, 768 and 1280 pixels and verify SQLite and session persistence through a backend restart.

## Deployment preparation

See the [short submission note](SUBMISSION-NOTE.md) for design decisions, AI use and next steps.

The production frontend builds to `frontend/dist`. When that directory exists at FastAPI startup, the backend serves it on the same origin, including `/demo`. Build the frontend before starting the production backend.

```powershell
cd frontend
npm.cmd run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

For a Linux VM, mount persistent storage at `BUTLER_DB_PATH`. To use Render Free with PostgreSQL and Workers AI, see [Render deployment](deploy/RENDER.md). Use a fresh database for the fictional demo hotel.

## AI tools used

chatgpt,Claude,Antigravity,Copilotassisted with implementation, localization, tests, prompt iteration and debugging. ImageGen created a hotel illustration for an earlier design. The current interface uses CSS and Lucide icons to adapt the supplied design reference. The WAV assets were synthesized locally. Runtime classification uses Qwen. Language and browser tests were used to correct observed extraction failures and verify the connected workflows.

