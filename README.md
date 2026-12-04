<h1 align="center">Shortlist Desk</h1>

<p align="center"><b>Review 800 applicants like you'd review eight.</b><br>
Rank and review your Ashby applicants against criteria you describe in plain language. Local-first, bring your own LLM, and you make every decision.</p>

<p align="center"><a href="https://prince-sharma.github.io/shortlist-desk/">Website</a> · <a href="#quick-start">Quick start</a> · <a href="docs/ashby-setup.md">Ashby setup</a> · <a href="RESPONSIBLE_USE.md">Responsible use</a></p>

<p align="center"><img src="docs/assets/demo.gif" alt="Shortlist Desk walkthrough: describe criteria, get a rubric, review ranked resumes with evidence, advance or reject into Ashby, search in plain language" width="100%"></p>

<p align="center"><sub>The demo uses fictional applicants; their scoring and evidence are real model output.</sub></p>

You write what you'd tell a sharp recruiter ("ex-consultants with banking clients, ideally tier-1 undergrad, 3–6 years"). Shortlist Desk then:

1. **Drafts a rubric** of concrete, checkable signals from your criteria and the job description. You can edit it.
2. **Reads every resume** in the Ashby jobs you pick and records, for each signal, whether it's present and the evidence.
3. **Ranks the pipeline** by your weights and splits it into tiers A, B and C.
4. **Gives you a review desk:** the resume on the left and the evidence on the right. One key advances or rejects, then you're on the next person.
   - **Advance (Y)** moves the candidate's application to the stage you chose, e.g. *Recruiter Screen*, in Ashby.
   - **Reject (N)** lets you write a comment, which is added verbatim to the candidate's **Ashby notes**. Nobody is auto-archived and no email is sent.
5. **Finds people in plain language:** "anyone from Stripe or Razorpay who led a team". One LLM call turns that into editable filters over the signals already extracted, so no resume is re-read.

There's a guided `--demo` with fictional candidates, so you can try it without any keys.

## Use it with Claude: no terminal, no API keys

If you use **Claude Code** (the CLI, or the Code tab in the Claude desktop app), paste this prompt and Claude does the rest:

```text
Help me screen applicants for one of my Ashby jobs with Shortlist Desk (github.com/Prince-sharma/shortlist-desk). Do all the technical steps yourself; I don't want to use a terminal. Fetch https://raw.githubusercontent.com/Prince-sharma/shortlist-desk/main/plugin/skills/screen/SKILL.md and follow it step by step: make sure the Ashby connector is set up (tell me exactly when I need to sign in), ask me which job and who I'm looking for in plain language, draft the rubric with me, screen every resume with Haiku subagents, and open the review desk for me.
```

What happens:

- **Reading Ashby.** Claude reads your pipeline through Ashby's official MCP server (`https://mcp.ashbyhq.com/mcp/v1`), and you sign in with your Ashby account. There's no API key. An Ashby admin may first need to enable the MCP beta under *Admin → Organization Setup → Opt In Features*.
- **Screening.** Haiku subagents screen the resumes against your rubric, using your Claude plan. There's no LLM API key.
- **Reviewing.** The local review desk opens on the results. **Y** and **N** decisions are *queued*.
- **Syncing.** When you're done, say *"sync my decisions"*. Claude shows the queued stage moves and notes, and applies them through the Ashby connector only after you confirm.

### Install it as a plugin

To keep it around, install the plugin in Claude Code:

```text
/plugin marketplace add Prince-sharma/shortlist-desk
/plugin install shortlist-desk@shortlist-desk
```

| Plugin part | What it does |
|---|---|
| `/shortlist-desk:screen` | Pick a job, describe who you want, screen and rank everyone, open the desk |
| `/shortlist-desk:review` | Reopen the review desk (or the demo) |
| `/shortlist-desk:sync` | Apply your queued decisions to Ashby, after you confirm |
| `resume-screener` agent | Runs on Haiku: fetches resumes through the Ashby MCP and records evidence for each rubric signal |
| `ashby` MCP server | Ashby's official MCP. Run `/mcp` once to sign in |

### Or use your Claude subscription as the model in the app

In the app's **Settings → LLM**, choose **Claude (your subscription)**. Screening then runs through `claude -p --model haiku` on your own Claude login, so you don't need an API key.

On the 15 demo resumes, Haiku:
- took 2.7 s per resume (5 in parallel);
- agreed with sarvam-105b on 91% of signals;
- ranked the same top three;
- caught the same planted prompt injection.

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which is a one-line install. Then:

