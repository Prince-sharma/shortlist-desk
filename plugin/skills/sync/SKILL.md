---
name: sync
description: Apply the Ashby updates queued in Shortlist Desk (advancing candidates to the next stage, adding reject comments as notes) through the Ashby MCP, after the user confirms. Use when the user says to sync, push or apply their Shortlist Desk decisions to Ashby.
---

# Sync Shortlist Desk decisions to Ashby

Decisions made in a project that Claude screened are **queued**, not sent. This skill applies them through the Ashby MCP. These are real changes to the user's Ashby account, so **always show them and get a clear yes first**.

`SD` = `uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk`

1. **Pick the project.** Run `SD projects` and pick the one the user means. If there's more than one candidate project, ask.
2. **List the queue.** Run `SD pending <slug>`. Each action is one of:
   - `{"type": "move", "application_id", "candidate_name", "job", "from_stage", "to_stage", "to_stage_id"}`
   - `{"type": "note", "candidate_id", "candidate_name", "note"}`
   If the list is empty, say Ashby is already in sync and stop.
3. **Show and confirm.** Show a compact summary:
   - moves: "Name: From → To";
   - notes: "Name: '<note text>'".
   Ask the user to confirm. If they exclude some actions, leave those queued.
4. **Apply each confirmed action** with the Ashby MCP:
   - **move:** `change_application_stage` with `applicationId` and `stageId = to_stage_id`. Never archive anyone, and never pass `archiveReasonId`.
   - **note:** `add_note_to_candidate` with `candidateId` and `noteText` set to the note **exactly as written**.
5. **Record what went through.** Collect the ids of the actions that succeeded and run `SD applied <slug> <id> <id> …`.
6. **Report.** Say how many moves and notes were applied, and list any failures with the reason. Failed actions stay queued for next time.
