"""End to end on real tmux servers with private sockets: python3 -m unittest discover -s tests"""

import base64
import os
import re
import shutil
import shlex
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from rig import REPO, Server, wait

# Writes each read from the keyboard as one line; asks for extended keys the way coding agents do
KEYLOG = r'''import os, sys, tty
out = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_APPEND)
tty.setraw(0)
os.write(1, sys.argv[2].encode().decode("unicode_escape").encode())
os.write(out, b"ready\n")
while True:
    os.write(out, repr(os.read(0, 99)).encode() + b"\n")
'''

# Works (its screen changes) while the file exists, then stands still
AGENT = r'''import os, sys, time
n = 0
print("agent", flush=True)
while True:
    if os.path.exists(sys.argv[1]):
        n += 1
        print(f"\rworking {n}", end="", flush=True)
    time.sleep(0.2)
'''


def ghostty_keys():
    """{'alt+a': b'...'} from ghostty-keys.conf"""
    found = {}
    for line in (REPO / "ghostty-keys.conf").read_text().splitlines():
        if m := re.match(r"keybind = (.+?)=text:(.+)$", line):
            found[m[1]] = m[2].encode().decode("unicode_escape").encode()
    return found


class Case(unittest.TestCase):
    def server(self, name, command="/bin/sh"):
        s = Server(name)
        self.addCleanup(s.close)
        return s.start(command) if command else s

    def inside(self, inner):
        """An outer server whose window shows the inner one, like ssh would."""
        return self.server("outer", f"exec env -u TMUX -u TMUX_PANE HOME={inner.home} TMUX_TMPDIR={inner.home} TERM=xterm-256color tmux -L zg attach")

    def keylog(self, s, asks=r"\033[>4;2m"):
        log = s.home / "keys"
        (s.home / "keylog.py").write_text(KEYLOG)
        return log, f"python3 {s.home}/keylog.py {log} '{asks}'"


