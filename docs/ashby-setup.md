# Ashby API key setup

An Ashby **admin** creates the key: **Admin → Integrations → API Keys → New API key**. Name it something like `Shortlist Desk – <your name>`.

## Permissions

| Permission | Why | Required? |
|---|---|---|
| **Jobs: Read** | List your jobs and read their postings (job description) | Yes |
| **Candidates: Read** | Applications, candidate profiles, resume files | Yes |
| **Candidates: Write** | Move an application to the next stage (Advance) and add notes (Reject comment) | For write-back |
| **Interviews: Read** | List every stage of the interview plan, so you can pick a target stage nobody is in yet | Recommended |

Without **Candidates: Write**, run with `--dry-run`. Decisions then stay local, and you can export them as CSV.

Without **Interviews: Read**, the "Advance to" list only shows stages where at least one synced application currently sits. That's usually fine: Application Review and the next screening stage are almost always occupied.

After saving the key under **Settings**, click **Save & test connections**. The app checks each capability and tells you which permission is missing.

## What Shortlist Desk writes to Ashby

The app writes to Ashby only when you press a key:

- **Y (Advance):** `application.changeStage`. It only touches *active* applications that sit *earlier* in the interview plan than your target stage. **U (Undo)** moves them back, if nobody has moved them since.
- **N (Reject) with a comment:** `candidate.createNote`, containing your exact text, with notifications off. The Ashby API cannot delete notes, so undo does not remove a note.

It never archives candidates, sends emails or changes jobs. Every write is appended to `actions.log` in the project folder.

## Rate limits

Ashby rate-limits API keys. The client backs off and retries automatically on HTTP 429. A first sync of ~800 applicants takes a few minutes.
