"""The picture at the top of the README: a real tmux with this config and made-up work in it.   uvx --with pyte python docs/hero.py FILE.html"""

import html
import re
import sys
import time
from pathlib import Path

import pyte

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from rig import Server  # noqa: E402

COLS, ROWS = 142, 27
B, D, N = "\033[1m", "\033[38;5;244m", "\033[0m"
blue, green, amber, violet = (f"\033[38;5;{n}m" for n in (75, 114, 214, 183))

AGENT = f"""
{B}> The login test fails now and then. Find out why and fix it.{N}

{green}●{N} I ran it 50 times: it fails when the clock passes midnight
  between the two calls. The token then counts as expired.

{green}●{N} {B}Edit{N} src/session.py
  {D}41{N}   def expired(self, now=None):
  \033[48;5;52m{D}42{N}\033[48;5;52m -     return self.day != date.today()                {N}
  \033[48;5;22m{D}42{N}\033[48;5;22m +     return (now or utcnow()) >= self.expires       {N}

{green}●{N} {B}Run{N} pytest tests/test_login.py --count 200

{violet}✻ Testing… (38 s){N}
"""
SHELL = f"""
{green}~/shop{N} {blue}❯{N} git log --oneline -4
{amber}9f31c0e{N} Cart keeps its order after a reload
{amber}4be27aa{N} Faster search: one index instead of three
{amber}e80d515{N} Say what went wrong when a card is refused
{amber}17c9b02{N} Tests run side by side

{green}~/shop{N} {blue}❯{N} """
SERVER = f"""
{green}~/shop{N} {blue}❯{N} make serve
{D}09:41:07{N} listening on port 8080
{D}09:41:12{N} GET  /            {green}200{N}   4 ms
{D}09:41:12{N} GET  /cart        {green}200{N}   7 ms
{D}09:41:15{N} POST /login       {green}200{N}  31 ms
"""

s = Server("hero")
conf = (s.home / ".tmux.conf")
# No name of the machine that draws it, and the same numbers each time
conf.write_text(conf.read_text().replace("#{user}", "you").replace("#{host_short}", "studio").replace("%H:%M", "09:41").replace("%a %b %d", "Tue Mar 03"))
part = lambda name, label, value, colour: f"#[fg={colour}]{label} {value}#[default]"
line = " #[fg=colour238]│ ".join((part("", "CPU", " 23%", "colour114"), part("", "UMA", "41G/128G 32%", "colour114"), part("", "GPU", " 64%", "colour214")))
(s.home / ".tmux/scripts/status_stats.sh").write_text(f"#!/bin/sh\nprintf '%s' '{line}'\n")
(s.home / ".tmux/scripts/agents.sh").write_text("#!/bin/sh\nprintf '%s' '#[fg=colour214]#[bold]● 1 waits#[nobold]  #[fg=colour75]◐ 2 work'\n")
(s.home / ".tmux/scripts/pane_git.sh").write_text("#!/bin/sh\nprintf '%s' '#[fg=colour244]dir:#[fg=colour75] shop'; [ \"$3\" = 1 ] && printf '%s' ' #[fg=colour244]git:#[fg=colour214] fix/login*'\n")
for name, text in (("agent", AGENT), ("shell", SHELL), ("server", SERVER)):
    (s.home / name).write_text(text.strip("\n"))
show = lambda name: f"cat {s.home}/{name}; exec sleep 999"
try:
    s.start(show("agent"))
    s.tmux("set-option", "-gw", "monitor-activity", "off")
    s.tmux("rename-session", "studio")
    s.tmux("set-option", "-g", "default-size", f"{COLS}x{ROWS}")
    s.tmux("rename-window", "Fix the login test")
    for name in ("Review the API docs", "Port the search", "you@bigbox", "notes"):
        s.tmux("new-window", "-d", "-n", name, "sleep 999")
    term = s.attach(COLS, ROWS)
    time.sleep(0.5)
    s.tmux("split-window", "-h", "-l", "44%", show("shell"))
    s.tmux("split-window", "-v", "-l", "45%", show("server"))
    s.tmux("select-pane", "-t", "1")
    for window in (":1", ":3"):
        s.tmux("set-option", "-w", "-t", window, "@zen_busy", "1")
    s.tmux("select-window", "-t", "1")
    s.tmux("respawn-window", "-k", "-t", "2", "sleep 1; printf '\\a'; exec sleep 999")
    s.tmux("select-window", "-t", "1")
    s.tmux("rename-window", "-t", "2", "Review the API docs")
    time.sleep(2)
    s.tmux("refresh-client")
    time.sleep(1.5)
    screen = pyte.Screen(COLS, ROWS)
    # Without what is no drawing (questions to the terminal, key modes, link addresses): pyte does not know it
    pyte.ByteStream(screen).feed(re.sub(rb"\x1b\[[<>=?][0-9;:$]*[a-zA-Z]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1bP[^\x1b]*\x1b\\", b"", term.seen))
finally:
    s.close()

NAMED = dict(black="#16161c", red="#ff6b6b", green="#87d787", brown="#ffaf00", blue="#5fafff", magenta="#d7afff", cyan="#00ffff", white="#d0d0d0")
colour = lambda c, default: default if c == "default" else NAMED.get(c, "#" + c if len(c) == 6 else default)
rows = []
for y in range(ROWS):
    row = ""
    for x in range(COLS):
        c = screen.buffer[y][x]
        fg, bg = colour(c.fg, "#d8d8de"), colour(c.bg, "transparent")
        if c.reverse:
            fg, bg = ("#16161c" if bg == "transparent" else bg), fg
        row += f'<i style="color:{fg};background:{bg}{";font-weight:700" if c.bold else ""}">{html.escape(c.data) or " "}</i>'
    rows.append(f"<div>{row}</div>")
Path(sys.argv[1]).write_text(f"""<!DOCTYPE html><meta charset="utf-8"><style>
html{{background:linear-gradient(135deg,#2b3a55,#5b4a7a 55%,#a86a72) 0 0/100% 620px no-repeat;height:620px}}body{{margin:0;padding:26px}}
main{{background:#16161ce8;border-radius:12px;box-shadow:0 18px 50px #0009;padding:12px 14px 16px;width:max-content}}
p{{margin:0 0 10px;height:12px}}p b{{display:inline-block;width:12px;height:12px;border-radius:9px;margin-right:8px}}
div{{height:18px;white-space:pre;font:13px/18px "JetBrainsMono NFM","JetBrainsMono Nerd Font Mono",Menlo,monospace;display:flex}}
i{{font-style:normal;display:inline-block;width:8px;height:18px;overflow:visible}}
</style><main><p><b style="background:#ff5f57"></b><b style="background:#febc2e"></b><b style="background:#28c840"></b></p>{"".join(rows)}</main>""")