class Keys(Case):
    def test_shift_enter_reaches_the_agent_through_every_layer(self):
        for nested in (False, True):
            with self.subTest(nested=nested):
                s = self.server("keys", None)
                log, command = self.keylog(s)
                s.start(command)
                term = (self.inside(s) if nested else s).attach()
                wait(log.exists, "the key log")
                term.read(1)
                term.send(b"\x1b[27;2;13~")
                wait(lambda: len(log.read_text().splitlines()) > 1, "the key")
                self.assertIn(log.read_text().splitlines()[1], (r"b'\x1b[27;2;13~'", r"b'\x1b[13;2u'"))

    def test_plain_keys_stay_plain(self):
        """Typing in a shell must not change because the terminal now reports extended keys."""
        plain = {b"a": b"a", b"\r": b"\r", b"\t": b"\t", b"\x7f": b"\x7f", b"\x1b": b"\x1b", b"\x03": b"\x03", b"\x12": b"\x12",
                 b"\x1b[27;5;99~": b"\x03", b"\x1b[27;5;114~": b"\x12", b"\x1b[27;3;98~": b"\x1bb", b"\x1bp": b"\x1bp", b"\x1b\r": b"\x1b\r", b"\x1bt": b"\x1bt", b"\x1bo": b"\x1bo", b"\x1b[A": b"\x1b[A", b"\x1b[1;5C": b"\x1b[1;5C",
                 "é".encode(): "é".encode(), "修".encode(): "修".encode()}
        for nested in (False, True):
            s = self.server("plain", None)
            log, command = self.keylog(s, "")
            s.start(command)
            term = (self.inside(s) if nested else s).attach()
            wait(log.exists, "the key log")
            term.read(1)
            for sent, expected in plain.items():
                with self.subTest(nested=nested, sent=sent):
                    before = len(log.read_text().splitlines())
                    term.send(sent)
                    wait(lambda: len(log.read_text().splitlines()) > before, "the key")
                    self.assertEqual(log.read_text().splitlines()[-1], repr(expected))

    def test_every_ghostty_key_has_its_binding_in_both_layers(self):
        s = self.server("binds")
        prefix = {shlex.split(line.split()[3 if line.split()[1] != "-r" else 4])[0] for line in s.tmux("list-keys", "-T", "prefix").splitlines()}
        names = {"backslash": "\\", "minus": "-", "equal": "=", "slash": "/", "left_bracket": "[", "right_bracket": "]", "semicolon": ";", "quote": "'", "comma": ",", "period": ".", "backquote": "`",
                 "left": "Left", "down": "Down", "up": "Up", "right": "Right"}
        outer, inner = set(), set()
        for combo in ghostty_keys():
            *mods, key = combo.split("+")
            if key in "1234567890" or key == "tab":
                continue
            (inner if "ctrl" in mods else outer).add(key)
            want = ("C-" if "ctrl" in mods else "") + names.get(key, key)
            if want not in prefix:          # one key under two names to tmux before 3.5; the tests below press both
                want = {"C-[": "Escape", "C-i": "Tab"}.get(want, want)
            self.assertIn(want, prefix, combo)
        self.assertEqual(outer, inner, "every Alt key has its Ctrl+Alt twin")

    def test_keys_act_on_the_layer_they_name(self):
        inner = self.server("inner")
        outer = self.inside(inner)
        term = outer.attach()
        wait(lambda: inner.tmux("list-clients"), "the inner client")
        term.read(1)
        keys = ghostty_keys()
        count = lambda s: int(s.show("#{session_windows}"))
        term.send(keys["alt+c"])
        wait(lambda: count(outer) == 2, "a new outer window")
        self.assertEqual(count(inner), 1)
        term.send(keys["alt+backquote"])
        wait(lambda: outer.show("#{window_index}") == "1", "the window before")
        term.read(0.5)
        term.send(keys["ctrl+alt+c"])
        wait(lambda: count(inner) == 2, "a new inner window")
        term.send(keys["ctrl+alt+backquote"])
        wait(lambda: inner.show("#{window_index}") == "1", "the inner window before")
        term.send(keys["ctrl+alt+2"])
        wait(lambda: inner.show("#{window_index}") == "2", "inner window 2")
        term.send(keys["ctrl+alt+backslash"])
        wait(lambda: inner.show("#{window_panes}") == "2", "an inner split")
        self.assertEqual(outer.show("#{window_panes}"), "1")
        for key, s in (("alt+w", outer), ("ctrl+alt+w", inner), ("alt+left_bracket", outer), ("ctrl+alt+left_bracket", inner)):
            term.send(keys[key])
            wait(lambda: s.show("#{pane_in_mode}") == "1", f"the overview of {key}")
            term.send(b"q")
            wait(lambda: s.show("#{pane_in_mode}") == "0", f"the end of {key}")

    def test_f12_hands_all_keys_to_the_inner_tmux_and_back(self):
        inner = self.server("inner")
        outer = self.inside(inner)
        outer.tmux("new-window", "-d")
        term = outer.attach()
        wait(lambda: inner.tmux("list-clients"), "the inner client")
        term.read(1)
        keys = ghostty_keys()
        count = lambda s: int(s.show("#{session_windows}"))
        state = lambda: (outer.tmux("show-options", "-Aqv", "key-table"), outer.tmux("show-options", "-Aqv", "prefix"))
        for turn in (1, 2):
            with self.subTest(turn=turn):
                was = count(outer), count(inner)
                term.seen = b""
                term.send(b"\x1b[24~")
                wait(lambda: state() == ("off", "None"), "REMOTE on")
                wait(lambda: "⇥ REMOTE" in term.seen.decode(errors="replace"), "the REMOTE pill")
                term.send(keys["alt+c"])
                wait(lambda: count(inner) == was[1] + 1, "a new inner window with the outer key")
                term.send(b"\x00c")
                wait(lambda: count(inner) == was[1] + 2, "a new inner window with Ctrl+Space c")
                term.send(b"\x1b1")
                wait(lambda: inner.show("#{window_index}") == "1", "Alt+1 inside")
                self.assertEqual((count(outer), outer.show("#{window_index}")), (was[0], "1"))
                term.seen = b""
                term.send(b"\x1b[24~")
                wait(lambda: state() == ("root", "C-Space"), "REMOTE off")
                wait(lambda: "≋ ZenGarden" in term.seen.decode(errors="replace"), "the blue pill")
                term.send(b"\x1b2")
                wait(lambda: outer.show("#{window_index}") == "2", "Alt+2 outside")
                term.send(b"\x1b1")
                term.send(keys["alt+c"])
                wait(lambda: count(outer) == was[0] + 1, "a new outer window")
                self.assertEqual(count(inner), was[1] + 2)
                term.send(b"\x1b1")

    # In halves, so that they run side by side
    def test_one_rule_local(self):
        self.one_rule("local", 0)

    def test_one_rule_local_2(self):
        self.one_rule("local", 1)

    def test_one_rule_far(self):
        self.one_rule("far", 0)

    def test_one_rule_far_2(self):
        self.one_rule("far", 1)

    def test_one_rule_far_in_remote_mode(self):
        self.one_rule("far, REMOTE", 0)

    def test_one_rule_far_in_remote_mode_2(self):
        self.one_rule("far, REMOTE", 1)

    def one_rule(self, case, half):
        """Alt: the tmux in front. Ctrl+Alt: the far one, without one the same as Alt. REMOTE: both the far one.
        And no key ever ends up as text in the program."""
        keys = {k: v for k, v in ghostty_keys().items() if k.split("+")[-1] not in "gesriq0"}       # popups and menus, see below
        plain = {"h": b"h", "l": b"l", **{str(n): b"%d" % n for n in (1, 2, 3)}, "tab": b"\t"}
        keys.update({f"alt+{k}": b"\x1b" + v for k, v in plain.items()})
        keys.update({"ctrl+alt+h": b"\x1b[104;7u", "ctrl+alt+l": b"\x1b[108;7u"})
        shape = "#{window_id} #{window_index} #{pane_id} #{pane_index} #{window_panes} #{window_zoomed_flag} #{pane_in_mode} #{session_windows}"
        sizes = " #{pane_width}x#{pane_height} of #{window_width}x#{window_height}"
        silent = {"a", "r", "x", "4", "5", "6", "7", "8", "9", "1", "right_bracket", "down", "up"}      # nothing to see from here
        inner = self.server("inner", None)
        log, command = self.keylog(inner, "")
        inner.start(command)
        outer = self.inside(inner) if case != "local" else None
        servers = [s for s in (outer, inner) if s]
        term = servers[0].attach()
        wait(log.exists, "the key log")
        term.read(1)
        if "REMOTE" in case:
            term.send(b"\x1b[24~")
        for combo, sent in list(keys.items())[half::2]:
            name = combo.split("+")[-1]
            with self.subTest(case=case, key=combo):
                for s in servers:       # window 2 of 3, its left pane active
                    first = s.tmux("list-windows", "-F", "#{window_id}#{?@first,!,}").splitlines()
                    first = next((w[:-1] for w in first if w.endswith("!")), first[0])
                    s.tmux("set-option", "-w", "-t", first, "@first", "1")
                    main = s.tmux("list-panes", "-t", first, "-F", "#{pane_id}#{?@main,!,}").splitlines()
                    main = next((p[:-1] for p in main if p.endswith("!")), main[0])
                    s.tmux("set-option", "-p", "-t", main, "@main", "1")
                    s.tmux("copy-mode", "-q", "-t", main)
                    s.tmux("kill-window", "-a", "-t", first)
                    s.tmux("kill-pane", "-a", "-t", main)
                    s.tmux("split-window", "-d", "-h", "-t", main, "sleep 999")
                    s.tmux("swap-pane", "-d", "-s", f"{first}.1", "-t", main, check=False)
                    s.tmux("select-pane", "-t", main)
                    s.tmux("new-window", "-d", "-b", "-t", first, "sleep 999")
                    s.tmux("new-window", "-d", "-a", "-t", first, "sleep 999")
                    s.tmux("select-window", "-t", "main:1")
                    s.tmux("select-window", "-t", first)
                    s.tmux("select-pane", "-t", main)
                state = lambda: [s.show(shape + sizes) for s in servers]
                before = None
                while before != state():        # until a new size has reached the inner one
                    before = state()
                    term.read(0.25)
                typed = log.read_text()
                term.send(sent)
                end = time.time() + (0.3 if name in silent | {"2", "h"} else 3)       # a busy machine is slow
                while time.time() < end and [s.show(shape + sizes) for s in servers] == before:
                    term.read(0.1)
                term.read(0.2)
                if name == "x":
                    term.send(b"n")
                after = [s.show(shape + sizes) for s in servers]
                self.assertEqual(log.read_text(), typed, "typed into the program")
                want = servers[0] if case == "local" or (case == "far" and "ctrl" not in combo) else inner
                # A split outside makes the inner one smaller: that alone is no action in there
                acted = lambda s, a, b: a != b and (s is outer or a.split(" of ")[1] == b.split(" of ")[1] or a.split(" ")[:8] != b.split(" ")[:8])
                changed = [s for s, a, b in zip(servers, before, after) if acted(s, a, b)]
                if changed or name not in silent | {"2", "h"}:
                    self.assertEqual(changed, [want])
        for s in reversed(servers):
            s.close()

    def test_popups_and_menus_follow_the_same_rule(self):
        s = self.server("popup")
        (s.home / ".config/zening").mkdir(parents=True)
        (s.home / ".config/zening/machines").write_text("mini=me@mini.example\n")
        s.tmux("respawn-pane", "-k", "-c", str(s.home))
        term = s.attach()
        term.read(1)
        for mods in ("alt", "ctrl+alt"):
            for key, sign, leave in (("s", "mini", b"q"), ("g", "No git repository", b"q"), ("e", "popup-shell", b"exit\r"), ("r", "Config reloaded", b""), ("i", "same as Option", b" ")):
                with self.subTest(key=f"{mods}+{key}"):
                    term.seen = b""
                    term.send(ghostty_keys()[f"{mods}+{key}"])
                    term.read(0.7)
                    if key == "e":
                        term.send(b"echo popup-sh''ell\r")
                    wait(lambda: sign in re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", term.seen.decode(errors="replace"))
                         or (key == "g" and "lazygit is not installed" in term.seen.decode(errors="replace")), sign)
                    term.send(leave)
                    term.read(0.7)

    def test_ghostty_needs_no_shift_no_prefix_and_no_f_key(self):
        keys = ghostty_keys()
        self.assertEqual([k for k in keys if "shift" in k or "space" in k or re.search(r"\+f\d", k) or not re.match("(ctrl\\+)?alt\\+", k)], [])
        s = self.server("remote")
        term = s.attach()
        for key, table in (("alt+0", "off"), ("alt+0", "root"), ("ctrl+alt+0", "off"), ("ctrl+alt+0", "root")):
            term.send(keys[key])
            wait(lambda: s.tmux("show-options", "-Aqv", "key-table") == table, f"{key} -> {table}")
        for key in ("alt+q", "ctrl+alt+q"):
            term.send(keys[key])
            wait(lambda: not s.tmux("list-clients"), f"{key} leaves")
            self.assertEqual(s.show("#{session_windows}", "main"), "1")
            term = s.attach()
            term.read(0.5)

    def test_the_key_page_knows_every_key(self):
        names = {"backslash": "\\", "minus": "-", "equal": "=", "slash": "/", "left_bracket": "[", "right_bracket": "]", "comma": ",", "period": ".",
                 "backquote": "`", "semicolon": ";", "quote": "'"}
        used = {names.get(k.split("+")[-1], k.split("+")[-1]) for k in ghostty_keys()} - {"left", "right", "up", "down", "tab"} | set("hjkl")
        s = self.server("page")
        text = subprocess.run(["bash", "-c", f"sed -n '/^keys()/,/^}}/p' {s.home}/.tmux/scripts/zen.sh"], capture_output=True, text=True).stdout
        drawn = {k.replace("\\\\", "\\").replace("\\`", "`") for k in re.findall(r'"\$\w+\|(\S+?)\|', text)}
        self.assertEqual(used - drawn, set())
        self.assertEqual(drawn - used, {"Tab"})
        page = (REPO / "docs/keyboard.html").read_text()
        self.assertEqual({k for k in used if not k.isdigit() and not re.search(r"""(^|[\s,{])(['"]?)%s\2:\['(tab|pane|go|tool|far)'""" % re.escape(k.replace("\\", "\\\\")), page)}, set())
        small = subprocess.run([str(s.home / ".tmux/scripts/zen.sh"), "keys"], env=s.env, stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
        self.assertEqual({k for k in used if not k.isdigit() and not re.search(rf"(^|\s){re.escape(k)}\s", small)}, set())

    def test_a_second_load_adds_nothing(self):
        s = self.server("reload")
        before = [s.tmux("show-options", "-s"), s.tmux("show-options", "-g"), s.tmux("list-keys")]
        self.assertEqual(s.tmux("source-file", str(s.home / ".tmux.conf")), "")
        self.assertEqual([s.tmux("show-options", "-s"), s.tmux("show-options", "-g"), s.tmux("list-keys")], before)


class Mouse(Case):
    """Clicks, wheel, copying and links, as a real terminal sends them, in the three cases of the keys."""

    LINES = "for i in $(seq 1 80); do echo line-$i; done; echo alpha bravo-charlie delta; printf '\\033]8;;https://example.com/a?b=1&c=(2)\\033\\\\hidden link\\033]8;;\\033\\\\\\n'; echo 'see https://example.org/x_(y), or https://example.net/z.'"

    def mouse(self, term, x, y, button=0, up=True):
        term.send(b"\x1b[<%d;%d;%dM" % (button, x, y))
        if up:
            term.send(b"\x1b[<%d;%d;%dm" % (button, x, y))

    def find(self, s, text, outer=None):
        """Column and row on the terminal of a text in the pane of s."""
        rows = s.tmux("capture-pane", "-p").split("\n")
        y = max(i for i, row in enumerate(rows) if text in row and "echo" not in row)
        x = rows[y].index(text)
        for t in {s, outer} - {None}:
            left, top = map(int, t.show("#{pane_left} #{pane_top}").split())
            x, y = x + left, y + top + 2          # two status lines on top
        return x + 1, y + 1

    def cases(self):
        for case in ("local", "far", "far, REMOTE"):
            inner = self.server("inner")
            outer = self.inside(inner) if case != "local" else None
            top = outer or inner
            term = top.attach()
            term.read(1)
            inner.tmux("send-keys", f"clear; {self.LINES}", "Enter")
            wait(lambda: "example.net/z" in inner.tmux("capture-pane", "-p").split("; echo")[-1], "the text")
            term.read(0.5)
            if "REMOTE" in case:
                term.send(b"\x1b[24~")
            yield case, term, top, inner, outer
            for s in {top, inner}:
                s.close()

    def test_wheel_drag_and_double_click(self):
        for case, term, top, inner, outer in self.cases():
            copied = lambda text: base64.b64encode(text.encode()) in term.seen
            # Wheel up looks back, wheel down comes back to the prompt
            for _ in range(3):
                self.mouse(term, 20, 20, 64, up=False)
            wait(lambda: inner.show("#{pane_in_mode} #{e|>:#{scroll_position},0}") == "1 1", "looking back")
            if outer:
                self.assertEqual(outer.show("#{pane_in_mode}"), "0")
            for _ in range(5):
                self.mouse(term, 20, 20, 65, up=False)
            wait(lambda: inner.show("#{pane_in_mode}") == "0", "the prompt again")
            # Drag over a text: in the clipboard of the terminal outside, and no selection left
            x, y = self.find(inner, "bravo-charlie", outer)
            term.seen = b""
            term.send(b"\x1b[<0;%d;%dM" % (x, y))
            for step in (3, 8, 12):
                term.send(b"\x1b[<32;%d;%dM" % (x + step, y))
            term.send(b"\x1b[<0;%d;%dm" % (x + 12, y))
            wait(lambda: copied("bravo-charlie"), "the copied text outside")
            wait(lambda: inner.show("#{pane_in_mode}") == "0", "the end of the selection")
            # Double click: the word
            x, y = self.find(inner, "delta", outer)
            time.sleep(0.6)
            term.seen = b""
            term.send((b"\x1b[<0;%d;%dM\x1b[<0;%d;%dm" % (x + 1, y, x + 1, y)) * 2)
            wait(lambda: copied("delta"), "the copied word outside")

    def test_a_click_chooses_a_pane_and_a_tab(self):
        for case, term, top, inner, outer in self.cases():
            inner.tmux("split-window", "-h", "exec sleep 99")
            inner.tmux("new-window", "-d", "exec sleep 99")
            top.tmux("new-window", "-d", "exec sleep 99")
            term.read(0.5)
            for x, pane in ((20, "1"), (150, "2"), (20, "1")):
                self.mouse(term, x, 20)
                wait(lambda: inner.show("#{pane_index}") == pane, f"pane {pane}")
            servers = [(inner, 3 + int(outer.show("#{pane_top}")) if outer else 1)] + ([(outer, 1)] if outer else [])
            for s, row in servers:
                for want in ("2", "1"):
                    for x in range(199, 60, -4):
                        self.mouse(term, x, row)
                        if s.show("#{window_index}") == want:
                            break
                    self.assertEqual(s.show("#{window_index}"), want, "the tab under the mouse")

    def test_a_program_with_a_mouse_gets_its_clicks(self):
        for nested in (False, True):
            with self.subTest(nested=nested):
                s = self.server("prog", None)
                log, command = self.keylog(s, r"\033[?1002h\033[?1006h")
                s.start(command)
                term = (self.inside(s) if nested else s).attach()
                wait(log.exists, "the key log")
                term.read(1)
                y = 8 if nested else 6
                for button in (0, 64, 8):       # click, wheel, Option+click where no link is
                    self.mouse(term, 10, y, button, up=button != 64)
                    term.read(0.8)          # longer than a double click, also on a busy machine
                    wait(lambda: rf"\x1b[<{button};10;" in log.read_text(), f"button {button}")

    def test_option_click_opens_the_link_on_this_side(self):
        for case, term, top, inner, outer in self.cases():
            # The browser of each side writes down what it gets; a session over ssh has none
            for s in {top, inner}:
                (s.home / ".local/bin").mkdir(parents=True)
                for name in ("open", "xdg-open"):
                    (s.home / ".local/bin" / name).write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> {s.home}/opened\n')
                    (s.home / ".local/bin" / name).chmod(0o755)
                s.tmux("set-environment", "DISPLAY", ":9")
                s.tmux("set-environment", "-gu", "SSH_CONNECTION", check=False)
                s.tmux("set-environment", "-r", "SSH_CONNECTION")
            opened = lambda: (top.home / "opened").read_text().splitlines() if (top.home / "opened").exists() else []
            links = [("see https", 8, "https://example.org/x_(y)"), ("example.net", 2, "https://example.net/z")]
            if inner.show("#{m/r:^3\\.[0-3],#{version}}") == "0":
                links.insert(0, ("hidden link", 3, "https://example.com/a?b=1&c=(2)"))
            for n, (text, offset, url) in enumerate(links, 1):
                x, y = self.find(inner, text, outer)
                self.mouse(term, x + offset, y, 8)
                wait(lambda: len(opened()) >= n, f"{url} to open")
                self.assertEqual(opened()[-1], url)
            if outer:
                self.assertFalse((inner.home / "opened").exists(), "a browser on the far machine")
            # Over ssh without a tmux on this side: into the clipboard
            top.tmux("set-environment", "SSH_CONNECTION", "192.0.2.1 1 192.0.2.2 22")
            term.read(0.5)          # at once it would be a double click, which opens nothing twice
            term.seen = b""
            self.mouse(term, x + offset, y, 8)
            wait(lambda: base64.b64encode(url.encode()) in term.seen, "the link in the clipboard")
            self.assertEqual(len(opened()), len(links))

    def test_the_link_under_the_mouse_and_all_of_it(self):
        s = self.server("wrap", None)
        (s.home / ".local/bin").mkdir(parents=True)
        for name in ("open", "xdg-open"):
            (s.home / ".local/bin" / name).write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> {s.home}/opened\n')
            (s.home / ".local/bin" / name).chmod(0o755)
        opened = lambda: (s.home / "opened").read_text().splitlines() if (s.home / "opened").exists() else []
        s.env.pop("SSH_CONNECTION", None)
        s.start("/bin/sh")
        s.tmux("set-environment", "DISPLAY", ":9")
        term = s.attach()
        s.tmux("set-environment", "DISPLAY", ":9")
        long = "https://long.example/" + "0123456789" * 45 + "/end"
        (s.home / "t").write_text(f"sign in: {long} now\n~/p https://a.example/1 and https://b.example/2.\n中文中文中文 https://c.example/3 https://d.example/4\n")
        s.tmux("send-keys", f"clear; cat {s.home}/t; seq 1 5", "Enter")
        term.read(1)

        def click(text, offset, url, wide=0):
            before = len(opened())
            x, y = self.find(s, text)
            self.mouse(term, x + offset + wide, y, 8)
            if url:
                wait(lambda: len(opened()) > before, f"a link for {text}")
                self.assertEqual(opened()[-1], url)
            else:
                term.read(1)
                self.assertEqual(len(opened()), before, "between two links")

        click("sign in", 20, long)
        click("0123456789" * 10, 30, long)              # a row in the middle of it
        click("/end now", 1, long)
        click("/end now", 6, long)                      # beside it, but it is the only one
        click("https://b", 2, "https://b.example/2")
        click("~/p", 5, "https://a.example/1")
        click(" and ", 2, None)
        if not re.match(r"3\.[0-4]", s.show("#{version}")):      # those end the row at the first wide sign
            click("https://d", 1, "https://d.example/4", wide=6)
            click("https://c", 17, "https://c.example/3", wide=6)
        # The same while looking back
        s.tmux("send-keys", "seq 1 80", "Enter")
        term.read(1)
        s.tmux("copy-mode")
        s.tmux("send-keys", "-X", "history-top")
        start = next(i for i, row in enumerate(s.tmux("capture-pane", "-p", "-S", "-").split("\n")) if "sign in" in row and "echo" not in row)
        count = len(opened())
        self.mouse(term, 21, start + 3 + int(s.show("#{pane_top}")), 8)
        wait(lambda: len(opened()) > count, "the link while looking back")
        self.assertEqual(opened()[-1], long)

    def test_links_that_are_no_web_address_are_not_opened(self):
        s = self.server("evil")
        ran = s.home / "ran"
        (s.home / ".local/bin").mkdir(parents=True)
        for name in ("open", "xdg-open"):
            (s.home / ".local/bin" / name).write_text(f"#!/bin/sh\ntouch {ran}\n")
            (s.home / ".local/bin" / name).chmod(0o755)
        term = s.attach()
        (s.home / "t").write_text(f"\033]8;;file:///Applications/X.app\033\\app link\033]8;;\033\\\nx https://a.example/$(touch${{IFS}}{ran});touch\t{ran};'\"`touch {ran}`\n"
                                  f"\033]8;;file:///#(touch {ran})%H$(touch {ran})';touch {ran};'\033\\odd link\033]8;;\033\\\n")
        s.tmux("send-keys", f"clear; cat {s.home}/t", "Enter")
        term.read(1)
        for text in ("app link", "touch", "odd link"):
            x, y = self.find(s, text)
            if text == "touch":
                (s.home / ".local/bin/open").write_text("#!/bin/sh\n")
                (s.home / ".local/bin/xdg-open").write_text("#!/bin/sh\n")
            self.mouse(term, x + 2, y, 8)
            term.read(1)
            self.assertFalse(ran.exists(), text)


class Agents(Case):
    def agent(self, s, name="codex"):
        (s.home / f"{name}.py").write_text(AGENT)
        work = s.home / "work"
        return work, f"python3 {s.home}/{name}.py {work}"

    def flag(self, s, window):
        return s.show("#{window_bell_flag}#{?@zen_busy,1,0}", f"main:{window}")

    def test_an_agent_that_stops_is_marked_and_found(self):
        s = self.server("agent")
        work, command = self.agent(s)
        s.tmux("new-window", "-d", command)
        term = s.attach()
        work.touch()
        wait(lambda: self.flag(s, 2) == "01", "◐", 30)
        self.assertEqual(s.show("#{@zen_agent}", "main:2"), "codex")
        term.read(6)
        self.assertEqual(self.flag(s, 2), "01", "no bell while it works")
        work.unlink()
        wait(lambda: self.flag(s, 2) == "10", "●", 20)
        term.seen = b""
        term.read(6)
        self.assertIn("1 waits", term.seen.decode(errors="replace") + s.tmux("list-windows"), "the count in the status line")
        term.send(ghostty_keys()["alt+a"])
        wait(lambda: s.show("#{window_index}") == "2", "the jump")
        self.assertEqual(self.flag(s, 2), "00")

    def test_no_bell_for_what_you_look_at(self):
        s = self.server("look", None)
        work, command = self.agent(s)
        s.start(command)
        term = s.attach()
        work.touch()
        wait(lambda: self.flag(s, 1) == "01", "◐", 30)
        term.read(0.5)
        term.seen = b""
        work.unlink()
        wait(lambda: self.flag(s, 1) == "00", "the end of work", 20)
        term.read(1)
        self.assertNotIn(b"\x07", re.sub(rb"\x1b\][^\x07\x1b]*\x07", b"", term.seen))

    def test_the_bell_when_the_terminal_is_not_in_front(self):
        s = self.server("away", None)
        work, command = self.agent(s)
        s.start(command)
        term = s.attach()
        term.send(b"\x1b[O")             # the terminal says: focus is elsewhere
        work.touch()
        wait(lambda: self.flag(s, 1) == "01", "◐", 30)
        term.read(0.5)
        term.seen = b""
        work.unlink()
        wait(lambda: self.flag(s, 1)[1] == "0", "the end of work", 20)
        term.read(1)
        self.assertIn(b"\x07", re.sub(rb"\x1b\][^\x07\x1b]*\x07", b"", term.seen))

    def test_the_mark_crosses_into_the_outer_tmux(self):
        inner = self.server("deep", None)
        work, command = self.agent(inner)
        inner.start(command)
        outer = self.inside(inner)
        outer.attach().read(1)
        outer.tmux("new-window")          # look at something else
        work.touch()
        wait(lambda: self.flag(inner, 1) == "01", "◐ inside", 40)
        self.assertEqual(self.flag(outer, 1)[0], "0")
        work.unlink()
        wait(lambda: self.flag(outer, 1)[0] == "1", "● outside", 20)

    def test_a_redraw_now_and_then_is_not_work(self):
        s = self.server("calm")
        work, command = self.agent(s)
        s.tmux("new-window", "-d", command)
        term = s.attach()
        for _ in range(3):
            work.touch()
            time.sleep(0.3)
            work.unlink()
            term.read(11)
            self.assertEqual(self.flag(s, 2), "00")

    def test_an_agent_hidden_behind_its_interpreter(self):
        s = self.server("hidden")
        folder = s.home / ".hermes" / "bin"
        folder.mkdir(parents=True)
        (folder / "sh").symlink_to("/bin/sh")
        s.tmux("new-window", "-d", f"exec {folder}/sh -c 'while :; do sleep 9; done'")
        s.attach()
        wait(lambda: s.show("#{@zen_agent}", "main:2") == "hermes", "the name", 20)

    def test_who_is_an_agent(self):
        """The real script, with a ps that says what we want: one pane per command line."""
        lines = {"claude --resume": "claude", "/opt/x/bin/codex": "codex", "node --no-warnings /x/bin/codex exec": "codex", "python3.11 /x/bin/hermes": "hermes",
                 "docker exec -it box dsh headless": "dsh", "bash /x/.claude/wrap.sh": "", "ssh hermes": "", "vim pi": "", "less codex": "", "man claude": "",
                 "docker logs -f hermes": "", "docker exec -it hermes bash": "", "tail -f codex.py": "", "node server.js codex": ""}
        s = self.server("who")
        for _ in list(lines)[1:]:
            s.tmux("new-window", "-d", "exec sleep 99")
        ttys = s.tmux("list-panes", "-a", "-F", "#{pane_tty}").splitlines()
        (s.home / "bin").mkdir()
        (s.home / "bin/ps").write_text("#!/bin/sh\ncat <<'X'\n" + "\n".join(f"{t[5:]} 7 7 {line}" for t, line in zip(ttys, lines)) + "\nX\n")
        (s.home / "bin/ps").chmod(0o755)
        env = {**s.env, "TMUX": s.show("#{socket_path},#{pid},0"), "TMPDIR": str(s.home), "PATH": f"{s.home}/bin:{s.env['PATH']}"}
        subprocess.run(["bash", str(s.home / ".tmux/scripts/agents.sh")], env=env, check=True)
        self.assertEqual(dict(zip(lines, [a[1:] for a in s.tmux("list-panes", "-a", "-F", "=#{@zen_agent}").splitlines()])), lines)

    def test_a_tab_is_named_after_the_task(self):
        s = self.server("name")
        work, command = self.agent(s)
        s.tmux("new-window", "-d", f"printf '\\033]2;✳ Mend the gate, then test\\007'; exec {command}")
        s.attach()
        wait(lambda: s.show("#{window_name}", "main:2") == "Mend the gate, then test", "the name", 20)
        s.tmux("new-window", "-d", "-n", "mine", command)
        time.sleep(8)
        self.assertEqual(s.show("#{window_name}", "main:3"), "mine", "a name you gave stays")


class Back(Case):
    """tmux ends by itself, and the Claude sessions come back. Claude Code is played by a small program."""

    IDS = [f"{n}{n}{n}{n}{n}{n}{n}{n}-0000-4000-8000-000000000000" for n in range(1, 7)]

    def setUp(self):
        self.s = self.server("back", None)
        home = self.home = self.s.home
        (home / "a, b").mkdir()
        (home / ".local/bin").mkdir(parents=True)
        (home / ".claude/sessions").mkdir(parents=True)
        (home / ".claude/projects/x").mkdir(parents=True)
        (home / "play.c").write_text("#include <unistd.h>\nint main(){for(;;)pause();}\n")
        subprocess.run(["cc", "-o", str(home / "play"), str(home / "play.c")], check=True)
        # Writes the file that Claude Code writes, says how it was called, and stays, under the name `claude ...`
        (home / ".local/bin/claude").write_text(f"""#!/bin/bash
id=$PLAY; [[ "${{1:-}}" == --resume ]] && id=$2
echo "$PWD|$*" >> {home}/called
printf '{{"pid":%s,"sessionId":"%s","cwd":"%s","kind":"interactive","name":"x"}}' $$ "$id" "$PWD" > "${{CLAUDE_CONFIG_DIR:-{home}/.claude}}/sessions/$$.json"
exec -a "claude${{*:+ $*}}" {home}/play
""")
        (home / ".local/bin/claude").chmod(0o755)
        self.state = home / ".local/state/zengarden"

    def session(self, n, cwd=None, args="", name=None, **env):
        """Tab with session n; returns when it is in the list."""
        (self.home / f".claude/projects/x/{self.IDS[n]}.jsonl").write_text("{}\n")
        play = " ".join(f"{k}={v}" for k, v in {"PLAY": self.IDS[n], **env}.items())
        self.s.tmux("new-window", "-d", *(["-n", name] if name else []), "-c", str(cwd or self.home),
                    f"exec env {play} {self.home}/.local/bin/claude {args}")
        self.noted(n)

    def noted(self, n, there=True):
        now = self.state / "claude-now"
        wait(lambda: now.exists() and (self.IDS[n] in now.read_text()) == there, f"session {n} noted: {there}", 30)

    def crash(self):
        self.s.tmux("kill-server")
        for term in self.s.terms:
            term.close()
        time.sleep(0.5)

    def again(self, asks=True):
        """The next tmux and its terminal, with what it shows"""
        term = self.s.start().attach()
        shown = lambda: re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", term.seen).decode(errors="replace")
        if asks:
            wait(lambda: "(y/n)" in shown(), "the question")
        else:
            term.read(3)
            self.assertNotIn("(y/n)", shown())
        return term, shown

    def tabs(self):
        return self.s.tmux("list-windows", "-F", "#{window_name}|#{b:pane_current_path}").split("\n")

    def test_y_brings_them_back_each_once(self):
        s = self.s
        s.start().attach()
        self.session(0, cwd=self.home / "a, b", name="mine")
        self.session(1)
        self.session(2, args="--settings x")
        self.session(3, ANTHROPIC_BASE_URL="http://other")
        self.session(4)
        self.assertEqual([oct(p.stat().st_mode)[-3:] for p in (self.state, self.state / "claude-now")], ["700", "600"])
        self.crash()
        (self.home / "called").unlink()
        (self.home / f".claude/projects/x/{self.IDS[4]}.jsonl").unlink()
        term, shown = self.again()
        self.assertIn("5 Claude sessions were open", shown())
        self.assertIn("(not plain claude)", shown())
        self.assertFalse((self.home / "called").exists(), "nothing before the answer")
        term.send(b"y")
        wait(lambda: "2 tabs are back" in shown(), "the end")
        self.assertIn("Not plain claude, open it yourself", shown())
        self.assertIn("No conversation left", shown())
        wait(lambda: (self.home / "called").exists() and len((self.home / "called").read_text().split("\n")) == 3, "two calls")
        self.assertEqual(sorted(line.split("|")[1] for line in (self.home / "called").read_text().split("\n")[:-1]),
                         [f"--resume {self.IDS[0]}", f"--resume {self.IDS[1]}"])
        self.assertEqual(len(self.tabs()), 3)
        self.assertIn("mine|a, b", self.tabs())
        # A second time there is nothing left to open
        self.noted(1)
        out = s.tmux("run-shell", f"{self.home}/.tmux/scripts/zen.sh back")
        self.assertEqual(len(self.tabs()), 3, out)

    def test_a_folder_of_its_own_opens_with_its_own_program(self):
        """Never with plain claude: that would hand the conversation to another model"""
        for name in (".claude-own", ".claude-gone", ".claude-a b"):
            (self.home / name / "sessions").mkdir(parents=True)
            (self.home / name / "projects/x").mkdir(parents=True)
        program = self.home / ".local/bin/claude-own"
        program.write_text(f"""#!/bin/bash
echo "own|$*" >> {self.home}/own-called
CLAUDE_CONFIG_DIR={self.home}/.claude-own exec {self.home}/.local/bin/claude "$@" --settings x
""")
        program.chmod(0o755)
        s = self.s
        s.start().attach()
        self.session(0)
        for n, name in ((1, ".claude-own"), (2, ".claude-gone"), (3, ".claude-a b")):
            self.session(n, name=f"tab{n}", CLAUDE_CONFIG_DIR=f"'{self.home}/{name}'")
            (self.home / f".claude/projects/x/{self.IDS[n]}.jsonl").rename(self.home / name / f"projects/x/{self.IDS[n]}.jsonl")
        self.crash()
        (self.home / "called").unlink()
        term, shown = self.again()
        self.assertIn("(claude-own)", shown())
        self.assertIn("(not plain claude)", shown())
        term.send(b"y")
        wait(lambda: "3 tabs are back" in shown(), "the end")
        self.assertIn("open it yourself: tab3", shown())
        wait(lambda: (self.home / "own-called").exists() and len((self.home / "called").read_text().split("\n")) == 3, "the calls")
        self.assertEqual((self.home / "own-called").read_text(), f"own|--resume {self.IDS[1]}\n")
        self.assertEqual(sorted(line.split("|")[1] for line in (self.home / "called").read_text().split("\n")[:-1]),
                         [f"--resume {self.IDS[0]}", f"--resume {self.IDS[1]} --settings x"])
        # Without its program the tab says how, and its shell stays
        wait(lambda: f"CLAUDE_CONFIG_DIR=~/.claude-gone claude --resume {self.IDS[2]}" in
             s.tmux("capture-pane", "-pJ", "-t", "main:tab2").replace("\n", ""), "the hint")
        self.assertIn("tab2", s.tmux("list-windows", "-F", "#{window_name}"))

    def test_no_answer_and_n_open_nothing_and_zen_back_does_it_later(self):
        s = self.s
        s.start().attach()
        self.session(0)
        self.crash()
        term, shown = self.again()
        term.send(b"\r")
        wait(lambda: "Later: zen back" in shown(), "the hint")
        term.read(1.5)
        self.assertEqual(len(self.tabs()), 1)
        again = s.attach()
        again.read(3)
        self.assertNotIn(b"y/n", again.seen, "it asks once")
        # One that has been opened elsewhere since is not opened twice
        self.session(0)
        said = s.tmux("run-shell", f"{self.home}/.tmux/scripts/zen.sh back")
        self.assertIn("Is open already", said)
        self.assertNotIn("0 tabs", said)
        self.assertEqual(len(self.tabs()), 2)

    def test_what_was_closed_does_not_come_back(self):
        self.s.start().attach()
        self.session(0)
        self.session(1)
        for n in (0, 1):
            self.s.tmux("kill-window", "-t", "main:2")               # the next one moves up
            for file in (self.home / ".claude/sessions").iterdir():      # Claude Code does that when it ends
                if self.IDS[n] in file.read_text():
                    file.unlink()
            self.noted(n, there=False)
        self.crash()
        self.again(asks=False)

    def test_without_claude_it_says_so_and_goes_on(self):
        self.s.start().attach()
        self.session(0)
        self.crash()
        (self.home / ".local/bin/claude").unlink()
        self.s.env["PATH"] = ":".join(p for p in self.s.env["PATH"].split(":") if not (Path(p) / "claude").exists())
        term, shown = self.again()
        term.send(b"y")
        wait(lambda: "Claude Code is not installed here" in shown(), "the reason")
        self.assertEqual(len(self.tabs()), 1)
        self.assertTrue((self.state / "claude-before").exists(), "kept for later")

    def test_off_keeps_nothing(self):
        self.s.start().attach()
        self.session(0)
        self.s.tmux("set", "-g", "@zen_back", "off")
        self.s.tmux("run-shell", f"{self.home}/.tmux/scripts/back.sh note")
        self.assertEqual(list(self.state.iterdir()), [])


class Machines(Case):
    def fake_ssh(self, s, script):
        bin_ = s.home / ".local" / "bin"
        bin_.mkdir(parents=True)
        (bin_ / "ssh").write_text("#!/bin/sh\n" + script)
        (bin_ / "ssh").chmod(0o755)

    def test_go_opens_once_and_comes_back_after_a_loss(self):
        s = self.server("go")
        (s.home / ".config/zening").mkdir(parents=True)
        (s.home / ".config/zening/machines").write_text(f"# mine\nitself=me@{os.uname().nodename}\nmini=me@mini.invalid --headless\nme@big.invalid\n$(evil) x\n")
        # Connected (runs LocalCommand), lost the first time, stays the second time
        self.fake_ssh(s, f'''echo "$@" >> {s.home}/calls
for a; do case "$a" in LocalCommand=*) sh -c "${{a#LocalCommand=}}" ;; esac; done
[ "$(wc -l < {s.home}/calls)" -lt 2 ] && exit 255
sleep 60''')
        (s.home / "calls").touch()
        listed = subprocess.run([str(s.home / ".tmux/scripts/zen.sh"), "list"], env=s.env, capture_output=True, text=True).stdout
        self.assertEqual(listed, f"itself me@{os.uname().nodename}\nmini me@mini.invalid\nbig me@big.invalid\n")
        term = s.attach()
        term.send(ghostty_keys()["alt+s"])
        term.read(1)
        term.send(b"1")
        wait(lambda: s.show("#{window_name}") == "mini", "the window of mini")
        wait(lambda: len((s.home / "calls").read_text().splitlines()) == 2, "the second connection")
        s.tmux("split-window", "-d", "sleep 99")
        self.assertEqual(s.tmux("list-panes", "-F", "=#{@zen_far}").splitlines(), ["=1", "="], "Ctrl+Alt goes there, but not from a local pane beside it")
        s.tmux("select-window", "-t", "main:1")
        term.send(ghostty_keys()["alt+s"])
        term.read(1)
        term.send(b"1")
        wait(lambda: s.show("#{window_name}") == "mini", "the same window")
        self.assertEqual(s.show("#{session_windows}"), "2")

    def test_two_machines_with_the_same_first_name(self):
        s = self.server("names", None)
        (s.home / "list").write_text("me@web.alpha.invalid\nme@web.beta.invalid\n\n# x\nme@db.beta.invalid\n192.0.2.7\n")
        listed = subprocess.run([str(REPO / "scripts/zen.sh"), "list"], env={**s.env, "ZEN_MACHINES": str(s.home / "list")}, capture_output=True, text=True).stdout
        self.assertEqual(listed, "web.alpha.invalid me@web.alpha.invalid\nweb.beta.invalid me@web.beta.invalid\ndb me@db.beta.invalid\n192.0.2.7 192.0.2.7\n")

    def test_ssh_label_is_the_host_not_the_command(self):
        for args, label in (("me@a.invalid", "me@a.invalid"), ("-t -p 22 b.invalid uptime -x", "b.invalid"), ("-o X=1 -tt -i k c", "c")):
            done = subprocess.run(["bash", "-c", f'''ps() {{ echo "7 ssh {args}"; }}; export -f ps; bash {REPO}/scripts/ssh_label.sh 7'''],
                                  capture_output=True, text=True)
            self.assertEqual(done.stdout, label)


class Boundary(Case):
    """What others may build on (AGENTS.md, "The boundary"), and that nothing else is needed."""

    def test_it_stands_alone(self):
        """deploy.sh in an empty home, then a tmux with that config alone: no message, our keys, nothing written elsewhere."""
        s = self.server("alone", None)
        shutil.rmtree(s.home / ".tmux")
        (s.home / ".tmux.conf").unlink()
        done = subprocess.run(["bash", str(REPO / "deploy.sh"), "--reload"], env=s.env, capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(sorted(p.name for p in s.home.iterdir() if not p.name.startswith("tmux-")), [".tmux", ".tmux.conf"])
        s.start()
        s.attach()
        self.assertIn("zen.sh open", s.tmux("list-keys", "-T", "root"))
        self.assertNotRegex(s.tmux("show-messages"), "(?i)unknown|invalid|error")

    def test_what_others_use_is_there(self):
        for name in ("tmux.conf", "ghostty-keys.conf", "deploy.sh", "scripts/zen.sh"):
            self.assertTrue((REPO / name).is_file(), name)
        s = self.server("use", None)
        (s.home / ".config/zening").mkdir(parents=True)
        # The first word of a line is ours; what follows belongs to whoever sets the machines up
        (s.home / ".config/zening/machines").write_text(f"me@{os.uname().nodename}\nmini=me@mini.invalid --flags of others\n")
        zen = lambda *a: subprocess.run([str(s.home / ".tmux/scripts/zen.sh"), *a], env=s.env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(zen("here", f"me@{os.uname().nodename}").returncode, 0)
        self.assertNotEqual(zen("here", "me@mini.invalid").returncode, 0)
        self.assertEqual(zen("list").stdout.splitlines()[-1], "mini me@mini.invalid")
        self.assertIn("Option+key", zen("keys").stdout)
        for command in ("next", "go NAME", "ssh TARGET", "keys"):
            self.assertIn(f"zen {command}", zen("help").stdout)


class Status(Case):
    def test_a_second_window_of_another_height_does_not_end_the_server(self):
        # Before 3.8 tmux ends itself here ("tty_clamp_area: y too big", tmux #5268): status lines at the top, and
        # a terminal two lines lower than the one used last, which would show the session moved up by a line
        s = self.server("heights", None)
        s.start("sleep 999")
        s.attach(200, 54)
        s.attach(200, 56).send(b" ")
        s.tmux("new-window", r"i=0; while [ $i -lt 80 ]; do echo $i; i=$((i+1)); done; sleep 1;"
                             r"printf '\033[2J\033[1;40r\033[H'; sleep 1; printf '\033[r\033[J'; exec sleep 999")
        time.sleep(3)
        self.assertEqual(s.show("#{session_windows} #{session_attached}"), "2 2")
        old = re.match(r"3\.[0-7]", s.show("#{version}"))
        self.assertEqual(s.show("#{window_height}"), "52" if old else "54")

    def test_the_colour_says_which_tab_and_the_mark_what_it_does(self):
        s = self.server("marks", None)
        s.start("sleep 999")
        s.tmux("rename-window", "one")
        for name in ("two", "three"):
            s.tmux("new-window", "-d", "-n", name, "sleep 999")
        s.attach().read(1)
        tab = lambda n: s.tmux("display-message", "-p", "-t", f"main:{n}", "#{E:@zen_tab_other}").strip()
        two, three = tab(2), tab(3)
        self.assertRegex(two, r"#\[fg=colour183\]2:two")
        self.assertNotIn("●", two)
        s.tmux("set-option", "-w", "-t", "main:3", "@zen_busy", "1")
        self.assertRegex(tab(3), r"#\[fg=colour75\]◐ #\[fg=colour114\]3:three")
        s.tmux("respawn-window", "-k", "-t", "main:2", "sleep 1; printf '\\a'; exec sleep 999")
        s.tmux("select-window", "-t", "main:1")         # respawn has brought it to the front
        wait(lambda: "●" in tab(2), "the bell")
        self.assertRegex(tab(2), r"#\[fg=colour214\]#\[bold\]● #\[fg=colour183\]2:two")

    def test_a_folder_name_is_never_run(self):
        s = self.server("quote", None)
        folder = s.home / "a b $(touch ran) 'c"
        folder.mkdir()
        (s.home / "sh.sh").write_text(f"cd {s.home}/a*b* && exec /bin/sh")
        s.start(f"/bin/sh {s.home}/sh.sh")
        term = s.attach()
        shown = lambda: re.sub(rb"\x1b(\[[0-9;?]*[a-zA-Z]|\(B)", b"", term.seen)
        wait(lambda: b"dir: a b $(touch ran) 'c" in shown(), "the folder in the pane header", 15)
        self.assertEqual([p for p in s.home.rglob("ran")] + [p for p in Path.cwd().glob("ran")], [])

    def test_the_pane_header_never_locks_the_repository(self):
        """git status writes the index when a file was touched, and a commit at that moment fails."""
        s = self.server("lock", None)
        git = lambda *a: subprocess.run(["git", "-C", str(s.home), "-c", "user.name=a", "-c", "user.email=a@b.invalid", *a], env=s.env, check=True, capture_output=True)
        git("init", "-q")
        (s.home / "f").write_text("x")
        git("add", "f")
        git("commit", "-qm", "x")
        os.utime(s.home / "f", (1, 1))
        before = (s.home / ".git/index").stat().st_mtime_ns
        done = subprocess.run(["bash", str(REPO / "scripts/pane_git.sh"), str(s.home)], env={**s.env, "TMPDIR": str(s.home)}, capture_output=True, text=True)
        self.assertIn("git:", done.stdout)
        self.assertEqual((s.home / ".git/index").stat().st_mtime_ns, before)

    def test_numbers(self):
        s = self.server("stats", None)
        run = lambda: subprocess.run(["bash", str(REPO / "scripts/status_stats.sh")], env={**s.env, "TMPDIR": str(s.home)}, capture_output=True, text=True)
        run()
        time.sleep(4.2)
        done = run()
        self.assertEqual(done.stderr, "")
        plain = re.sub(r"#\[[^]]*\]", "", done.stdout)
        self.assertRegex(plain, r"^CPU +\d+% │ (UMA|RAM) [\d.]+[MG]/[\d.]+[MG] \d+%( │ GPU +\d+%)?( │ VRAM [\d.]+[MG]/[\d.]+[MG] \d+%)?$")


if __name__ == "__main__":
    unittest.main()
