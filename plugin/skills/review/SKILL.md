---
name: review
description: Open the Shortlist Desk review app on this machine (ranked resumes with evidence, one-key decisions, plain-language search). Use when the user wants to review, continue reviewing, or try the demo of Shortlist Desk.
---

# Open the Shortlist Desk review desk

`SD` = `uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk` (needs [uv](https://docs.astral.sh/uv/); ask before installing it).

1. **Start the desk.**
   - To try it with fictional candidates and no keys: `SD --demo --no-browser`.
   - Otherwise: `SD --no-browser`.
   Run it in the background. It prints `open: http://127.0.0.1:<port>/…` and picks a free port if 8770 is busy.
2. **Open it.** Open that URL for the user (`open` on macOS, `xdg-open` on Linux, `start` on Windows), or give it to them.
3. **Explain the keys in one line:** Y advance · N reject with a comment · M maybe · U undo · J/K next/previous · F find.
4. **Check for queued decisions.** If the project was screened by Claude, a badge shows queued Ashby updates. Remind them to say "sync my decisions" when they're done, which runs the `sync` skill.
5. **No projects yet?** Offer the `screen` skill, which builds one from an Ashby job through the Ashby connector. The other route is the app's own Settings: an Ashby API key, with "Claude (your subscription)" as the model.