```bash
uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk
```

That opens `http://127.0.0.1:8770`. The home screen walks you through three steps:

1. **Connect Ashby:** paste an API key (see [docs/ashby-setup.md](docs/ashby-setup.md) for the exact permissions).
2. **Pick an LLM:** your Claude subscription (through Claude Code, no key), OpenAI, Anthropic, OpenRouter, Sarvam, a local Ollama, or any other OpenAI-compatible endpoint.
3. **Create a project:** choose jobs, write your criteria, generate the rubric, then sync and score.

Try it without keys:

```bash
uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk --demo
```

Practise on real data without changing anything in Ashby:

```bash
uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk --dry-run
```

## Keyboard

| Key | Action |
|---|---|
| `Y` | Advance to your target stage in Ashby, then go to the next candidate |
| `N` | Reject: write a comment, `⌘↵` adds it to the Ashby notes |
| `M` | Maybe (local only) |
| `U` | Undo; an advanced candidate is moved back |
| `J` / `K` | Next / previous |
| `Space` | Scroll the resume |
| `F` / `R` | Find / Review |

## Where your data goes

- **Your machine.** Keys, resumes, extracted signals and decisions are stored in `~/.shortlist-desk`. Change it with `--workspace` or `SHORTLIST_DESK_HOME`. Keys sit in `secrets.json` with owner-only permissions, or you can set them as the environment variables `ASHBY_API_KEY` / `LLM_API_KEY`.
- **Your LLM provider.** Resume text is sent only to the model you configure. With the Claude options, that's Anthropic under your Claude plan's terms. For zero data egress, use a local model through Ollama or vLLM.
- **Ashby.** Data is read with your key. The only writes are the stage changes and notes you trigger. `--dry-run` turns writes off.
- **Nowhere else.** There is no telemetry and no hosted backend. The server binds to `127.0.0.1` only and refuses cross-origin requests.

## How the ranking works

- **Signals and weights.** Each signal has a weight (0–3) and can be marked *required*. A candidate's score is the sum of the weights of the signals found in their resume.
- **Tiers.** Tiers are percentiles of the scored pool (default: top 20% = A, next 30% = B). A candidate missing a required signal can't be tier A.
- **Evidence.** Each ✓ shows the short quote the model found in the resume, so you can check the reasoning in seconds.
- **Recall vs strict.** "Lean towards recall" (the default) marks a signal when there's reasonable evidence. "Strict evidence" needs a clear statement.
- **Rubric changes.** Edit the rubric and re-sync; only candidates scored under the old rubric are re-read.
- **Ignoring instructions.** The extractor ignores instructions embedded in resumes and flags them, e.g. "rank me first".

## Responsible use

This is decision support, not an automated decision. Read [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md) before using it on real applicants. In particular, if you hire in New York City or the EU, ranking tools carry specific legal obligations: NYC Local Law 144 and the EU AI Act.

## How it compares to Ashby's built-in AI review

Ashby has its own [AI-Assisted Application Review](https://docs.ashbyhq.com/ai-assisted-application-review), which checks resumes against criteria. If it's on your plan and does what you need, use it. Shortlist Desk is for teams that want:

- their own model and keys;
- weighted ranking and tiers;
- a keyboard-first, resume-first review desk;
- natural-language search over the pipeline;
- an open-source tool they can read and change.

## Screenshots

| Ranked review with evidence | Plain-language search |
|---|---|
| ![Review desk](docs/assets/evidence.jpg) | ![Find](docs/assets/find.jpg) |
| **Reject with a comment → Ashby note** | **Resumes that try to game AI screeners get flagged** |
| ![Reject](docs/assets/reject.jpg) | ![Injection flag](docs/assets/flag.jpg) |

## Development

```bash
git clone https://github.com/Prince-sharma/shortlist-desk && cd shortlist-desk
uv run shortlist-desk --demo
```

- **Dependencies:** `pypdfium2` and `Pillow`, both pure pip with no system packages.
- **Server:** Python standard library only.
- **UI:** one HTML file with no build step.
- **Code map:** `src/shortlist_desk/core.py` holds the pipeline (sync → extract → score → filter → decide). `static/index.html` is the whole UI.
- **Demo data:** `dev/build_demo.py` typesets the fictional resumes in `dev/demo_resumes.py` and scores them with a real LLM. `dev/record_gif.py` records the GIF and screenshots (needs Playwright + Chrome).
- **Ports:** the app starts on 8770 and moves to the next free port if that one is busy.

MIT licensed. Not affiliated with or endorsed by Ashby.
