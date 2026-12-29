# AGENTS.md — tmux-zengarden

Instructions for coding agents (Claude Code, Codex CLI, …). `CLAUDE.md` is a
symlink to this file — edit this file only.

## What this repo is

The **source of truth for the entire ZenGarden keymap and tmux experience**:

| File | Owns |
|---|---|
| `tmux.conf` | tmux config: the keys (one rule), status bar, REMOTE mode |
| `ghostty-keys.conf` | Ghostty single-keystroke aliases mirroring the tmux keymap |
| `scripts/*.sh` | who waits for you (`agents.sh`), actions behind the keys (`zen.sh`), Claude sessions after a crash (`back.sh`), status numbers (`status_stats.sh`), SSH window labels (`ssh_label.sh`), pane border context (`pane_git.sh`) |
| `tests/` | end-to-end tests: a pretend terminal (`rig.py`) drives real tmux servers on private sockets |
| `deploy.sh` | installs tmux.conf + scripts to `~/.tmux.conf` and `~/.tmux/scripts/` |
| `README.md` | **canonical keybinding reference** for the whole ZenGarden system |

Not in this repo: installation/bootstrap, Ghostty appearance config, oh-my-posh
theme, yazi, fonts — those live in the sibling repo **tui-zening**.

## Repo relationship (read this before any change)

- **tui-zening** (`github.com/roundzero-ai/rz-tui-zening`) is the distribution
  repo. Its `setup.sh` clones THIS repo from GitHub `main` into
  `.cache/tmux-zengarden` and runs `deploy.sh`, and it copies
  `ghostty-keys.conf` next to the Ghostty config it deploys.
- Consequence: **anything pushed to `main` here reaches every machine on its
  next `setup.sh` run.** Never push unverified changes.
- Local edits here are invisible to tui-zening until pushed — except via
  `setup.sh --local`, which uses a sibling checkout (`../rz-tmux-zengarden`)
  instead of the GitHub cache. Use that to test cross-repo changes end-to-end
  before pushing.
- tui-zening's README intentionally does NOT duplicate the keymap tables; it
  links here. Don't re-add keymap tables over there.

## The boundary

This repo stands alone: `deploy.sh` and tmux are enough. Its code knows nothing
of who installs it. Others may build on this, and on nothing else in here:

| Interface | Promise |
|---|---|
| `deploy.sh [--reload]` | puts everything in place; needs no other program than tmux |
| `ghostty-keys.conf` | a complete file for Ghostty's `config-file` |
| `tmux.conf` | is there (how a checkout is recognised) |
| `zen.sh here TARGET` | exit status 0 if that is this machine |
| `zen.sh next / go / ssh / keys / list / back` | the commands behind `zen` |
| `~/.config/zening/machines` | the first word of a line, `[name=]target`, is read here; the rest of the line belongs to others |

To change one of these, change both repos, this one first, so that the old
tui-zening still works with it. `verify.sh` and the `Boundary` tests enforce it:
nothing is installed from here, and it runs in an empty home.

## The look

One palette for tmux, the scripts, tui-zening's prompt and what both print.
`verify.sh` fails on any other colour.

| 256 | Hex | Is |
|---|---|---|
| 75 | `#5fafff` | sky: in front, chosen, the brand |
| 114 | `#87d787` | green: fine, done |
| 183 | `#d7afff` | violet: tools, Python, dry run |
| 80 176 111 150 147 117 | | only to tell tabs apart; cool like the ones above |
| 214 | `#ffaf00` | amber: attention |
| 203 | `#ff5f5f` | coral: REMOTE, danger, error |
| 232 235 238 240 242 244 250 255, 24 | | greys, and deep blue behind white |

- Cool tells things apart, warm wants something from you. Never a warm colour for
  something that is only one of many.
- In a tab the colour of the name says which one it is and never changes with its state;
  the mark in front (`●`, `◐`) says what it does. Nothing is dimmed: panes are see-through.
- Pills are round. Menus and popups have a round sky border and a title.
- Words: **tab** (never window), **pane**, **server** (a machine you go to),
  **remote** (never far), **Option** (Alt only for other keyboards). Code may use
  tmux's own words.
- Messages: one short sentence without a full stop, what to press in brackets.
  In the terminal with a mark: `✓` done, `·` nothing to do, `!` look here, `✗` failed.

