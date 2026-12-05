---
name: screen
description: Screen applicants for an Ashby job against criteria the user describes in plain language, then open a local review desk to go through them one by one. The desk signs in to Ashby itself (no API key) and screens with the user's Claude subscription; decisions go straight to Ashby. Use when the user wants to shortlist, screen, rank or triage applicants or resumes for a job in Ashby.
---

# Screen an Ashby job with Shortlist Desk

You set up **Shortlist Desk**, a local review app, and run the conversation; the user makes every decision.

- **Reading Ashby.** The desk signs in to Ashby's official MCP server as the user: one browser login, no API key.
- **Screening.** The desk screens resumes with the user's Claude subscription (Haiku). If the `claude` CLI isn't available, you screen with Haiku subagents instead.
- **Decisions.** In the desk, the user's **Y** (advance) and **N** (reject with a comment) go straight to Ashby.

Never advance, reject or archive anyone yourself, and never paste resume contents into the chat.

`SD` means: `uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk` (needs [uv](https://docs.astral.sh/uv/)).

## 0. Start the desk and connect Ashby

1. **Check for uv.** Run `command -v uvx`. If it's missing, ask before installing it: `curl -LsSf https://astral.sh/uv/install.sh | sh` (macOS/Linux) or `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"` (Windows).
2. **Start the desk** in the background: `SD --no-browser`. Read the `open:` line for the URL; it picks a free port if 8770 is taken. Call its origin `BASE`, e.g. `http://127.0.0.1:8770`. Keep it running.
3. **Connect Ashby.** Run `SD status`. If `"ashby"` is `"not connected"`:
   - Open `BASE/#/settings` for the user (`open` on macOS, `xdg-open` on Linux, `start` on Windows).
   - Ask them to click **Sign in with Ashby**, then **Approve** on Ashby's page. That's a one-time step.
   - If Ashby says the MCP isn't enabled, an Ashby admin turns on the MCP server beta under **Admin → Organization Setup → Opt In Features**.
   - Re-run `SD status` until it shows `"mcp"`. It shows `"api"` if they chose to paste an API key, which also brings the original resume files.
4. **Check the screening model.** `"llm_ready": true` with `"llm": "claude-code"` means the desk can screen with their Claude subscription. If `llm_ready` is false (no `claude` CLI on PATH), you'll use Haiku subagents in step 4.

All further calls go to the desk's local API with `curl -s` and `-H 'Content-Type: application/json'` for POSTs.

## 1. Pick the job

`GET BASE/api/jobs` returns the user's open jobs. Let them choose; several jobs with the same criteria can share one project. Then create the project:

`POST BASE/api/projects` with `{"name": "<title>", "jobs": [{"id": "…", "title": "…"}]}`

This returns `slug` and the `job_description` pulled from Ashby.

## 2. Criteria → rubric

1. **Get the criteria.** Ask the user who they don't want to miss, in their own words: must-haves, strong pluses, what doesn't matter.
2. **Draft the rubric.** `POST BASE/api/p/<slug>/rubric` with `{"criteria": "<their words>"}`. It returns `{"rubric": [...]}`, and each signal has a `label`, `description`, `weight` (0–3) and `required`.
3. **Edit it together.** Show it as a compact table and change it with them. Keep their criteria as the highest weights. Never use protected characteristics or proxies for them.
4. **Save it.** `POST BASE/api/p/<slug>/config` with `{"rubric": [...], "criteria": "<their words>"}`.

## 3. Sync

1. **Ask what to include:** every active applicant (the default) or a specific status.
2. **Start the sync.** If the desk can screen (`llm_ready` true), run `SD sync <slug>` **in the background** and wait for it to finish. Don't poll in a loop: every poll is a turn that spends the user's Claude usage. It fetches applicants, stages and resume text, scores everyone, and prints a JSON summary at the end. A first sync takes a few minutes for a few hundred applicants.
3. **Report the result.** Report counts and problems.
   - **If a Claude usage limit stops it,** say so plainly. Re-running `SD sync <slug>` later only scores the candidates who are still unscored.
   - **On large pipelines (over ~300 applicants on a Pro plan),** mention that the API route (an LLM API key in the desk's Settings) avoids subscription limits.

## 4. If the desk can't screen: Haiku subagents

Do this only when `llm_ready` is false.

1. **Sync without scoring.** Save the rubric as `[]` first, run the sync (it then only fetches), and then save the real rubric again.
2. **Find the files.** `SD workspace` gives the workspace folder `W`. Resume text sits at `W/files/<candidate id>.txt`, exactly as Ashby returned it, and the rubric is in `W/projects/<slug>/project.json`.
3. **Get the candidate ids:** `GET BASE/api/p/<slug>/board` (field `candidates[].id`).
4. **Screen in parallel.** Split the ids into batches of about 15 and run about 5 subagents at a time.
   - With this plugin, use the **`shortlist-desk:resume-screener`** agent.
   - Otherwise, use a general subagent on **model `haiku`** with the instructions from https://raw.githubusercontent.com/Prince-sharma/shortlist-desk/main/plugin/agents/resume-screener.md.
   - Give each one the project.json path, the files folder, an output folder such as `W/inbox/<slug>/`, and its ids.
5. **Load the results.** Run `SD ingest <slug> W/inbox/<slug>/`. Re-run any ids it reports as unscored.

## 5. Where "Advance" moves people

1. `GET BASE/api/p/<slug>/config` lists `stages` (id, title, order).
2. Suggest the stage after the one most applicants sit in, and confirm it with the user.
3. Save it: `POST BASE/api/p/<slug>/config` with `{"advance_stage": <that stage object>}`.

## 6. Hand over

Open `BASE/#/p/<slug>/review` for the user and explain in one or two lines:

- The queue is ranked by their rubric, with the evidence beside each resume.
- **Y** advances the candidate in Ashby straight away. **N** adds their comment to the candidate's Ashby notes; nobody is archived. **M** is maybe, **U** undoes, and **F** finds people in plain language.
- **About the resume view:** with Ashby sign-in, the desk shows the resume text exactly as Ashby extracted it, because Ashby's MCP doesn't share original files. "See the original in Ashby" opens the file. An Ashby API key in Settings shows the original PDF inside the desk.
