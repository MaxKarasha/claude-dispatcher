# claude-dispatcher (`cdp`)

Start [Claude Code](https://code.claude.com) sessions in any project on your Mac, from your phone. A session dispatcher for macOS and [Warp](https://www.warp.dev).

> **Version 0.7.1.** Tested on macOS + Warp + Claude Code 2.1.334. The interface is in English or Ukrainian ([language](#language)).

[Українською](https://github.com/MaxKarasha/claude-dispatcher/blob/main/README.md)

## The problem

Claude Code's Remote Control lets you continue a running session from the Claude app on your phone. It doesn't let you start a new session in a different project: for that you need `cd ~/project && claude --remote-control` in a terminal on the Mac.

- Keeping an idle session open in every project "just in case" costs 340-620 MB each.
- `claude remote-control` (server mode) spawns sessions only in the folder it was started from.
- `claude --bg` still has to be launched from a terminal, and exits with `Workspace not trusted` in a new folder.

## How cdp solves it

1. **From the phone.** `cdp dispatcher` runs a Remote Control server in a hub folder (`~/.config/cdp/hub`) with one persistent "Dispatcher" session on Haiku. In the Claude app it shows buttons: three recent projects, "Other…", then "New" or "Continue last". Tap one, and a new Warp tab opens on the Mac with Claude in that project folder in 2-3 seconds, even with the screen locked. The new session appears in the app right away.
2. **At the Mac.** Type `cdp`, pick a project card with the arrow keys, and Claude starts in that folder. No more hunting for the right directory.

The dispatcher has no app, backend or bot behind it. It's a regular Claude Code session: `CLAUDE.md` gives it the role, and `.claude/settings.json` allows only `./cdp` subcommands. The allowlist, not the prompt, is what keeps it from doing anything else.

<img src="https://raw.githubusercontent.com/MaxKarasha/claude-dispatcher/main/docs/images/article/flow.jpg" alt="How it works: from a tap on the phone to Claude in the right folder" width="540">

## Features

- **Main menu** (`cdp`): projects, sessions, dispatcher, new project, archive, catalog editing, today's launches, processes. Pick with `1-8` or arrow keys.
- **Project cards:** name, path, repository, branch, last worked on. Pinned first. Search with `/`.
- **Short survey before launch:** new or continue, with Remote Control or local, here or in a new Warp tab. Answers are remembered per project, so usually two Enters are enough.
- **Own project catalog** `~/.config/cdp/projects.toml`: rename, archive, "for later" projects. New folders from Claude's history are added automatically.
- **Live sessions:** `cdp sessions` lists every Claude session on the Mac, in tabs and in the background, with memory and status. Open a background one in a Warp tab with Enter, close any with `x` (the conversation is kept).
- **Processes left by sessions:** `cdp procs` shows what Claude sessions started: dev servers, watch scripts, wait loops. Each row shows what it is (`Node.js · vite (run dev)`, `Python · http.server`), the command, where it runs (project, subfolder or worktree), whether its session is still alive, ports, uptime, memory and CPU. Closed the session but `npm run dev` kept running? It's at the top marked as closed. `x` stops it with its children, `o` opens its port in the browser.
- **Phone dispatcher:** `cdp dispatcher`. While idle it runs no extra Claude sessions.

## Install

Requires macOS, Warp, [Claude Code](https://code.claude.com) with a claude.ai subscription, and [uv](https://docs.astral.sh/uv/).

```bash
uv tool install claude-dispatcher
cdp
```

Or `pipx install claude-dispatcher`. Latest from GitHub: `uv tool install git+https://github.com/MaxKarasha/claude-dispatcher`.

## Quick start

| Command | What it does |
|---|---|
| `cdp` | Main menu with all actions and hints |
| `cdp p` | Project cards → survey → Claude in the right folder |
| `cdp shop` | Cards filtered by search; a single match goes straight to the survey |
| `cdp summary` | Projects and sessions count, dispatcher status, recent projects |
| `cdp sessions` | Live sessions; Enter opens a background one in Warp; `x` closes |
| `cdp stop <session>` | Close a session, background or in a tab; the conversation is kept |
| `cdp procs` | Processes started by sessions; `x` stops one |
| `cdp kill <PID, port or name>` | Stop a process with its children |
| `cdp dispatcher` | Phone dispatcher (leave it running in a Warp tab) |
| `cdp list` / `add` / `rename` / `archive` / `unarchive` / `edit` | Project catalog |
| `cdp start <project> --tab --rc` | Launch without the survey (this is what the dispatcher calls) |

### Phone dispatcher

1. On the Mac, in a Warp tab: `cdp dispatcher`. The first time, Claude asks whether to trust `~/.config/cdp/hub`; say yes.
2. In the Claude app on your phone (Code tab), a persistent **Dispatcher** session appears in the session list. Open it and write anything.
3. It shows **buttons**: three recent projects and "Other…" (all projects, what's running, processes, close a session), plus "New" or "Continue last".
4. A Warp tab opens on the Mac with Claude in the project folder, and the project session appears in the app. Switch to it.
5. The dispatcher shows the buttons again, so the menu is waiting next time.
6. Done? Type `/exit` in the project session: Claude exits and the Mac tab closes itself.

Under the hood: each launch writes a small JSON ticket that the new tab marks as started. If the tab doesn't confirm within 15 seconds (say, Warp isn't running), cdp falls back to a background session with `claude --bg --remote-control`.

## Language

Screens, commands, `--help` and the dispatcher's buttons are in English or Ukrainian. The first match wins:

1. the `CDP_LANG` environment variable: `CDP_LANG=en` or `CDP_LANG=uk`;
2. `~/.config/cdp/config.toml`:
   ```toml
   [ui]
   lang = "en"   # or "uk"
   ```
3. automatic: Ukrainian if it's among your macOS preferred languages (System Settings → General → Language & Region) or `LANG`/`LC_ALL`/`LC_MESSAGES` starts with `uk`; English otherwise.

The phone dispatcher follows the same setting: it gets its instructions from `hub/CLAUDE.en.md` (or `hub/CLAUDE.md` for Ukrainian) and is called "Dispatcher". After switching the language, restart `cdp dispatcher`; if you edited `~/.config/cdp/hub/CLAUDE.md` by hand, add `--reset-hub`.

To let the phone dispatcher see processes but not stop them, remove `"Bash(./cdp kill*)"` from `~/.config/cdp/hub/.claude/settings.json`.

## Resources

The dispatcher is always on, so it has to be light. Measured on a MacBook Air M1 (details in the [spike results](https://github.com/MaxKarasha/claude-dispatcher/blob/main/docs/spike-results.md)):

| What | Idle memory | CPU |
|---|---|---|
| `cdp dispatcher` (server + persistent dispatcher session) | ≈ 150 + ≈ 300 MB | < 1% |
| `cdp dispatcher --light` (server only, no session) | ≈ 151 MB | 0.16% |
| Status screen in the dispatcher tab | ≈ 18 MB | ≈0% |
| `cdp` menu (only while open) | ≈ 35 MB | ≈0.1% |
| For comparison: one Claude Code session | 340-620 MB | - |

## Limitations

- macOS and Warp only: tabs are opened through Warp Tab Config.
- The Mac must stay awake. With the lid closed a MacBook sleeps and the dispatcher doesn't answer.
- The dispatcher is started manually and doesn't come back after a reboot.
- The background fallback works only in folders Claude already trusts.

## Documentation (Ukrainian)

- [Architecture](https://github.com/MaxKarasha/claude-dispatcher/blob/main/docs/architecture.md): diagrams, components, files, security.
- [User journeys](https://github.com/MaxKarasha/claude-dispatcher/blob/main/docs/user-journeys.md): typical tasks with mockups.
- [Spike results](https://github.com/MaxKarasha/claude-dispatcher/blob/main/docs/spike-results.md): what was verified in practice, measurements.

## License

[MIT](https://github.com/MaxKarasha/claude-dispatcher/blob/main/LICENSE)
