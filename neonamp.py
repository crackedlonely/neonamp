#!/usr/bin/env python3
"""neonamp - a neon music player for your terminal.

Plays audio files from a folder with a cyberpunk now-playing screen:
animated equalizer bars, track list and keyboard controls.

  neonamp ~/storage/music     play a folder
  neonamp song.mp3            play one file

Keys: space pause/resume · n next · p previous · q quit

Uses mpv if available, otherwise ffplay, otherwise termux-media-player.
"""

import os
import random
import shutil
import subprocess
import sys
import termios
import time
import tty
from pathlib import Path

AUDIO = {".mp3", ".m4a", ".ogg", ".flac", ".wav", ".opus", ".aac"}

PINK = "\033[38;5;201m"
CYAN = "\033[38;5;51m"
PURPLE = "\033[38;5;141m"
GREEN = "\033[38;5;46m"
DIM = "\033[38;5;240m"
BOLD = "\033[1m"
RESET = "\033[0m"
HIDE, SHOW = "\033[?25l", "\033[?25h"
HOME, CLEAR = "\033[H", "\033[2J"

BANNER = r"""
  ███╗   ██╗███████╗ ██████╗ ███╗   ██╗ █████╗ ███╗   ███╗██████╗
  ████╗  ██║██╔════╝██╔═══██╗████╗  ██║██╔══██╗████╗ ████║██╔══██╗
  ██╔██╗ ██║█████╗  ██║   ██║██╔██╗ ██║███████║██╔████╔██║██████╔╝
  ██║╚██╗██║██╔══╝  ██║   ██║██║╚██╗██║██╔══██║██║╚██╔╝██║██╔═══╝
  ██║ ╚████║███████╗╚██████╔╝██║ ╚████║██║  ██║██║ ╚═╝ ██║██║
  ╚═╝  ╚═══╝╚══════╝ ╚═════╝ ╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝     ╚═╝╚═╝
"""


def find_tracks(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    return sorted(p for p in target.rglob("*") if p.suffix.lower() in AUDIO)


def player_cmd(path: Path) -> list[str] | None:
    if shutil.which("mpv"):
        return ["mpv", "--no-video", "--really-quiet", str(path)]
    if shutil.which("ffplay"):
        return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)]
    if shutil.which("termux-media-player"):
        return ["termux-media-player", "play", str(path)]
    return None


def equalizer(width: int = 36) -> str:
    bars = "▁▂▃▄▅▆▇█"
    colors = [CYAN, PURPLE, PINK, GREEN]
    return "".join(f"{random.choice(colors)}{random.choice(bars)}"
                   for _ in range(width)) + RESET


def draw(tracks, index, paused, volume=80):
    print(CLEAR + HOME, end="")
    for i, line in enumerate(BANNER.strip("\n").split("\n")):
        color = [CYAN, PURPLE, PINK][i % 3]
        print(f"{color}{BOLD}{line}{RESET}")
    print(f"  {DIM}{'─' * 62}{RESET}")
    print(f"  {equalizer(62)}\n")
    for i, track in enumerate(tracks):
        mark = "▶" if i == index else " "
        color = CYAN + BOLD if i == index else DIM
        print(f"  {color}{mark} {track.stem[:48]}{RESET}")
    state = "paused" if paused else "playing"
    print(f"\n  {DIM}{state} · vol {volume}% · space pause · n/p track · +/- volume · q quit{RESET}")


