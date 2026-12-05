# Connecting Ashby

## Recommended: Sign in with Ashby (no API key)

In the desk, go to **Settings → Sign in with Ashby** and approve access on Ashby's page.
- **How it connects.** The desk talks to Ashby's official MCP server (`https://mcp.ashbyhq.com/mcp/v1`) as you, using OAuth with PKCE.
- **What it sees.** Exactly what your Ashby account can see.
- **Where tokens live.** Locally, in `~/.shortlist-desk/secrets.json`. **Sign out** deletes them; Ashby keeps the grant until you revoke it there.
- **If sign-in says the MCP isn't enabled:** an Ashby admin turns on the MCP server beta under **Admin → Organization Setup → Opt In Features**.

**One difference:** Ashby's MCP doesn't serve original files. The desk shows Ashby's extracted resume text exactly as Ashby stores it, with a link to the original file in Ashby. To see original PDFs inside the desk, use an API key as well.

## Optional: an API key (adds original resume files)

An Ashby **admin** creates the key: **Admin → Integrations → API Keys → New API key**. Name it something like `Shortlist Desk – <your name>`. When both are set, the key is used.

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
