# tmux ZenGarden

A clean, modern tmux setup for coding across MacBook Pro, Mac Studio, DGX Spark, and Ubuntu machines via SSH.

## Features

- **256-color + true color** — optimized for Ghostty terminal
- **See which agent waits for you**: `●` in the tab of a Claude Code, Codex, OpenCode, Hermes, omp … session that finished or asks something, `◐` while it works; one key jumps to it; also across ssh and nested tmux
- **One key to a machine**: a menu of your hosts, over ssh that reconnects by itself
- **Two-line status bar**: session · agents · CPU · RAM/UMA · GPU · VRAM · clock
- **Native window tabs** with per-window color cycling and instant updates on switch
- **Mouse-aware window tabs**: outer tabs stay clickable; inner mouse events still pass through in nested setups
- **Vim pane navigation**: `Option+h/j/k/l`
- **Smart pane splits**: bottom-quarter and right-third toggles (create or focus)
- **Nested tmux support**: Option+0 hands all keys to the remote tmux, with a visible REMOTE mode
- **Links that open**: Option+click, also through ssh and two layers of tmux (tmux 3.4 or newer)
- **One rule for keys**: `Alt` for the tmux in front of you, `Ctrl+Alt` for the one on the remote machine
- **Cross-platform**: Apple Silicon, Jetson/Orin, GB10 UMA, and Linux PCs with discrete NVIDIA GPUs

## Quick Deploy

```bash
# On any machine (local or via SSH):
bash deploy.sh

# Deploy and load it into the running tmux (sessions and programs go on):
bash deploy.sh --reload
```

