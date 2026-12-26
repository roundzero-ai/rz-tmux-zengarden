"""A pretend terminal that drives real tmux servers on private sockets.

Terminal() starts `tmux attach` in a pseudo-terminal of its own, so key bytes go in and screen bytes come out exactly as
with a real terminal emulator. Nothing here can touch the user's own tmux: every command names a throwaway socket, and
$TMUX is removed from the environment."""

import fcntl
import os
import pty
import shutil
import signal
import struct
import subprocess
import tempfile
import termios
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class Server:
    """One tmux server with its own socket folder and its own $HOME, so ~/.tmux/scripts is this checkout's."""

    def __init__(self, name, conf=REPO / "tmux.conf", scripts=REPO / "scripts"):
        self.home = Path(tempfile.mkdtemp(prefix=f"zg-{name}-", dir="/tmp"))
        (self.home / ".tmux").mkdir()
        shutil.copytree(scripts, self.home / ".tmux" / "scripts")
        shutil.copy(conf, self.home / ".tmux.conf")
        self.env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE", "TMPDIR", "SSH_TTY")}
        self.env.update(HOME=str(self.home), TMUX_TMPDIR=str(self.home), TERM="xterm-256color", SHELL="/bin/sh", LANG="C.UTF-8",
                        LC_ALL="en_US.UTF-8" if os.uname().sysname == "Darwin" else "C.UTF-8", PS1="$ ", ENV="")
        self.terms = []

    def tmux(self, *args, check=True):
        done = subprocess.run(["tmux", "-L", "zg", *args], env=self.env, capture_output=True, text=True, timeout=20)
        if check and done.returncode:
            raise AssertionError(f"tmux {' '.join(args)}: {done.stderr.strip()}")
        return done.stdout.rstrip("\n")

    def start(self, command="/bin/sh"):
        done = subprocess.run(["tmux", "-L", "zg", "-f", str(self.home / ".tmux.conf"), "new-session", "-d", "-s", "main", "-x", "200",
                               "-y", "50", command], env=self.env, capture_output=True, text=True, timeout=20)
        assert done.returncode == 0 and not done.stderr, done.stderr
        return self

    def attach(self, cols=200, rows=50):
        term = Terminal(["tmux", "-L", "zg", "attach"], self.env, cols, rows)
        self.terms.append(term)
        wait(lambda: self.tmux("list-clients", "-F", "x"), "a client to attach")
        return term

    def show(self, fmt, target=None):
        return self.tmux("display-message", "-p", *(["-t", target] if target else []), fmt)

    def close(self):
        for term in self.terms:
            term.close()
        self.tmux("kill-server", check=False)
        shutil.rmtree(self.home, ignore_errors=True)


class Terminal:
    def __init__(self, argv, env, cols, rows):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execvpe(argv[0], argv, env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.seen = b""
        # A real terminal always reads; without that tmux stops drawing
        threading.Thread(target=self._drain, daemon=True).start()

    def _drain(self):
        while True:
            try:
                got = os.read(self.fd, 65536)
            except OSError:
                return
            if not got:
                return
            self.seen += got

    def read(self, seconds=0.3):
        """What arrives in the next `seconds`."""
        start = len(self.seen)
        time.sleep(seconds)
        return self.seen[start:]

    def send(self, data):
        os.write(self.fd, data)
        self.read(0.15)

    def close(self):
        try:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
            os.close(self.fd)
        except OSError:
            pass


def wait(ready, what, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if value := ready():
            return value
        time.sleep(0.1)
    raise AssertionError(f"waited {seconds} s for {what}")
