# neonamp

A neon music player for your terminal. Animated equalizer, track list and keyboard controls, in cyberpunk colors.

Built for Termux, works on Linux too.

## Install

```bash
pkg install mpv        # Termux (or: apt install mpv)
git clone https://github.com/crackedlonely/neonamp.git
echo "alias neonamp='python ~/neonamp/neonamp.py'" >> ~/.bashrc
source ~/.bashrc
```

## Use

```bash
neonamp ~/storage/music    # play a folder
neonamp song.mp3           # play one file
```

Keys: **space** pause/resume · **n** next · **p** previous · **q** quit

## License

MIT — see [LICENSE](LICENSE).
