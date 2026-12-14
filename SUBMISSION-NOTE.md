# Butler housekeeping board

I built Butler around the two questions I’d want answered at the start of a shift. Which rooms need cleaning, and which guests are waiting?

The Rooms view groups all ten rooms by status, with today’s arrivals first within each group. The floor view stays available for staff walking a corridor. Checkout creates one cleaning task in the same database transaction that makes the room dirty. Completing that task makes the room ready. Other requests and maintenance issues stay open independently.

I used React and TypeScript for the phone interface, and FastAPI with SQLite for a small, persistent backend. The booking API checks event IDs and timestamps. Conflicts go to a manager for review. I tested the four sample updates, concurrent bookings, and the full room cycle.

I used Codex to help build the application, iterate on the UI, draft translations and write tests. I used Qwen to classify common requests in advance. Butler can combine those checked results for familiar wording, including the towels and skip-cleaning example. A small local model checks new equipment faults, supply requests and cleaning preferences against clues in the guest’s language. A larger model handles uncertain and mixed messages. The server validates the room and the model output before creating tasks. Staff can review the original text when classification fails.

The demo accepts a first name and a configured room. Before using it in a hotel I’d verify guests against active stays, connect the booking feed to the hotel’s reservation system, and evaluate the model with multilingual examples reviewed by hotel staff. Local inference speed depends on available hardware.
