# tmux ZenGarden

A clean, modern tmux setup for coding across MacBook Pro, Mac Studio, DGX Spark, and Ubuntu machines via SSH.

## Features

- **256-color + true color** — optimized for Ghostty terminal
- **See which agent waits for you**: `●` in the tab of a Claude Code, Codex, OpenCode, Hermes, omp … session that finished or asks something, `◐` while it works; one key jumps to it; also across ssh and nested tmux
- **One key to a machine**: a menu of your hosts, over ssh that reconnects by itself
- **Two-line status bar**: session · agents · CPU · RAM/UMA · GPU · VRAM · clock
- **Native window tabs** with per-window color cycling and instant updates on switch
- **Mouse-aware window tabs**: outer tabs stay clickable; inner mouse events still pass through in nested setups
- **Vim pane navigation**: `Alt+h/j/k/l` (no prefix) or `prefix + h/j/k/l`
- **Smart pane splits**: bottom-quarter and right-third toggles (create or focus)
- **Nested tmux support**: F12 toggles key passthrough with visual REMOTE mode dimming
- **Ctrl-key layer**: operate inner tmux without toggling REMOTE mode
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

- `prefix + a` (`Alt+a`) goes to the window that has waited longest; `` prefix + ` `` goes back.
- `prefix + w` (`Alt+w`) shows all windows with a live preview.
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

`prefix + s` (`Alt+s`) opens a menu of your machines. It goes to the window of that machine, or opens one with `zen ssh`, which
tries again by itself after a lost connection (sleep, Wi-Fi, reboot); the tmux over there has kept everything.

The list is `~/.config/zening/machines`, one per line: `[name=]ssh-target`. Without it, the hosts of `~/.ssh/config`. In a shell:
`zen go NAME`, `zen ssh TARGET`, `zen keys`.

## Key Bindings

This setup has three layers:

- `outer tmux`: your local tmux session in the current terminal
- `inner tmux`: a nested tmux session, usually over SSH, while outer tmux stays active
- `Ghostty shortcut layer`: optional terminal shortcuts that skip the outer prefix for a small set of bindings

### Outer tmux

Core controls:

| Action | Key |
|---|---|
| Prefix | `Ctrl+Space` |
| Toggle nested passthrough | `F12` |
| Reload config | `prefix + r` |
| Copy mode | `prefix + [` -> `v` select -> `y` yank |
| Keys on one page | `prefix + ?` |

Agents, machines, tools:

| Action | Key |
|---|---|
| Next window that waits for you | `prefix + a` |
| Back to the window before | `` prefix + ` `` |
| Overview of all windows | `prefix + w` |
| Pick a machine | `prefix + s` |
| lazygit in this folder | `prefix + g` |
| Extra shell in this folder | `prefix + e` |

Panes:

| Action | Key |
|---|---|
| Move focus | `Alt+h/j/k/l` or `prefix + h/j/k/l` |
| Resize coarse (3 cells) | `prefix + ←/↓/↑/→` |
| Split horizontal | `prefix + \` |
| Split vertical | `prefix + -` |
| Bottom pane 25% | `prefix + =` |
| Right pane 33% | `prefix + /` |
| Swap pane down / up | `prefix + .` / `prefix + ,` |
| Zoom pane | `prefix + z` |
| Close pane | `prefix + x` |

Windows:

| Action | Key |
|---|---|
| New window | `prefix + c` |
| Select window 1..9 | `Alt+1..9` |
| Next window | `Alt+Tab` |
| Swap window left / right | `prefix + p` / `prefix + n` |

### Inner tmux — Ctrl-key layer

Use this when you want to control an inner tmux session **without** turning on `F12` REMOTE mode.

Rule of thumb:

- prefix-free inner actions use `Ctrl+Alt+...`
- prefix-based inner actions use `outer prefix`, then the matching `Ctrl+...` key
- plain keys after prefix still target the outer tmux

Prefix-free inner actions:

| Action | Key |
|---|---|
| Move inner pane focus | `Ctrl+Alt+h/j/k/l` |
| Select inner window 1..9 | `Ctrl+Alt+1..9` |
| Next inner window | `Ctrl+Alt+Tab` |

Prefix-based inner actions after outer `Ctrl+Space`:

| Action | Key after prefix |
|---|---|
| New inner window | `Ctrl+c` |
| Close inner pane | `Ctrl+x` |
| Toggle inner zoom | `Ctrl+z` |
| Reload inner config | `Ctrl+r` |
| Inner split horizontal | `Ctrl+\` |
| Inner split vertical | `Ctrl+-` |
| Inner bottom pane 25% | `Ctrl+=` |
| Inner right pane 33% | `Ctrl+/` |
| Swap inner pane down / up | `Ctrl+.` / `Ctrl+,` |
| Swap inner window left / right | `Ctrl+p` / `Ctrl+n` |
| Resize inner pane coarse | `Ctrl+←/↓/↑/→` |
| Inner copy mode | `Ctrl+[` |
| Inner next waiting window / window before | `Ctrl+a` / `` Ctrl+` `` |
| Inner overview / machines / lazygit / shell | `Ctrl+w` / `Ctrl+s` / `Ctrl+g` / `Ctrl+e` |

How it works:

- `prefix + c` means "act on outer tmux"
- `prefix + Ctrl+c` means "forward outer prefix + c to inner tmux"
- this keeps outer and inner controls available at the same time, without mode switching

### Ghostty single-keystroke shortcuts (optional)

Defined in **`ghostty-keys.conf`** in this repo (the source of truth for this layer).
tui-zening's `setup.sh` deploys it next to the Ghostty config as `zengarden-keys.conf`,
included via `config-file = ?zengarden-keys.conf`.

Ghostty adds a helper layer on top of tmux:

- `Alt+...` skips the prefix for the full **outer** prefix-based binding set
- `Ctrl+Alt+...` skips the prefix for selected **inner** bindings
- prefix-free inner bindings like `Ctrl+Alt+h/j/k/l` still work natively in tmux and do not need a Ghostty entry

| Action | Ghostty shortcut | Equivalent tmux input |
|---|---|---|
| Outer split horizontal | `Alt+\` | `prefix + \` |
| Outer split vertical | `Alt+-` | `prefix + -` |
| Outer bottom pane 25% | `Alt+=` | `prefix + =` |
| Outer right pane 33% | `Alt+/` | `prefix + /` |
| Outer zoom pane | `Alt+z` | `prefix + z` |
| Outer new window | `Alt+c` | `prefix + c` |
| Outer close pane | `Alt+x` | `prefix + x` |
| Outer swap pane down / up | `Alt+.` / `Alt+,` | `prefix + .` / `prefix + ,` |
| Outer swap window left / right | `Alt+p` / `Alt+n` | `prefix + p` / `prefix + n` |
| Outer resize coarse | `Alt+←/↓/↑/→` | `prefix + ←/↓/↑/→` |
| Outer reload config | `Alt+r` | `prefix + r` |
| Outer copy mode | `Alt+[` | `prefix + [` |
| Outer next waiting window / window before | `Alt+a` / `` Alt+` `` | `prefix + a` / `` prefix + ` `` |
| Outer overview / machines / lazygit / shell | `Alt+w` / `Alt+s` / `Alt+g` / `Alt+e` | `prefix + w` / `s` / `g` / `e` |
| Inner select window 1..9 | `Ctrl+Alt+1..9` | `Ctrl+Alt+1..9` |
| Inner next window | `Ctrl+Alt+Tab` | `Ctrl+Alt+Tab` |
| Inner new window | `Ctrl+Alt+c` | `prefix + Ctrl+c` |
| Inner close pane | `Ctrl+Alt+x` | `prefix + Ctrl+x` |
| Inner zoom toggle | `Ctrl+Alt+z` | `prefix + Ctrl+z` |
| Inner reload config | `Ctrl+Alt+r` | `prefix + Ctrl+r` |
| Inner split horizontal | `Ctrl+Alt+\` | `prefix + Ctrl+\` |
| Inner split vertical | `Ctrl+Alt+-` | `prefix + Ctrl+-` |
| Inner bottom pane 25% | `Ctrl+Alt+=` | `prefix + Ctrl+=` |
| Inner right pane 33% | `Ctrl+Alt+/` | `prefix + Ctrl+/` |
| Inner swap pane down / up | `Ctrl+Alt+.` / `Ctrl+Alt+,` | `prefix + Ctrl+.` / `prefix + Ctrl+,` |
| Inner copy mode | `Ctrl+Alt+[` | `prefix + Ctrl+[` |
| Inner swap window left / right | `Ctrl+Alt+p` / `Ctrl+Alt+n` | `prefix + Ctrl+p` / `prefix + Ctrl+n` |
| Inner resize coarse | `Ctrl+Alt+←/↓/↑/→` | `prefix + Ctrl+←/↓/↑/→` |
| Inner next waiting window / window before | `Ctrl+Alt+a` / `` Ctrl+Alt+` `` | `prefix + Ctrl+a` / `` Ctrl+` `` |
| Inner overview / machines / lazygit / shell | `Ctrl+Alt+w` / `s` / `g` / `e` | `prefix + Ctrl+w` / `s` / `g` / `e` |

`Shift+Enter` (a new line in an agent's prompt) reaches the agent through both layers.

Maintenance rules for future updates:

- Avoid adding bindings that require `Shift` for normal use; prefer letters, arrows, or unshifted punctuation.
- Keep the mapping pattern aligned across layers: outer tmux, inner tmux, then Ghostty shortcut if one exists.
- If an outer binding changes and it has an inner equivalent, update the inner `Ctrl+...` form to match the same semantic action.
- Keep the full outer Ghostty alias set aligned with prefix-based outer actions: resize, split, toggle pane layouts, zoom, new/close, swaps, reload, and copy mode.
- If an action has a Ghostty shortcut, update the matching line in `ghostty-keys.conf` (this repo) at the same time.
- Prefix-free inner bindings belong to tmux root-table bindings; prefix-based inner bindings belong to the `prefix + Ctrl+...` family.
- Document the tmux binding first, then the Ghostty shortcut as a convenience alias.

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

### REMOTE Mode (F12) Tab Dimming

When F12 activates REMOTE mode, all outer window tabs dim to grey and the brand pill swaps from blue `≋ ZenGarden` to coral `⇥ REMOTE`. Press F12 again to resume local control.

On a Mac keyboard F12 is the volume key by default: press `fn+F12`, or turn on "Use F1, F2, etc. keys as standard function keys" in System Settings → Keyboard.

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
