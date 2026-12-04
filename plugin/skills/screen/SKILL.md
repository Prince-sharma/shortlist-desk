---
name: screen
description: Screen applicants for an Ashby job against criteria the user describes in plain language, then open a local review desk to go through them one by one. Uses the Ashby MCP to read the pipeline and Haiku subagents to screen resumes; no API keys needed. Use when the user wants to shortlist, screen, rank or triage applicants or resumes for a job in Ashby.
---

# Screen an Ashby job with Shortlist Desk

You will read one or more Ashby jobs' applicants through the **Ashby MCP**, screen every resume against a rubric built from the user's criteria using **Haiku subagents**, and load the results into **Shortlist Desk**, a local review app. The user then reviews candidates one by one. Their decisions are queued and applied to Ashby only through the `sync` skill, after they confirm.

The user makes every hiring decision. You order and explain; you never advance, reject or archive anyone yourself.

Throughout, `SD` means this command (requires [uv](https://docs.astral.sh/uv/)):

```bash
uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk
```

## 0. Preflight

1. **Ashby MCP.** You need Ashby tools named like `get_candidate`, `filter_records`, `get_record_details` and `get_interview_plan` (any server prefix). If they're missing:
   - Claude Code with this plugin: the plugin bundles a server called `ashby`. Ask the user to run `/mcp`, pick **ashby** and sign in with their Ashby account.
   - Claude desktop / claude.ai: ask them to add the **Ashby** connector (Settings → Connectors, or https://claude.com/connectors/ashby).
   - Otherwise: `claude mcp add --transport http ashby https://mcp.ashbyhq.com/mcp/v1`, then `/mcp` to sign in.
   - If sign-in says the MCP isn't enabled, an Ashby admin must turn on the MCP server beta under **Admin → Organization Setup → Opt In Features**.
   Stop until the tools are available.
2. **uv.** Run `command -v uvx`. If it's missing, ask the user before installing it: `curl -LsSf https://astral.sh/uv/install.sh | sh` (macOS/Linux) or `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"` (Windows).
3. **Workspace.** Run `SD workspace` to get the workspace folder (default `~/.shortlist-desk`). The working folder for this job is `<workspace>/inbox/<job-slug>/`, with subfolders `resumes/`, `candidates/` and `extract/`.

## 1. Pick the job

Call `filter_records` with `objectType: "job"`, filter `{"operator":"equals","field":"status","value":"Open"}` and `resultMode: "summary"`. Show the titles and let the user choose. They may choose several jobs that share the same criteria.

## 2. Get the criteria and the job description

- Ask the user who they don't want to miss, in their own words: must-haves, strong pluses, what doesn't matter. Don't ask again if they've already said.
- For the job description: `filter_records` with `objectType: "job_posting"` and a filter on the job id, then `get_record_details` with `entityType: "job_posting"`. Use the description text.

## 3. Draft the rubric with the user

Turn the criteria and job description into **8–16 concrete signals that can be judged from a resume alone**:

- Every criterion the user stated becomes at least one signal, phrased their way, weight 2–3, listed first. Add JD signals they didn't mention at weight 1–2.
- Each signal has a `key` (snake_case), a `label` (2–4 words, ≤30 characters), a `description` (what counts, with example employers, schools or achievements), a `weight` (3 = core, 2 = strong plus, 1 = nice to have) and `required` (true only if the user says it's mandatory).
- **Never** create signals about age, gender, ethnicity, religion, nationality, marital status, disability, photos, names or proxies for them.

Show the rubric as a table and let the user edit it before you continue.

## 4. Choose where "Advance" moves people

Call `get_interview_plan` with the job id. Keep every stage's `id`, `title` and order. Suggest the stage right after the one most applicants sit in (usually after Application Review), and confirm it with the user.

## 5. List the applicants

Call `filter_records` with `objectType: "application"`, filter `{"operator":"and","filters":[{"operator":"equals","field":"job_id","value":"<job id>"},{"operator":"equals","field":"status","value":"Active"}]}` and `resultMode: "summary"`. Follow `nextCursor` until `hasMore` is false. Ask first whether the user wants every active applicant or only one stage, such as Application Review; if one stage, add a filter on it.

Write one line per application to `applications.jsonl`. Append each page with a shell heredoc so you don't rewrite the file:

```json
{"application_id": "...", "candidate_id": "...", "candidate_name": "...", "job_id": "...", "job_title": "...", "stage_id": "...", "stage_title": "..."}
```

Then write `project.json`:

```json
{"name": "<job title>", "jobs": [{"id": "...", "title": "..."}], "criteria": "<the user's words>",
 "job_description": "<text>", "rubric": [ ...signals... ], "recall": "high",
 "stages": [{"id": "...", "title": "...", "order": 3}], "advance_stage": {"id": "..."}}
```

## 6. Screen every resume with Haiku subagents

Split the unique candidate ids into batches of about 15 and screen them in parallel, about 5 subagents at a time:

- With this plugin installed, use the **`shortlist-desk:resume-screener`** agent.
- Otherwise, spawn a general subagent with **model `haiku`** and give it the instructions from https://raw.githubusercontent.com/Prince-sharma/shortlist-desk/main/plugin/agents/resume-screener.md.

Each prompt contains the absolute working-folder path and the batch's candidate ids, nothing else.

When all batches finish, compare `ls extract | wc -l` with the number of candidates and re-run any missing ids once. Report how many have no resume on file.

## 7. Load the desk and hand over

1. Run `SD import <working folder>`. It validates everything, checks claimed prompt injections against the resume text, and prints the project slug and counts.
2. Start the desk in the background with `SD --no-browser`. It prints the URL and picks a free port if 8770 is busy. Open the URL for the user with `open <url>` on macOS, `xdg-open` on Linux, or `start` on Windows, or give it to them.
3. Tell them how to review:
   - The queue is ranked by the rubric. Press **Y** to advance, **N** to reject with a comment, **M** for maybe, **U** to undo and **F** for plain-language search.
   - Advances and comments are **queued**, not sent. When they're done, they say "sync my decisions", which runs the `sync` skill.

Never paste resume contents into the chat. Refer to candidates by name and rank.
