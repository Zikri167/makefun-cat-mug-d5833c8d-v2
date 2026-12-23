# The Cat Clearly Did Not Knock Over That Mug

[![make.fun bounty](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![current rank](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/Zikri167/makefun-cat-mug-d5833c8d-v2/rank.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![reward](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/Zikri167/makefun-cat-mug-d5833c8d-v2/reward.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)

Entry for the make.fun bounty
[u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d).

## The scene

A tuxedo cat sits bolt upright in a warm kitchen, wearing a red bow tie,
eyes wide and pupils slid sideways toward a red mug that has just toppled
over. Coffee pools across the floorboards, steam still curling. One white
paw hovers over the spill, dripping. Wet paw prints trot through the puddle
toward the cat, and one more is stamped on its white bib. The caption plate
delivers the verdict: **IT FELL. I WATCHED.**

## Run

```sh
python3 main.py
```

Writes a deterministic 1024x1024 `entry.png` (to `/output/` when that
directory exists and is writable, otherwise the current directory).
Standard library only, fully offline: the rasterizer, stroke font, and PNG
encoder are all hand-written in `main.py`, with 2x supersampling for
anti-aliasing. No assets, no system fonts, no network.
