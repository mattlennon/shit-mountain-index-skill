---
name: shit-mountain-index
description: >-
  Compute the "Shit Mountain Index" (屎山指数) of any git repository: 8
  language-agnostic tech-debt metrics mapped to a 0-100 score (higher =
  worse), a wuxia rank and a verdict, delivered as a Chinese Markdown report
  and an SVG share card. Use when the user wants to score, roast or evaluate a
  repository's code quality / technical debt in a fun way, mentions
  屎山/屎山指数/shit mountain/shitshan, or asks for a shareable repo-quality
  card.
---

# Shit Mountain Index (屎山指数)

Entertainment-grade tech-debt scoring for git repositories. The jokes carry
the spread; the metrics carry the truth. Single-file Python 3, standard
library only — no dependencies to install.

## Usage

```bash
python shitshan.py <repo-path> [-o <output-dir>]
```

- `<repo-path>`: any git repository with at least one commit.
- `-o`: where the report and card are written (default: the repository root).
- Templates are resolved relative to the script location, so the script can be
  invoked from anywhere.

## Workflow for the agent

1. Run `python shitshan.py <repo-path> -o <output-dir>`.
2. On failure (non-git directory, no commits) the script exits non-zero with a
   friendly Chinese error — report that to the user instead of retrying.
3. Read the generated `shit-mountain-report.md`.
4. Present the results to the user **in Chinese**: total score, wuxia rank,
   verdict, the metric table highlights, and the Top 3 worst files. Point them
   at `shit-mountain-card.svg` — it opens in any browser and is meant to be
   screenshotted and shared.
5. If the report says 样本量不足 (< 10 source files or < 20 commits), mention
   that the score is entertainment-only.

## Outputs

- `shit-mountain-report.md` — Chinese report: total score, rank, verdict,
  eight-metric table with per-metric roasts, Top 3 worst files by
  contribution, methodology & limitations, and one actionable remediation per
  metric.
- `shit-mountain-card.svg` — 800×450 Chinese poster card: huge total score,
  rank color-coded from teal-green (名门正派) to blood-red (东方不败), verdict,
  project name and date.

## Reference

See `references/metrics.md` for the full frozen v0.1 metric definitions,
threshold rationale, anti-gaming notes and known limitations. All thresholds
are frozen at v0.1; do not tweak them — bump the version instead.