## Keymap change checklist

A binding change is not done until all of these (all in this repo) agree:

1. `tmux.conf` — the action as one `%hidden` variable, bound twice: plain, and
   with Ctrl, where it goes to the far tmux if the pane shows one.
2. `ghostty-keys.conf` — `Alt+...` and `Ctrl+Alt+...`. CSI u encoding: prefix is
   `\x1b[32;5u` (Ctrl+Space); modifier math Ctrl=4, Alt=2, base=1 →
   Ctrl=`;5u`, Ctrl+Alt=`;7u`.
3. `README.md` (one table), `docs/keyboard.html` (then `docs/images.sh`) and the key sheet in `scripts/zen.sh` (`Option+i`).

The rule, which has no exceptions: Alt = the tmux in front; Ctrl+Alt = the far
one, without one the same as Alt; Alt+0 (F12) = everything to the far one. In
Ghostty nobody may need the prefix, Shift or an F-key. The tests
press every key in all three cases.

Keys to leave alone, because shells and agents use them: Alt+b/f/d/t/o/p/v/m,
Alt+Enter.

Style rules:

- No bindings that require `Shift`; use letters, digits, arrows,
  unshifted punctuation.
- Document tmux-native behavior first; Ghostty is a convenience alias layer.

## Workflow

1. Edit.
2. Run `bash verify.sh` — syntax, shellcheck (if installed), nothing private,
   and the end-to-end tests (side by side, about a minute; `python3 tests/run.py WORD` for some). **Must pass.** A new behaviour
   brings a test that fails without it.
3. For cross-repo changes (keymap, deploy interface, script names): test with
   `bash ../rz-tui-zening/setup.sh --local --dry-run`, and run tui-zening's
   `verify.sh` too.
4. Commit using conventional-commit style (`fix(status): …`, `feat(keys): …`,
   `docs: …`), matching existing history.
5. **Push policy: auto-push to `main` once `verify.sh` passes.** Push order
   when both repos changed: **this repo first, then tui-zening** (tui-zening
   consumes this repo's `main`).
6. After pushing, offer to propagate to the fleet via tui-zening's
   `sync-fleet.sh`.

Do **not** run `deploy.sh` (or reload the user's live tmux) on the development
machine as part of verification unless the user asks — `verify.sh` is the
gate; deploying is a user decision.

## Platform matrix

Code in `scripts/` and `tmux.conf` must keep working on all of these; only the
Mac is testable locally — the rest are exercised by CI (ubuntu-latest) and by
the machines themselves:

| Class | Detection | Stats path | Shell |
|---|---|---|---|
| Apple Silicon Mac | `arm64` macOS | `iostat` + `vm_stat` + `ioreg` → CPU·UMA·GPU | zsh |
| DGX Spark GB10 (UMA) | `nvidia-smi` GPU-name match | `/proc` + `nvidia-smi` → CPU·UMA·GPU | bash |
| Jetson / Orin | GPU load file in `/sys` | `/proc` + `/sys` → CPU·UMA·GPU | bash |
| Linux + discrete NVIDIA | `nvidia-smi`, non-UMA name | `/proc` + `nvidia-smi` → CPU·RAM·GPU·VRAM | bash |
| Raspberry Pi 4 (headless) | none of these | `/proc` → CPU·RAM | bash |

The tests run on tmux 3.2a, 3.4, 3.6 and 3.8. Do not mix a client of 3.8 with a
server of 3.4 or older (tui-zening's `lib/tmux.sh` takes care of that).

Portability traps that have bitten before: mawk lacks `match()` third arg
(use `sed`); the Mac's awk wants `(a ? b : c)` in parentheses in `printf`; the
Mac's bash is 3.2 (no associative arrays); BSD vs GNU `sed -i`. In formats that
start a shell (`#(...)`), quote with `#{q:...}`: a folder name is not a command.
Scripts must degrade gracefully when a probe tool is missing.

## Public repo

No addresses, host names, user names or names of internal services: not in
code, docs, tests, commit messages or pull requests. Lists of machines live in
`~/.config/zening/machines`. `verify.sh` looks for leaks.

Tests never touch the user's tmux: private socket, `$TMUX` removed. Never
restart or kill a running tmux server; agents work in it.
