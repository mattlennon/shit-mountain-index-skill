# Shit Mountain Index Skill (屎山指数)

An entertainment-grade tech-debt scorer for AI agents. Point it at any git
repository and it computes a **0–100 Shit Mountain Index (higher = worse)**
from 8 language-agnostic metrics, awards a wuxia rank (名门正派 → 东方不败),
and produces a Chinese Markdown report plus an 800×450 SVG share card.

Single-file Python 3, standard library only. Zero dependencies.

## Usage

```bash
python shitshan.py <repo-path> [-o <output-dir>]
```

Outputs (written to `<output-dir>`, default: the repository root):

- `shit-mountain-report.md` — full Chinese report
- `shit-mountain-card.svg` — Chinese poster card, opens in any browser

Non-git directories, empty repositories and repositories without commits are
refused with a friendly error and a non-zero exit code. Repositories with
< 10 source files or < 20 commits are scored anyway, but flagged
"样本量不足，分数仅供娱乐".

## Sample output

```
屎山指数：67.5 / 100 —— 魔教长老
「维护此码者，须先自断一臂」
报告: /path/to/repo/shit-mountain-report.md
卡片: /path/to/repo/shit-mountain-card.svg
```

The card: huge total score, color-coded rank, one-line verdict, project name
and date — designed to be screenshotted and shared.

## The 8 metrics (equal weight, 12.5 points each)

| # | Metric | Raw value | 0 pts | Full marks |
|---|---|---|---|---|
| 1 | Monolith files | share of files > 500 lines | 0% | ≥ 30% |
| 2 | TODO density | TODO/FIXME/HACK/XXX per 1000 lines | 0 | ≥ 10 |
| 3 | Ancestral code | sampled blame lines older than 3 years | 0% | ≥ 50% |
| 4 | Commit messages | low-info subjects ("fix", "wip", <10 chars, …) | ≤ 5% | ≥ 60% |
| 5 | Bomb commits | commits touching > 500 lines | 0% | ≥ 30% |
| 6 | Test ratio (reverse) | test lines / source lines | ≥ 40% | 0% |
| 7 | Zombie files | files untouched for > 1 year | 0% | ≥ 40% |
| 8 | Duplicate code | lines covered by ≥ 8-line duplicated blocks | 0% | ≥ 20% |

Full definitions, threshold rationale, anti-gaming notes and known
limitations: [`references/metrics.md`](references/metrics.md). Thresholds are
frozen at v0.1 so scores stay comparable across projects and time.

## Performance

- < 1k files: < 10 s
- 10k files: < 60 s (sampled `git blame` dominates: ≤ 30 files, 5 s per-file
  timeout, 60 s total timebox, seed = HEAD hash for reproducibility)
- Zombie detection and duplicate detection are single-pass (one batched
  `git log --format='%ct' --name-only`; O(n) 8-line window hashing).

## Font caveat for the SVG card

The card renders Chinese text with the font stack
`"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif`. On machines
without any CJK font installed, the card shows tofu boxes instead of Chinese
characters. Accepted risk: screenshots almost always happen on machines with
Chinese fonts.

## Development

```bash
bash tests/make_fixture.sh   # builds clean / extreme / mixed fixture repos
bash tests/run_tests.sh      # range assertions, behavior assertions, perf
```

Fixtures land in `tests/fixtures/` (git-ignored). Tests anchor the two poles:
the clean fixture must score 0–19 (名门正派), the extreme fixture 80–100
(东方不败); the mixed fixture is asserted against a wide mid-range band, never
an exact score.

中文说明见 [README.zh-CN.md](README.zh-CN.md)。
