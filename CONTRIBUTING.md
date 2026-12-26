# Taking part

Faults and ideas are welcome as [issues](https://github.com/roundzero-ai/rz-tmux-zengarden/issues). For a fault, say which system, terminal and
`tmux -V`, whether you were local or over ssh, which key or click, and what happened.

**Here or there?** Keys, tabs, status bar, marks for agents, `zen`: here. Installing, shell, prompt, Ghostty's look:
[tui-zening](https://github.com/roundzero-ai/rz-tui-zening). This repo never depends on that one.

## A change

1. One topic per pull request. A new behaviour brings a test that fails without it.
2. `bash verify.sh` must pass (`--quick` leaves the tests out). GitHub runs the same.
3. A key: no Shift, the same rule in all three cases (local, far, REMOTE mode), and none that shells or agents use.
   The list of places to change is in AGENTS.md, "Keymap change checklist".
4. This is a public repo: no addresses, host names or user names in code, tests or texts. `verify.sh` looks for them.

`main` is what everyone gets at the next update; there are no numbered releases.
[AGENTS.md](AGENTS.md) has the details, for people and for coding agents.

The tests start tmux servers of their own; the one you work in is not touched.
