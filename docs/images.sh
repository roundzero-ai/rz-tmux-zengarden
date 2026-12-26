#!/usr/bin/env bash
# Draws docs/img again, after a change of the keys. Needs a Mac with Google Chrome, python3, uv and tmux.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p img
shot() {   # page width height file
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --user-data-dir="$tmp/chrome-$4" --disable-gpu --hide-scrollbars \
        --force-device-scale-factor=2 --virtual-time-budget=4000 --window-size="$2,$(($3 + 200))" --screenshot="$tmp/$4.png" "file://$tmp/$1" 2>/dev/null
    # Chrome's page is lower than the window asked for: more than needed, then cut
    uvx -q --with pillow python -c 'import sys; from PIL import Image; f, to, w, h = sys.argv[1:]; Image.open(f).crop((0, 0, 2 * int(w), 2 * int(h))).save(to, optimize=True)' "$tmp/$4.png" "img/$4.png" "$2" "$3"
}
for theme in light dark; do
    css='header,.act,#say,.hooks~*{display:none}section{padding:14px 20px 18px}h2{display:none}.k.sel{outline:0}.board{margin:0}.hooks{grid-template-columns:repeat(4,1fr)}'
    for part in keyboard remember; do
        [[ $part == keyboard ]] && n=2 || n=3
        sed -e "s|<html lang=\"en\">|<html lang=\"en\" data-theme=\"$theme\">|" -e "s|</style>|$css body>section:not(:nth-of-type($((n - 1)))){display:none}</style>|" keyboard.html > "$tmp/$part-$theme.html"
    done
    shot "keyboard-$theme.html" 1140 508 "keyboard-$theme" &
    shot "remember-$theme.html" 1140 264 "remember-$theme" &
done
python3 terminal.py 116 "$tmp/terminal.html"
shot terminal.html 1000 362 terminal &
uvx -q --with pyte python hero.py "$tmp/hero.html"
shot hero.html 1216 588 hero &
wait
ls -l img
