# Butler exercise checklist

Compared with the [Butler engineering internship brief](https://heybutler.io/join/intern-exercise#build). This is a local review build. The demo hotel and all benchmark cases are fictional.

| Requirement | Status | How to verify |
| --- | --- | --- |
| Board grouped by occupied, dirty and ready | Complete locally | Open [Rooms](http://127.0.0.1:5173/demo) from the lobby, then switch between By status and By floor. |
| Room details, cleaner assignment, checkout and marking cleaned | Complete locally | Open a tile. The manager can also check a guest into a ready room. |
| Phone experience and UI states | Complete locally | Browser tests cover widths of 320, 390, 768 and 1280 pixels. Empty, loading, error, retry and review states are implemented. Visual taste is for the reviewer to judge. |
| Backend and persistent data | Complete locally | FastAPI and SQLite provide the board. The test hotel starts with 10 rooms including 101–103. Browser tests restart the API and check the records and session. |
| Checkout → dirty → cleaning task → ready | Complete locally | Checkout and task creation share a transaction. Cleaning completes that task. Other requests and complaints stay open. |
| LLM request processing and manual review | Complete locally | In the guest portal, use Asha and room 102. Try the example below. In the staff assistant omit the room and send “Please bring water.” to test manual review. |
| Duplicate and late events | Stretch goal complete | [Four original events](backend/tests/events.jsonl) leave 101 dirty with one cleaning task and 102 occupied. The duplicate is harmless. The late checkout is flagged without changing 102. |
| Priority for guests arriving today | Stretch goal complete | Schedule an arrival today in the calendar. That room moves to the front of its status group. |
| Tests, demo video under five minutes, short note | Prepared locally | [Tests](backend/tests), [walkthrough](demo/Butler-local-demo.mp4), [decisions, next steps and AI use](SUBMISSION-NOTE.md). |
| Public link without setup, available for at least two weeks | Deployment verification pending | The local demo has one-click access. Check the hosted database, model connectivity and two-week availability before sharing the public demo. |
| Reply to the assignment email | Pending | No email sent. Confirm the deadline from the original receipt date. |

## What happens to a message

> Can I have extra towels, and please skip cleaning today.

For a valid selected room, this creates a pending housekeeping request and a separate note. The original stays available. The local path reuses Qwen-generated, checked classifications for recognized clauses and supplies all eight localized versions. For unfamiliar or qualified text, the full message goes to Qwen. Unclear or invalid output goes to the staff review queue. A write receipt confirms only that the message has been saved.

## Additional requirements and limits

- Password-free guest access, the staff inbox, eight interface languages, animated themes, sounds, room keys, date history and planned stays are implemented. The guest demo accepts any configured room and first name. Real reservation verification and an external booking feed are outside this exercise.
- Overlapping reservations and stale changes produce a manager review. A manager can keep the original booking or assign the new stay to an available room.
- The five-second goal is additional to the exercise. The [local API benchmark](local-ai/check_latency.py) submitted eight unfamiliar messages, one per language, alternating staff and guest endpoints with an empty application cache. All eight produced pending tasks with the expected type, room, team and original wording in **0.57–0.84 seconds** on the final run. Earlier runs informed prompt and language detection changes. These examples measure regression performance. Timings end when the workspace API sees the task. A separate staff screen checks every 2.5 seconds while active. Translation into another staff language can take additional time.
- The [24-message diagnostic](local-ai/check_unfamiliar.py) measures the smaller model's acceptance decisions. It correctly handled 14 and deferred 10 for full extraction, including ambiguous and mixed inputs. Deferred messages are excluded from the fast results. The larger CPU model can take tens of seconds. Current tests cover specific examples and cannot guarantee every unfamiliar request will finish within five seconds.
- Regression coverage includes a three-intent message in each of eight input languages paired with all eight display languages. These are curated cases. Unseen wording, translation quality and hardware load still affect results.

See [the README](README.md) for reproducible commands. The browser tests and timing script use separate SQLite databases.