For full environment setup (Ghostty, oh-my-posh theme, fonts, this config) use
**[roundzero-ai/rz-tui-zening](https://github.com/roundzero-ai/rz-tui-zening)** — its `setup.sh` consumes this repo.

## Who waits for you

With several coding agents open, the question is always which one needs you. The tabs and the status bar answer it:

| Mark | Meaning |
|---|---|
| `◐` | an agent works in this window |
| `●` (amber) | it finished or asks something, and you have not looked since |

- `Option+a` goes to the window that has waited longest; `` Option+` `` goes back.
- `Option+w` shows all windows with a live preview.
- A tab of an agent is named after its task (the title the agent sets), not `folder>claude`.
- A command that ran 30 s or longer marks its window too (with tui-zening's shell file).

**How it works.** `scripts/agents.sh` compares each agent's screen with the one a few seconds before. A working agent redraws
all the time; one that waits stands still. When it stops, the script rings the **terminal bell** in that pane, unless you are
looking at it. tmux marks the window and passes the bell on to the terminal around it, so the mark also appears on the outer tab
when the agent runs in a tmux on another machine, and Ghostty asks for attention when it is not in front.

- Nothing to set up in the agents, no hooks. A new agent needs only its program name in `@zen_agents` in `tmux.conf`.
- You hear of it 7 to 12 seconds after the agent stopped. Work shorter than two looks (up to 10 s) is not noticed.
- Only checksums of the screen are kept (in `$TMPDIR`), never text.

## Machines

`Option+s` opens a menu of your machines. It goes to the window of that machine, or opens one with `zen ssh`, which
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

| Agents, machines, tools | Key | | Windows and panes | Key |
|---|---|---|---|---|
| Next window that waits for you | `a` | | Go to window / next | `1`..`9` / `Tab` |
| Back to the window before | `` ` `` | | New window | `c` |
| Overview with live preview | `w` | | Move window left / right | `;` / `'` |
| Pick a machine | `s` | | Move focus | `h` `j` `k` `l` |
| lazygit in this folder | `g` | | Split right / below | `\` / `-` |
| Extra shell in this folder | `e` | | Third on the right / quarter below | `/` / `=` |
| Copy mode (`v` select, `y` copy) | `[` | | Zoom / close | `z` / `x` |
| Paste | `]` | | Swap pane down / up | `.` / `,` |
| Reload tmux | `r` | | Resize | arrows |
| These keys on one page | `i` | | Leave tmux (all keeps running) | `q` |

**In a terminal other than Ghostty**: `Ctrl+Space`, then the key; for the remote tmux `Ctrl+Space`, then `Ctrl` and the key; `F12` for `0`.
`Alt+1..9`, `Alt+Tab` and `Alt+h/j/k/l` work without it everywhere.

**How it works.** `ghostty-keys.conf` (deployed by tui-zening as `zengarden-keys.conf`) lets Ghostty type the prefix for you. `tmux.conf` looks
at what the pane runs: ssh, mosh, `zen ssh` or a tmux means there is a remote tmux, and the key is passed on to it. A program over ssh with no
tmux on the remote side gets the bare keys; use `Alt` there.

| Mouse | |
|---|---|
| `Option+click` | opens a link, also one behind a text, in the browser where you sit; over ssh without a tmux on your side it goes to the clipboard |
| Drag / double click | copies the marked text / the word, through every layer |
| Wheel | looks back; down to the end returns to the prompt |
| Click | goes to that tab or pane |

(Ghostty's own way to open a link is `Shift+Cmd+click` as soon as a program uses the mouse, and tmux does.)

A new line in an agent's prompt: `Option+Enter`. `Shift+Enter` reaches the agent through both layers too.

For changes: an action is one variable in `tmux.conf`, bound twice (plain and with Ctrl), with two lines in `ghostty-keys.conf` and one place
in `zen keys`. No Shift. The tests press every key in the three cases: local, far with REMOTE off, far with REMOTE on.

## Status Bar

```
 ≋ ZenGarden                      1:project  2:Fix the login redirect ◐  3:user@remote ●
  session   ● 1 waits  ◐ 1 works              CPU 18% │ UMA 8.2G/16G 51% │ GPU 20% │ 14:35 Fri
```

- **Line 0** — Brand pill (left) · window tabs (right); too many for the width scroll, the active one stays in view
- **Line 1** — Session pill, PREFIX indicator, agents (left) · CPU · RAM/UMA · GPU · VRAM · time (right)
- **Window tab labels**: agent → its task · idle shell → `folder` · program running → `folder>program` · SSH → `user@host`

### Window Tab Styling

Tabs use **native `#{W:...}` tmux format** for instant updates on switch — no `status-interval` delay.

- **Active tab**: Nerd Font rounded pill with colored background
- **Inactive tab**: dim colored text, no pill
- **Click targets**: tabs are wrapped with explicit tmux mouse ranges for reliable click-to-switch behavior
- **Flags**: `●` waits for you, `◐` agent works, `!` new output (not for agents and ssh, which redraw all the time), `Z` zoomed, `|…` several panes

### REMOTE mode

In REMOTE mode (`Option+0`, or F12) all outer window tabs dim to grey and the brand pill swaps from blue `≋ ZenGarden` to coral `⇥ REMOTE`. The same key again brings you back.

| Element | Normal mode | REMOTE mode |
|---|---|---|
| Brand pill | Blue `≋ ZenGarden` | Coral `⇥ REMOTE` |
| Active tab | Per-window colored pill | Muted grey pill |
| Inactive tabs | Dim per-window colored text | Dim grey text |

**Status layout:**
- **UMA machines** (M-series Macs, Jetson/Orin, GB10 UMA): `CPU` · `UMA` · `GPU`
- **Discrete NVIDIA GPU**: `CPU` · `RAM` · `GPU` · `VRAM`
- **No GPU found** (Raspberry Pi): `CPU` · `RAM`

**Status colors (line 1 stats):**
- Green → normal
- Orange → moderate (>=50%)
- Red → high (>=80%)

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
| `zen.sh` | key bindings, `zen` in a shell | Next waiting window, machines, reconnecting ssh, lazygit, key sheet |
| `status_stats.sh` | `status-format[1]` | CPU, memory, GPU, with a short cache |
| `ssh_label.sh` | `automatic-rename-format` | Where the ssh in a pane goes |
| `pane_git.sh` | `pane-border-format` | Active pane: `dir`, Python env, git branch and dirty mark; inactive panes: `dir` only |

Where the numbers come from: macOS `iostat`, `vm_stat`, `ioreg`; Linux `/proc/stat` (average since the last look) and
`/proc/meminfo`; Jetson GPU from `/sys`; NVIDIA from one `nvidia-smi` query (a GB10 is told by its name and shows `UMA`).

---

## Licence

[MIT](LICENSE). To set up a machine with all of it, use [tui-zening](https://github.com/roundzero-ai/rz-tui-zening).
