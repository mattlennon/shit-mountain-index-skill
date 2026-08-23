# Shit Mountain Index — Metric Definitions (v0.1 anchors, frozen; v0.1.1 parsing fixes)

Eight language-agnostic metrics. Each maps a raw value linearly onto
`[0, 12.5]` points between its zero anchor and its full-marks anchor
(values past the anchors are clamped). Total score: 0–100, **higher = worse**.
Changing any threshold requires a version bump so old scores stay comparable.
All scoring anchors are unchanged since v0.1; v0.1.1 fixed three measurement
bugs (see each metric's v0.1.1 note).

## Scope of measurement

- Population: git-tracked text files (`git ls-files`), excluding binary files
  (NUL byte in the first 8 KiB), `*.lock`, `*.min.*`, and `*.pb.go`
  (lock/minified/generated artifacts).
- The scoring target is always the **repository root**: a subdirectory path
  is normalized to its `git rev-parse --show-toplevel` (announced on stderr)
  and the whole repository is scored. (Before v0.1.1 a subdirectory — or any
  directory inside a parent repository — was silently scored as an empty
  0-point repository.)
- Empty repositories, non-git directories, repositories without commits and
  repositories without a single trackable text file are refused with a
  friendly error and a non-zero exit code.
- Small samples (< 10 source files or < 20 commits) are still scored, but the
  report and the card carry the note "样本量不足，分数仅供娱乐".

## The 8 metrics

### 1. Monolith files (巨石文件)

- Raw value: share of source files with more than 500 lines.
- Anchors: 0% → 0 points; ≥ 30% → 12.5 points.
- Rationale: a 500-line file is already hard to hold in your head; when a third
  of the codebase consists of such boulders, navigation and review collapse.

### 2. TODO density (TODO 密度)

- Raw value: number of `TODO`/`FIXME`/`HACK`/`XXX` occurrences on lines carrying
  a generic comment token (`#`, `//`, `/*`), per 1000 lines.
- Anchors: 0 → 0 points; ≥ 10 per kloc → 12.5 points.
- Rationale: a few TODOs are hygiene; ten per thousand lines is a graveyard of
  good intentions.

### 3. Ancestral code (祖传代码)

- Raw value: share of sampled lines whose latest `git blame` timestamp is older
  than 3 years.
- Anchors: 0% → 0 points; ≥ 50% → 12.5 points.
- Algorithm: weighted (by line count) random sample of up to 30 source files,
  random seed = HEAD hash (reproducible per repo/commit). Per-file blame
  timeout 5 s (skipped and counted), total timebox 60 s. The report states the
  sample size and the skip count.
- Rationale: blame is the only line-accurate source; sampling caps the cost on
  large repositories.

### 4. Commit message quality (提交信息质量)

- Raw value: share of low-information subjects from `git log --format=%s`.
  A subject counts as low-info when it is shorter than the length floor or
  fully matches a garbage pattern (`fix`, `update`, `wip`, `test`, `tmp`,
  bare numbers, and similar filler, case-insensitive).
- Length floor is CJK-aware: 10 characters for ASCII subjects, 6 characters
  for subjects containing CJK text (a Chinese character carries roughly
  twice the information of an ASCII letter; without this split, every
  well-worded short Chinese subject was graded low-info — a systematic bias
  against CJK repositories). *(v0.1.1 fix; anchors unchanged.)*
- Anchors: ≤ 5% → 0 points; ≥ 60% → 12.5 points.
- Rationale: every project has some "fix" commits (hence the 5% zero anchor);
  past 60% the history is archaeologically useless.

### 5. Bomb commits (炸弹提交)

- Raw value: share of commits whose added + deleted lines (`git log --numstat`,
  binary entries ignored) exceed 500.
- Anchors: 0% → 0 points; ≥ 30% → 12.5 points.
- Rationale: huge commits are unreviewable and unbisectable; a few are
  unavoidable (initial imports), a third is a habit.

### 6. Test ratio (测试配比, reverse scored)

- Raw value: test lines / non-test lines. Test files are detected by path
  heuristics: `test*/` directories, `*_test.*`, `test_*.*`, `*.test.*` names.
- Anchors (reverse): ratio ≥ 40% → 0 points; ratio 0% → 12.5 points.
- A repository with zero non-test lines scores 0 points on this metric:
  there is nothing untested to punish. (Before v0.1.1 an all-tests
  repository scored full marks here.)
- Rationale: 40% test-to-code is a healthy bar for line-count-based heuristics;
  zero tests is zero safety net.

### 7. Zombie files (僵尸文件)

- Raw value: share of in-scope files whose last modification is older than
  1 year.
- Anchors: 0% → 0 points; ≥ 40% → 12.5 points.
- Algorithm: one batched `git log --format='T%ct' --name-only` scan (newest
  first); the first appearance of each path is its last modification time.
  The literal `T` prefix distinguishes timestamp lines from file lines —
  with bare `%ct`, a numeric filename such as `123` was misparsed as a
  timestamp. *(v0.1.1 fix.)* Never one `git log` per file.
- Rationale: files nobody has touched for a year are either done or dead, and
  nobody dares to find out which.

### 8. Duplicate code (重复代码)

- Raw value: share of cleaned lines covered by duplicated blocks. Cleaning
  strips leading/trailing whitespace and drops empty and pure-comment lines;
  an 8-line sliding window is hashed (MD5); a hash seen ≥ 2 times counts as a
  duplicate block, except for adjacent self-overlap within a single file
  (window starts closer than 8 lines).
- Anchors: 0% → 0 points; ≥ 20% → 12.5 points.
- Complexity: O(n) hashing, seconds for a 100k-line repository.

## Ranks and verdicts (wuxia scale)

| Score | Rank | Verdict |
|---|---|---|
| 0–19 | 名门正派 | 「此码骨骼清奇，门派根基扎实，是可造之材」 |
| 20–39 | 江湖小虾 | 「小有异味，尚不足为祸武林」 |
| 40–59 | 邪派高手 | 「功夫是有的，就是路子太野」 |
| 60–79 | 魔教长老 | 「维护此码者，须先自断一臂」 |
| 80–100 | 东方不败 | 「日出东方，唯屎不败」 |

## Anti-gaming notes

- The score measures the **currently observable state**. Deleting or rewriting
  history (squashing away garbage messages, dropping old files) genuinely makes
  the number prettier — that is a feature, not a bug, and it is stated in the
  report's methodology section.
- Removing TODO comments without fixing them lowers metric 2; nothing stops
  you, and nothing should — this is entertainment-grade honesty.
- Per-metric roasts appear only above 30% of a metric's full marks, so trivial
  values do not get snark.

## Known limitations

- Test-path heuristics only cover English-ish naming. Non-English test
  directories such as `ceshi/` (拼音) are missed, understating the test ratio
  and inflating the score. Accepted in v0.1.
- Ancestral-code blame parsing switched from `--line-porcelain` (metadata
  per line) to chunk-level `--porcelain` (metadata per commit) in v0.1.1 —
  identical results, ~10x less git output on large files.
- "Source file" is defined by exclusion, not by language detection; prose
  documentation counts toward line totals.
- Top-3 file ranking attributes only the file-level metrics (monolith, TODO,
  ancestral, duplicate, zombie); commit-level metrics cannot be attributed to
  single files, and the ancestral component only covers sampled files.
- Blame sampling trades exactness for speed on large repos; the report always
  states the sample size and skip count.
- All thresholds are heuristic and frozen at v0.1; they were chosen to be
  explainable, not statistically calibrated.
