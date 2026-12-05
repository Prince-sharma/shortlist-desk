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
Help me screen applicants for one of my Ashby jobs with Shortlist Desk (github.com/Prince-sharma/shortlist-desk). Do all the technical steps yourself; I don't want to use a terminal or create API keys. Fetch https://raw.githubusercontent.com/Prince-sharma/shortlist-desk/main/plugin/skills/screen/SKILL.md and follow it step by step: start the desk, tell me exactly when to click "Sign in with Ashby", ask me which job and who I'm looking for in plain language, draft the rubric with me, screen every resume with Claude, and open the review desk for me.
```

What happens:

1. **The desk starts.** Claude starts Shortlist Desk on your machine and opens it.
2. **You sign in with Ashby.** Click **Sign in with Ashby** and then **Approve**, once. The desk connects to Ashby's official MCP server as you, so there's no API key, and it sees exactly what your Ashby account can see. An Ashby admin may first need to enable the MCP beta under *Admin → Organization Setup → Opt In Features*.
3. **Claude asks what you want.** Claude asks for the job and who you're looking for, then drafts the rubric with you.
4. **Your Claude plan screens every resume.** It uses Haiku through `claude -p`. There's no LLM API key.
5. **You review.** **Y** moves the candidate to your next stage in Ashby straight away. **N** adds your comment to their Ashby notes. Nobody is archived, and there's no sync step.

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
| `/shortlist-desk:sync` | Apply any decisions made while the desk wasn't signed in to Ashby |
| `resume-screener` agent | Runs on Haiku. Used only when the `claude` CLI isn't on PATH: it screens the resume files the desk saved |

### Resume view: Ashby sign-in vs. API key

| | Sign in with Ashby (default) | Ashby API key (optional) |
|---|---|---|
| Setup | One browser login | An admin creates a key |
| What the desk sees | Your own Ashby access | Whatever the key allows (org-wide) |
| Resume shown | Ashby's extracted resume text, exactly as Ashby stores it, formatted as a document, with a link to the original file in Ashby | The **original PDF** the candidate uploaded |
| Y / N | Written to Ashby instantly | Written to Ashby instantly |

Ashby's MCP doesn't serve original files, so with sign-in the desk shows Ashby's own text extraction of the resume, without any model re-typing it. To see the original PDF inside the desk, add an API key under **Settings → Or use an API key**.

### Small Claude models are enough

On the 15 demo resumes, Haiku 5.5 through `claude -p`:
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

1. **Connect Ashby:** click **Sign in with Ashby** (no key), or paste an API key if you want original PDFs in the desk (see [docs/ashby-setup.md](docs/ashby-setup.md)).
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

- **Your machine.** Your Ashby sign-in tokens or key, resumes, extracted signals and decisions are stored in `~/.shortlist-desk`. Change it with `--workspace` or `SHORTLIST_DESK_HOME`. Keys sit in `secrets.json` with owner-only permissions, or you can set them as the environment variables `ASHBY_API_KEY` / `LLM_API_KEY`.
- **Your LLM provider.** Resume text is sent only to the model you configure. With the Claude options, that's Anthropic under your Claude plan's terms. For zero data egress, use a local model through Ollama or vLLM.
- **Ashby.** Data is read as you (Ashby sign-in) or with your key. The only writes are the stage changes and notes you trigger. `--dry-run` turns writes off.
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
