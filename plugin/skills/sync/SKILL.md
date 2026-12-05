---
name: sync
description: Apply Shortlist Desk decisions that are still queued (stage moves and reject comments) to Ashby, after the user confirms. Only needed when decisions were made while the desk wasn't signed in to Ashby. Use when the user says to sync, push or apply their Shortlist Desk decisions.
---

# Apply queued Shortlist Desk decisions to Ashby

When the desk is signed in to Ashby, **Y** and **N** go to Ashby immediately and nothing is queued. A queue only builds up if decisions were made while it wasn't signed in. These are real changes to the user's Ashby account, so **show them and get a clear yes first**.

`SD` = `uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk`

1. **Find what's queued.** Run `SD projects` and pick the project. Then run `SD pending <slug>`. If the list is empty, say Ashby is in sync and stop.
2. **Confirm.** Summarize the actions:
   - moves: "Name: From → To";
   - notes: "Name: '<note text>'".
   Ask the user to confirm.
3. **Apply.** Pick one route:
   - **Easiest:** if `SD status` shows Ashby as `mcp` or `api`, the desk applies them itself. Start it if it isn't running (`SD --no-browser`), then `POST <desk URL>/api/p/<slug>/apply-queued`. Or the user clicks the "queued Ashby updates" badge in the desk.
   - **Through Claude's own Ashby connector:**
     - **move:** `change_application_stage` with `applicationId` and `stageId = to_stage_id`. Never archive anyone.
     - **note:** `add_note_to_candidate` with `candidateId` and `noteText` set to the note exactly as written.
     Then run `SD applied <slug> <id> …` for the actions that succeeded.
4. **Report.** Say what was applied and list any failures. Failed actions stay queued.
