# tmux ZenGarden

**A tmux for people who work with several coding agents on several machines.**
It shows which agent waits for you, and one key takes you there: also through ssh, also in a tmux inside a tmux.

[![verify](https://github.com/roundzero-ai/rz-tmux-zengarden/actions/workflows/verify.yml/badge.svg)](https://github.com/roundzero-ai/rz-tmux-zengarden/actions/workflows/verify.yml)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

![Five tabs: one agent works, one waits for you; beside it a shell and a server](docs/img/hero.png)

- **Who waits for you**: `●` in the tab of an agent that finished or asks something, `◐` while it works. Claude Code, Codex, OpenCode, Gemini, Aider and others, without hooks or plugins
- **One rule for keys**: `Option` for the tmux in front of you, `Ctrl+Option` for the one on the remote machine. No prefix in Ghostty
- **One key to a server**: a menu of your machines, over an ssh that comes back by itself
- **The mouse works everywhere**: click, scroll, mark to copy, and `Option+click` opens links, through every layer
- **At a glance**: CPU, memory and GPU of a Mac, a PC with NVIDIA, a DGX Spark, a Jetson or a Raspberry Pi

## Start

**The whole terminal**, with Ghostty, prompt, font and a current tmux, on a Mac or Linux machine, new or not:

```bash
curl -fsSL https://raw.githubusercontent.com/roundzero-ai/rz-tui-zening/main/bootstrap.sh | bash
```

That is [tui-zening](https://github.com/roundzero-ai/rz-tui-zening), which installs this repo too. **Only this tmux config**, with a tmux of your own (3.2a or newer, best 3.8):

```bash
git clone https://github.com/roundzero-ai/rz-tmux-zengarden.git
bash rz-tmux-zengarden/deploy.sh --reload
```

It writes `~/.tmux.conf` (yours is kept beside it as `.tmux.conf.bak…`) and `~/.tmux/scripts/`. A running tmux goes on with everything in it.
Then press `Option+i` in Ghostty, or `Ctrl+Space` and `i` in another terminal, for all keys on one page.

## How the two projects fit together

| | [tmux-zengarden](https://github.com/roundzero-ai/rz-tmux-zengarden) (here) | [tui-zening](https://github.com/roundzero-ai/rz-tui-zening) |
|---|---|---|
| Is | how tmux looks and behaves | how a machine gets there |
| Owns | every key, the tabs and status bar, the marks for agents, `zen` | installing, updating, the shell, the prompt, Ghostty's look, all your machines at once |
| Needs the other | no | yes, by a [short list of files and commands](AGENTS.md#the-boundary) |

The tests of both keep it that way.

## Who waits for you

With several coding agents open, the question is always which one needs you. The tabs and the status bar answer it:

| Mark | Meaning |
|---|---|
| `◐` sky | an agent works in this tab |
| `●` amber, the name bold | it finished or asks something, and you have not looked since |

The name keeps the colour of its tab: the colour says **which** tab, the mark in front **what it does**.

- `Option+a` goes to the tab that has waited longest; `` Option+` `` goes back.
- `Option+w` shows all tabs with a live preview.
- A tab of an agent is named after its task (the title the agent sets), not `folder>claude`.
- A command that ran 30 s or longer marks its tab too (with tui-zening's shell file).

**How it works.** `scripts/agents.sh` compares each agent's screen with the one a few seconds before. A working agent redraws
all the time; one that waits stands still. When it stops, the script rings the **terminal bell** in that pane, unless you are
looking at it. tmux marks the window and passes the bell on to the terminal around it, so the mark also appears on the outer tab
when the agent runs in a tmux on another machine, and Ghostty asks for attention when it is not in front.

- Nothing to set up in the agents, no hooks. A new agent needs only its program name in `@zen_agents` in `tmux.conf`.
- You hear of it 7 to 12 seconds after the agent stopped. Work shorter than two looks (up to 10 s) is not noticed.
- Only checksums of the screen are kept (in `$TMPDIR`), never text.

### After a crash

If tmux ends while Claude Code sessions are open in it (a crash, a restart of the machine), the next tmux asks once: **Bring them
back? (y/n)**. With `y` each one gets a tab with `claude --resume`; no answer in 60 seconds means no. Later: `zen back`.

- The conversations come back, with Remote Control where it was on. Commands and helpers that were running do not, and nothing
  starts to work by itself: tell a session that was cut off to go on.
- Kept are the id, the folder and the name of the tab, in `~/.local/state/zengarden`, readable only by you. Never any text.
- Each opens with its own program, so that no conversation goes to another model: what lies in `~/.claude` with plain `claude`; what lies
  in a folder of its own, `~/.claude-NAME` (`CLAUDE_CONFIG_DIR`), with your program or alias `claude-NAME`.
- Not opened: a session that is open elsewhere, and one in `~/.claude` that was not started as plain `claude` (settings or a server of
  its own). Its name is shown, so you can open it yourself.
- Not wanted: `set -g @zen_back off`.

## Servers

`Option+s` opens a menu of your machines. It goes to the tab of that machine, or opens one with `zen ssh`, which
tries again by itself after a lost connection (sleep, Wi-Fi, reboot); the tmux over there has kept everything.

The list is `~/.config/zening/machines`, one per line: `[name=]ssh-target`. Without it, the hosts of `~/.ssh/config`. In a shell:
`zen go NAME`, `zen ssh TARGET`, `zen keys`.

## Key Bindings

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/keyboard-dark.png"><img alt="A keyboard with the keys in colours: tabs blue, panes green, agents and machines amber, tools violet, REMOTE mode red" src="docs/img/keyboard-light.png"></picture>

One rule:

| Press | Acts on |
|---|---|
| `Option+key` | the tmux in front of you |
| `Ctrl+Option+key` | the tmux on the remote machine (over ssh); without one, the same as `Option+key` |
| `Option+0` | REMOTE mode: all keys go to the remote tmux, until `Option+0` again |

Nothing else in Ghostty: no prefix, no Shift, no F-key. (Ghostty reloads its own settings with `Cmd+Shift+,`.) Option is Alt on other keyboards. **`Option+i` draws all of it in the terminal:**

![The key page in the terminal](docs/img/terminal.png)

`docs/keyboard.html` is the keyboard to click and to practise with.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/remember-dark.png"><img alt="Four pictures: standing keys split to the side, lying keys below; of two keys the left goes back; hjkl in a row; the ends of the number row" src="docs/img/remember-light.png"></picture>

| Agents, servers, tools | Key | | Tabs and panes | Key |
|---|---|---|---|---|
| Next tab that waits for you | `a` | | Go to tab / next | `1`..`9` / `Tab` |
| Back to the tab before | `` ` `` | | New tab | `c` |
| Overview with live preview | `w` | | Move tab left / right | `;` / `'` |
| Pick a server | `s` | | Move focus | `h` `j` `k` `l` |
| lazygit in this folder | `g` | | Split right / below | `\` / `-` |
| Extra shell in this folder | `e` | | Third on the right / quarter below | `/` / `=` |
| Copy mode (`v` select, `y` copy) | `[` | | Zoom / close | `z` / `x` |
| Paste | `]` | | Swap pane down / up | `.` / `,` |
| Reload tmux | `r` | | Resize | arrows |
| These keys on one page | `i` | | Leave tmux (all keeps running) | `q` |

**In a terminal other than Ghostty**: `Ctrl+Space`, then the key; for the remote tmux `Ctrl+Space`, then `Ctrl` and the key; `F12` for `0`.
`Alt+1..9`, `Alt+Tab` and `Alt+h/j/k/l` work without it everywhere.

**How it works.** `ghostty-keys.conf` (one `config-file` line in Ghostty's config; tui-zening does it for you) lets Ghostty type the prefix for you. `tmux.conf` looks
at what the pane runs: ssh, mosh, `zen ssh` or a tmux means there is a remote tmux, and the key is passed on to it. A program over ssh with no
tmux on the remote side gets the bare keys; use `Alt` there.

| Mouse | |
|---|---|
| `Option+click` | opens a link, also one behind a text or one that runs over several rows, in the browser where you sit; over ssh without a tmux on your side it goes to the clipboard |
| Drag / double click | copies the marked text / the word, through every layer |
| Wheel | looks back; down to the end returns to the prompt |
| Click | goes to that tab or pane |

(Ghostty's own way to open a link is `Shift+Cmd+click` as soon as a program uses the mouse, and tmux does.)

A new line in an agent's prompt: `Option+Enter`. `Shift+Enter` reaches the agent through both layers too.

For changes: an action is one variable in `tmux.conf`, bound twice (plain and with Ctrl), with two lines in `ghostty-keys.conf` and one place
in `zen keys`. No Shift. The tests press every key in the three cases: local, far with REMOTE off, far with REMOTE on.

## Status Bar

```
 ≋ ZenGarden                      1:project  ◐ 2:Fix the login redirect  ● 3:user@remote
  session   ● 1 waits  ◐ 1 works              CPU 18% │ UMA 8.2G/16G 51% │ GPU 20% │ 14:35 Fri
```

- **Line 0** — Brand pill (left) · tabs (right); too many for the width scroll, the active one stays in view
- **Line 1** — Session pill, PREFIX indicator, agents (left) · CPU · RAM/UMA · GPU · VRAM · time (right)
- **Tab labels**: agent → its task · idle shell → `folder` · program running → `folder>program` · SSH → `user@host`

### Colours

One rule: **cool colours tell things apart, warm ones want something from you.**

| | |
|---|---|
| Sky | in front of you, chosen: the active pane, menus, what you mark |
| Green, violet, teal, … | the tabs by their number; green also: all is well |
| **Amber** | look here: the `●` of a tab that waits, uncommitted changes, a number from 50 % |
| **Coral** | REMOTE mode, a number from 80 % |

The prompt and the setup of tui-zening use the same colours.

### Tabs

Tabs use **native `#{W:...}` tmux format** for instant updates on switch — no `status-interval` delay.

- **Active tab**: rounded pill (Nerd Font) in the colour of the tab
- **Inactive tab**: its name in that colour, no pill
- **Click targets**: tabs are wrapped with explicit tmux mouse ranges for reliable click-to-switch behavior
- **In front**: `●` waits for you, `◐` agent works. **Behind**: `!` new output (not for agents and ssh, which redraw all the time), `Z` zoomed, `|…` several panes

### REMOTE mode

In REMOTE mode (`Option+0`, or F12) all outer tabs dim to grey and the brand pill swaps from blue `≋ ZenGarden` to coral `⇥ REMOTE`. The same key again brings you back.

| Element | Normal mode | REMOTE mode |
|---|---|---|
| Brand pill | Blue `≋ ZenGarden` | Coral `⇥ REMOTE` |
| Active tab | Pill in the colour of the tab | Muted grey pill |
| Inactive tabs | Text in the colour of the tab | Dim grey text |

**Status layout:**
- **UMA machines** (M-series Macs, Jetson/Orin, GB10 UMA): `CPU` · `UMA` · `GPU`
- **Discrete NVIDIA GPU**: `CPU` · `RAM` · `GPU` · `VRAM`
- **No GPU found** (Raspberry Pi): `CPU` · `RAM`

**The numbers:** green, from 50 % amber, from 80 % coral.

## Pane Borders

Persistent header at top of each pane shows `user@host` and pane context:
- **Active pane**: bold green username, sky blue border
- **Active pane details**: `dir`, Python env, and git branch / dirty marker
- **Inactive pane**: dim grey username with `dir` only for lower redraw cost

## Nested tmux Clipboard

Two settings work together for copy through nested tmux layers:

| Setting | Purpose |
|---|---|
| `set-clipboard on` | tmux processes raw OSC 52 from apps and forwards to the outer terminal |
| `allow-passthrough on` | tmux forwards DCS passthrough sequences (active pane only) to the outer terminal |

Copy chain for a TUI app in nested tmux:
```
App sends DCS-wrapped OSC 52
  → inner tmux (allow-passthrough on) strips DCS, forwards raw OSC 52
    → outer tmux (set-clipboard on) processes OSC 52, forwards to terminal
      → Ghostty copies to system clipboard
```

## Scripts

All scripts live in `scripts/` and are deployed to `~/.tmux/scripts/` by `deploy.sh`. Re-deploy syncs the directory to the current script set, so retired helpers are removed too.

| Script | Called from | Purpose |
|---|---|---|
| `agents.sh` | `status-format[1]` | Notices when an agent stops working; marks, bell and counts (see *Who waits for you*) |
| `back.sh` | `agents.sh`, a hook, `zen back` | Notes the open Claude sessions and brings them back (see *After a crash*) |
| `zen.sh` | key bindings, `zen` in a shell | Next waiting tab, servers, reconnecting ssh, lazygit, key sheet |
| `status_stats.sh` | `status-format[1]` | CPU, memory, GPU, with a short cache |
| `ssh_label.sh` | `automatic-rename-format` | Where the ssh in a pane goes |
| `pane_git.sh` | `pane-border-format` | Active pane: `dir`, Python env, git branch and dirty mark; inactive panes: `dir` only |

Where the numbers come from: macOS `iostat`, `vm_stat`, `ioreg`; Linux `/proc/stat` (average since the last look) and
`/proc/meminfo`; Jetson GPU from `/sys`; NVIDIA from one `nvidia-smi` query (a GB10 is told by its name and shows `UMA`).

---

## Taking part

A fault or an idea: [open an issue](https://github.com/roundzero-ai/rz-tmux-zengarden/issues). For a change see [CONTRIBUTING.md](CONTRIBUTING.md);
a weakness in security please [privately](https://github.com/roundzero-ai/rz-tmux-zengarden/security/advisories/new).

## Licence

[MIT](LICENSE). To set up a machine with all of it, use [tui-zening](https://github.com/roundzero-ai/rz-tui-zening).