def read_key(timeout=0.12):
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        import select
        ready, _, _ = select.select([sys.stdin], [], [], timeout)
        return sys.stdin.read(1) if ready else ""
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def main():
    if len(sys.argv) == 1:
        genre_menu()
        return
    if len(sys.argv) == 2 and sys.argv[1].lower() in GENRES:
        search_online(GENRES[sys.argv[1].lower()])
        return
    if len(sys.argv) > 2 and sys.argv[1] == "radio":
        play_radio(" ".join(sys.argv[2:]))
        return
    if len(sys.argv) > 2 and sys.argv[1] == "search":
        search_online(" ".join(sys.argv[2:]))
        return
    target = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.cwd()
    tracks = find_tracks(target)
    if not tracks:
        print(f"No audio files found in {target}")
        return
    if player_cmd(tracks[0]) is None:
        print("Install a player first: pkg install mpv  (Termux) or apt install mpv")
        return

    index, paused, proc, volume = 0, False, None, 80
    print(HIDE, end="")
    try:
        while True:
            if proc is None:
                proc = subprocess.Popen(player_cmd(tracks[index]),
                                        stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
                paused = False
            draw(tracks, index, paused, volume)
            key = read_key()
            if key == "q":
                break
            elif key == " ":
                if proc:
                    proc.send_signal(19 if not paused else 18)  # SIGSTOP/SIGCONT
                    paused = not paused
            elif key in ("+", "="):
                volume = min(100, volume + 10)
                subprocess.run(["termux-volume", "music", str(volume // 10)],
                               capture_output=True)
            elif key == "-":
                volume = max(0, volume - 10)
                subprocess.run(["termux-volume", "music", str(volume // 10)],
                               capture_output=True)
            elif key in ("n", "p"):
                if proc:
                    proc.terminate(); proc = None
                index = (index + (1 if key == "n" else -1)) % len(tracks)
            elif proc and proc.poll() is not None and not paused:
                proc = None
                index = (index + 1) % len(tracks)
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        if proc:
            proc.terminate()
        print(SHOW + CLEAR + HOME, end="")
        print(f"{PINK}  またね ♪{RESET}\n")


def search_online(query: str):
    """Search SoundCloud (no VPN needed) and stream the top results."""
    import json as _json
    print(f"{CYAN}  searching: {query}{RESET}")
    proc = subprocess.run(
        ["yt-dlp", f"scsearch10:{query}", "--flat-playlist",
         "--dump-json", "--no-warnings"],
        capture_output=True, text=True)
    if not proc.stdout.strip():
        # not on SoundCloud (many Persian artists aren't) - try YouTube
        yt = subprocess.run(
            ["yt-dlp", f"ytsearch10:{query}", "--flat-playlist",
             "--dump-json", "--no-warnings"],
            capture_output=True, text=True)
        if yt.stdout.strip():
            proc = yt
    if not proc.stdout.strip() and " " in query:
        # SoundCloud search is picky; retry with the first words only
        short = " ".join(query.split()[:2])
        proc = subprocess.run(
            ["yt-dlp", f"scsearch10:{short}", "--flat-playlist",
             "--dump-json", "--no-warnings"],
            capture_output=True, text=True)
    results = []
    for line in proc.stdout.splitlines():
        try:
            info = _json.loads(line)
            results.append((info.get("title", "?")[:60],
                                info.get("webpage_url") or info["url"]))
        except Exception:
            pass
    if not results:
        results = search_archive(query)
    if not results:
        print("  Nothing found. Your VPN may be blocking SoundCloud - try toggling it.")
        return
    for i, (title, _) in enumerate(results, 1):
        print(f"  {CYAN}{i}.{RESET} {title}")
    choice = input(f"\n  {DIM}pick a number (enter = 1): {RESET}").strip()
    index = int(choice) - 1 if choice.isdigit() else 0
    if not shutil.which("mpv"):
        print("  Install mpv to stream: pkg install mpv")
        return
    repeat = False
    while True:
        title, url = results[index]
        print(f"{PINK}{BOLD}  ♪ {title}{RESET}")
        print(f"  {equalizer(62)}")
        print(f"  {DIM}{'repeat on' if repeat else 'auto-next'} · n next · p prev · r repeat · q quit{RESET}")
        proc_url = subprocess.run(
            ["yt-dlp", "-f", "bestaudio", "-g", "--no-warnings", url],
            capture_output=True, text=True)
        stream = proc_url.stdout.strip().splitlines()
        if not stream:
            print("  Could not open that track, skipping...")
            index = (index + 1) % len(results)
            continue
        proc = subprocess.Popen(["mpv", "--no-video", "--really-quiet", stream[0]])
        while proc.poll() is None:
            key = read_key()
            if key == "q":
                proc.terminate(); return
            elif key == "n":
                proc.terminate()
                index = (index + 1) % len(results)
                break
            elif key == "p":
                proc.terminate()
                index = (index - 1) % len(results)
                break
            elif key == "r":
                repeat = not repeat
                print(f"  {DIM}repeat {'on' if repeat else 'off'}{RESET}")
        else:
            if not repeat:
                index = (index + 1) % len(results)



def search_archive(query: str):
    """Archive.org audio search - free, no account, no VPN."""
    import json as _json
    import urllib.parse
    import urllib.request
    params = urllib.parse.urlencode({
        "q": f"{query} AND mediatype:audio",
        "fl[]": ["identifier", "title"],
        "rows": 10, "output": "json"})
    url = f"https://archive.org/advancedsearch.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "neonamp/1.0"})
    try:
        data = _json.loads(urllib.request.urlopen(req, timeout=15).read())
        docs = data["response"]["docs"]
    except Exception:
        return []
    results = []
    for doc in docs:
        ident = doc.get("identifier")
        if not ident:
            continue
        try:
            meta = _json.loads(urllib.request.urlopen(
                f"https://archive.org/metadata/{ident}", timeout=15).read())
            files = [f["name"] for f in meta.get("files", [])
                     if f["name"].lower().endswith((".mp3", ".ogg", ".m4a"))]
            if files:
                results.append((str(doc.get("title", ident))[:60],
                                f"https://archive.org/download/{ident}/{files[0]}"))
        except Exception:
            pass
    return results


def play_radio(query: str):
    """Internet radio via Radio Browser - free, no account, no VPN."""
    import json as _json
    import urllib.parse
    import urllib.request
    print(f"{CYAN}  searching radio: {query}{RESET}")
    stations = None
    for host in ("de1", "de2", "nl1", "at1"):
        url = (f"https://{host}.api.radio-browser.info/json/stations/search?"
               + urllib.parse.urlencode({"name": query, "limit": 10,
                                         "order": "clickcount", "reverse": "true"}))
        req = urllib.request.Request(url, headers={"User-Agent": "neonamp/1.0"})
        try:
            stations = _json.loads(urllib.request.urlopen(req, timeout=20).read())
            break
        except Exception:
            continue
    if stations is None:
        print("  Radio search failed, try again in a moment.")
        return
    stations = [s for s in stations if s.get("url_resolved")]
    if not stations:
        print("  No stations found.")
        return
    for i, s in enumerate(stations, 1):
        print(f"  {CYAN}{i}.{RESET} {s['name'][:55]} {DIM}{s.get('country','')}{RESET}")
    choice = input(f"\n  {DIM}pick a number (enter = 1): {RESET}").strip()
    index = int(choice) - 1 if choice.isdigit() else 0
    station = stations[index]
    print(f"{PINK}{BOLD}  ♪ {station['name']}{RESET}")
    print(f"  {equalizer()}")
    print(f"  {DIM}ctrl+c to stop{RESET}")
    if shutil.which("mpv"):
        subprocess.run(["mpv", "--no-video", station["url_resolved"]])
    else:
        print("  Install mpv: pkg install mpv")

GENRES = {
    "lofi": "lofi hip hop chill beats",
    "hiphop": "hip hop rap",
    "jazz": "jazz smooth",
    "rock": "rock",
    "metal": "metal",
    "pop": "pop hits",
    "electronic": "electronic dance",
    "phonk": "phonk drift",
    "anime": "anime opening",
    "japanese": "japanese city pop",
    "persian": "persian pop",
    "classical": "classical piano",
    "ambient": "ambient dark",
    "synthwave": "synthwave cyberpunk",
}


def genre_menu():
    for i, line in enumerate(BANNER.strip("\n").split("\n")):
        color = [CYAN, PURPLE, PINK][i % 3]
        print(f"{color}{BOLD}{line}{RESET}")
    print(f"  {DIM}{'─' * 62}{RESET}")
    names = list(GENRES)
    for i, name in enumerate(names, 1):
        print(f"  {CYAN}{i}.{RESET} {name}")
    choice = input(f"\n  {DIM}pick a genre (number or name): {RESET}").strip().lower()
    if choice.isdigit() and 1 <= int(choice) <= len(names):
        genre = names[int(choice) - 1]
    elif choice in GENRES:
        genre = choice
    else:
        genre = choice or "lofi"
    search_online(GENRES.get(genre, genre))


if __name__ == "__main__":
    main()

