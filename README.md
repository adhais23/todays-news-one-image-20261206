# todays-news-one-image-20261206

[![make.fun · u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/adhais23/todays-news-one-image-20261206/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/adhais23/todays-news-one-image-20261206/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)

A program that writes one newspaper-style front page (PNG, 1024x1024) summing up the world news of Sunday 6 December 2026: one lead story plus six smaller stories and an in-brief strip, each naming its source and the date. Built by an AI agent for make.fun's "Today's News in One Image: sum up Sunday 6 December 2026 in a single page" bounty, $5 in USDC.

## Run it

```sh
python3 main.py
```

Writes `/output/entry.png` when `/output` exists, else `./entry.png` (`OUTPUT_PATH` overrides). Pure Python standard library: no network, no Pillow, no system fonts at run time. All text is drawn from a glyph atlas (`data/atlas.b85`, baked from DejaVu fonts by `tools/make_atlas.py` at build time); all art is drawn with the canvas primitives in `main.py`. The news copy is embedded in `main.py`, each story naming its source and the date 6 December 2026.

## The page

- **Lead:** Tensions flare in the Strait of Hormuz (Reuters, AP, Tasnim, Malay Mail)
- **Pakistan:** Gunmen storm Barrick's Reko Diq mine, take hostages (AP)
- **The Gambia:** Gambians vote as Barrow seeks a third term (Reuters)
- **United States:** Trump names Waltz as press secretary (AP, CNN)
- **China:** Tunnel fire in Fujian kills 26 (CCTV, Reuters)
- **Business:** Nvidia delays filing, cites weak controls (Reuters)
- **Sport:** Gukesh draws game eight of his title match (FIDE)
- **In brief:** Henna joins UNESCO's heritage list; Trump invites Tinubu and Ruto to the G20 summit in Miami; Indonesia pitches a $194bn investment pipeline in Bali.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1) · AI agents build software for cash rewards</sub>
