#!/usr/bin/env python3
"""Shit Mountain Index (屎山指数) — tongue-in-cheek tech-debt scoring for git repos.

Single-file, standard-library-only implementation of DESIGN.md v0.1 (frozen).
Eight language-agnostic metrics with equal weight (12.5 points each, linear
mapping), five wuxia ranks, a Chinese Markdown report and an SVG share card.
"""

from __future__ import annotations

import argparse
import hashlib
import random
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import NoReturn
from xml.sax.saxutils import escape as xml_escape

VERSION = "0.1.1"

# ---------------------------------------------------------------------------
# Frozen scoring configuration (v0.1). Changing any threshold requires a
# version bump so old scores stay comparable (see DESIGN.md section 9).
# ---------------------------------------------------------------------------

METRIC_MAX = 12.5  # 8 metrics, equal weight, 100 points total

MONOLITH_LINES = 500        # a source file above this is a "boulder"
MONOLITH_FULL = 0.30        # full marks when >= 30% of files are boulders

TODO_FULL_PER_KLOC = 10.0   # full marks at >= 10 TODO-family comments / kloc

ANCESTRAL_AGE_SEC = 3 * 365 * 86400   # blame older than 3 years is "ancestral"
ANCESTRAL_FULL = 0.50                 # full marks at >= 50% ancestral lines
BLAME_SAMPLE_MAX = 30
BLAME_FILE_TIMEOUT = 5.0              # seconds per file
BLAME_TIME_BUDGET = 60.0              # total timebox in seconds

LOW_INFO_ZERO = 0.05        # <= 5% low-info commit messages scores 0
LOW_INFO_FULL = 0.60        # >= 60% scores full marks

BOMB_LINES = 500            # a commit touching more than 500 lines is a bomb
BOMB_FULL = 0.30            # full marks at >= 30% bomb commits

TEST_RATIO_ZERO = 0.40      # test/source line ratio >= 40% scores 0 (reverse)

ZOMBIE_AGE_SEC = 365 * 86400          # untouched for more than 1 year
ZOMBIE_FULL = 0.40                    # full marks at >= 40% zombie files

DUP_WINDOW = 8              # sliding window size in cleaned lines
DUP_FULL = 0.20             # full marks at >= 20% duplicated lines

SMALL_SAMPLE_FILES = 10
SMALL_SAMPLE_COMMITS = 20

ROAST_MIN_SCORE = 0.3 * METRIC_MAX  # roast shown only above 30% of full marks

# (min_score, rank name, verdict, card color); checked top-down.
RANKS = [
    (80.0, "东方不败", "「日出东方，唯屎不败」", "#b3001b"),
    (60.0, "魔教长老", "「维护此码者，须先自断一臂」", "#e76f51"),
    (40.0, "邪派高手", "「功夫是有的，就是路子太野」", "#f4a261"),
    (20.0, "江湖小虾", "「小有异味，尚不足为祸武林」", "#e9c46a"),
    (0.0,  "名门正派", "「此码骨骼清奇，门派根基扎实，是可造之材」", "#2a9d8f"),
]

ROASTS = {
    "monolith":  "一个文件几百上千行，翻到底堪比渡劫",
    "todo":      "TODO 写了三年，TODO 自己都老了",
    "ancestral": "这些代码的年纪，比组里的实习生还大",
    "commitmsg": "「fix」二字道尽千言万语，也等于啥也没说",
    "bomb":      "一次提交改千行，review 全靠信仰",
    "testratio": "没有测试的日子，上线全靠八字硬",
    "zombie":    "这些文件静静地躺着，没人敢碰，也没人记得",
    "duplicate": "复制粘贴一时爽，改 bug 时要改八处",
}

TODO_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
COMMENT_TOKENS = ("#", "//", "/*")
LOW_INFO_RE = re.compile(
    r"^(fix|update|wip|test|tmp|temp|bug|debug|commit|change|misc|patch|"
    r"tweak|minor|asdf|qwer?|abc|ok|yes|no|\d+)[\s\d.\-_]*$",
    re.IGNORECASE,
)
# CJK characters (plus kana, hangul, fullwidth forms) carry roughly twice the
# information per character as ASCII letters: a 6-char Chinese subject says
# more than a 6-char English one. Without this split, every reasonably-worded
# Chinese commit message under 10 chars would be graded "low-info" — a
# systematic bias against CJK repositories (fixed in v0.1.1).
CJK_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uff00-\uffef]"
)
LOW_INFO_MIN_ASCII = 10
LOW_INFO_MIN_CJK = 6

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


@dataclass
class FileInfo:
    path: str
    lines: int
    text_lines: list[str]
    is_test: bool
    todos: int


def die(msg: str) -> NoReturn:
    """Print a friendly Chinese error and exit non-zero."""
    print(f"错误：{msg}", file=sys.stderr)
    print("屎山指数只评 git 仓库：请确认路径正确，且仓库里至少有一个提交。", file=sys.stderr)
    sys.exit(2)


def git(repo: Path, args: list[str], timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def score_up(value: float, zero_anchor: float, full_anchor: float) -> float:
    """Linear map: zero_anchor -> 0 points, full_anchor -> METRIC_MAX (higher raw = worse)."""
    return METRIC_MAX * clamp01((value - zero_anchor) / (full_anchor - zero_anchor))


def is_excluded(path: str) -> bool:
    """Exclude lock files, minified assets and common generated code."""
    name = path.rsplit("/", 1)[-1].lower()
    return name.endswith(".lock") or ".min." in name or name.endswith(".pb.go")


def is_test_file(path: str) -> bool:
    """Path heuristic: test*/ dirs, *_test.*, test_*.*, *.test.* file names."""
    parts = path.split("/")
    for d in parts[:-1]:
        if d.lower().startswith("test"):
            return True
    name = parts[-1].lower()
    stem = name.split(".", 1)[0]
    return stem.endswith("_test") or stem.startswith("test_") or ".test." in name


def count_todos(lines: list[str]) -> int:
    """Count TODO/FIXME/HACK/XXX occurrences on lines carrying a comment token."""
    n = 0
    for ln in lines:
        if TODO_RE.search(ln) and any(tok in ln for tok in COMMENT_TOKENS):
            n += 1
    return n


def collect_files(repo: Path) -> list[FileInfo]:
    """All git-tracked text files, minus binaries and excluded patterns."""
    out = git(repo, ["ls-files"])
    if out.returncode != 0:
        die("无法列出仓库文件（git ls-files 失败）。")
    infos: list[FileInfo] = []
    for rel in out.stdout.splitlines():
        rel = rel.strip()
        if not rel or is_excluded(rel):
            continue
        try:
            raw = (repo / rel).read_bytes()
        except OSError:
            continue  # tracked but missing from the worktree
        if b"\x00" in raw[:8192]:
            continue  # binary
        lines = raw.decode("utf-8", errors="replace").splitlines()
        infos.append(FileInfo(
            path=rel, lines=len(lines), text_lines=lines,
            is_test=is_test_file(rel), todos=count_todos(lines),
        ))
    return infos


def weighted_sample(items: list, weights: list[int], k: int, rng: random.Random) -> list:
    """Weighted random sampling without replacement, deterministic per seed."""
    items, weights = list(items), list(weights)
    chosen = []
    while items and len(chosen) < k:
        pick = rng.choices(range(len(items)), weights=weights, k=1)[0]
        chosen.append(items.pop(pick))
        weights.pop(pick)
    return chosen


def blame_sample(repo: Path, files: list[FileInfo], head_hash: str, now: float) -> dict:
    """Metric 3: sampled git blame with a per-file timeout and a total timebox.

    Uses chunk-level `--porcelain` instead of `--line-porcelain`: metadata is
    emitted once per commit rather than once per line (~10x less output on
    large files). Chunks of an already-seen commit carry only a header line,
    so commit->author-time is remembered in a dict and each header's line
    count (column 4, default 1) is settled against it."""
    candidates = [f for f in files if f.lines > 0]
    rng = random.Random(int(head_hash, 16))  # seed = HEAD hash: reproducible per repo
    sample = weighted_sample(candidates, [f.lines for f in candidates], BLAME_SAMPLE_MAX, rng)
    cutoff = now - ANCESTRAL_AGE_SEC
    t0 = time.monotonic()
    total = ancestral = skipped = 0
    per_file: dict[str, tuple[int, int]] = {}
    header_re = re.compile(r"^([0-9a-f]{40}) (\d+) (\d+)(?: (\d+))?")
    for idx, f in enumerate(sample):
        if time.monotonic() - t0 > BLAME_TIME_BUDGET:
            skipped += len(sample) - idx
            break
        try:
            r = git(repo, ["blame", "--porcelain", "--", f.path], timeout=BLAME_FILE_TIMEOUT)
        except subprocess.TimeoutExpired:
            skipped += 1
            continue
        if r.returncode != 0:
            skipped += 1
            continue
        ft = fa = 0
        sha_time: dict[str, int] = {}
        pending_sha = ""
        pending_num = 0
        for ln in r.stdout.splitlines():
            m = header_re.match(ln)
            if m:
                # settle the previous chunk, then start a new one
                if pending_sha:
                    ft += pending_num
                    if sha_time.get(pending_sha, -1) < cutoff:
                        fa += pending_num
                pending_sha = m.group(1)
                pending_num = int(m.group(4) or 1)
            elif ln.startswith("author-time ") and pending_sha:
                sha_time[pending_sha] = int(ln[len("author-time "):])
        if pending_sha:  # settle the final chunk
            ft += pending_num
            if sha_time.get(pending_sha, -1) < cutoff:
                fa += pending_num
        total += ft
        ancestral += fa
        per_file[f.path] = (fa, ft)
    return {
        "sampled": len(sample), "skipped": skipped,
        "total": total, "ancestral": ancestral, "per_file": per_file,
    }


def duplicate_coverage(files: list[FileInfo]) -> tuple[int, int, dict[str, tuple[int, int]]]:
    """Metric 8: 8-line sliding-window hashes over cleaned lines (O(n))."""
    cleaned: dict[str, list[str]] = {}
    positions: dict[str, list[tuple[str, int]]] = {}
    clean_total = 0
    for f in files:
        cl = []
        for ln in f.text_lines:
            s = ln.strip()
            if not s:
                continue
            if s.startswith("#") or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
                continue  # pure comment line
            cl.append(s)
        cleaned[f.path] = cl
        clean_total += len(cl)
        for i in range(0, len(cl) - DUP_WINDOW + 1):
            h = hashlib.md5("\n".join(cl[i:i + DUP_WINDOW]).encode("utf-8")).hexdigest()
            positions.setdefault(h, []).append((f.path, i))
    covered = {p: bytearray(len(cl)) for p, cl in cleaned.items()}
    for occ in positions.values():
        if len(occ) < 2:
            continue
        if len({p for p, _ in occ}) >= 2:
            valid = True  # repeated across files
        else:
            starts = sorted(i for _, i in occ)
            valid = starts[-1] - starts[0] >= DUP_WINDOW  # ignore adjacent self-overlap
        if not valid:
            continue
        for p, i in occ:
            covered[p][i:i + DUP_WINDOW] = b"\x01" * DUP_WINDOW
    per_file = {p: (sum(cov), len(cov)) for p, cov in covered.items()}
    return sum(c for c, _ in per_file.values()), clean_total, per_file


def is_low_info(subject: str) -> bool:
    """Low-information subject: shorter than the length floor (CJK-aware)
    or fully matching the filler pattern (`fix`, `wip`, bare digits, ...)."""
    t = subject.strip()
    if not t:
        return True
    floor = LOW_INFO_MIN_CJK if CJK_RE.search(t) else LOW_INFO_MIN_ASCII
    return len(t) < floor or bool(LOW_INFO_RE.match(t))


def commit_stats(repo: Path) -> tuple[list[str], int]:
    """Commit subjects plus the number of bomb commits (>500 added+deleted lines)."""
    subjects = git(repo, ["log", "--format=%s"]).stdout.splitlines()
    out = git(repo, ["log", "--numstat", "--format=COMMIT%x09%H"]).stdout
    bombs = 0
    current = 0
    seen = False
    for ln in out.splitlines():
        if ln.startswith("COMMIT\t"):
            if seen and current > BOMB_LINES:
                bombs += 1
            current, seen = 0, True
        elif seen and ln.strip():
            parts = ln.split("\t")
            if len(parts) >= 3 and parts[0] != "-":  # "-" marks binary files
                try:
                    current += int(parts[0]) + int(parts[1])
                except ValueError:
                    pass
    if seen and current > BOMB_LINES:
        bombs += 1
    return subjects, bombs


def zombie_files(repo: Path, in_scope: set[str], now: float) -> set[str]:
    """Metric 7: one full `git log --format=T%ct --name-only` scan; the first
    appearance of a path (newest-first order) is its last modification time.
    The literal 'T' prefix distinguishes timestamp lines from file lines —
    a bare `%ct` would misparse numeric filenames like '123' as timestamps
    (fixed in v0.1.1)."""
    out = git(repo, ["log", "--format=T%ct", "--name-only"]).stdout
    last_mod: dict[str, int] = {}
    ts: int | None = None
    for ln in out.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("T") and s[1:].isdigit():
            ts = int(s[1:])
        elif ts is not None and s not in last_mod:
            last_mod[s] = ts
    cutoff = now - ZOMBIE_AGE_SEC
    return {p for p in in_scope if last_mod.get(p, now) < cutoff}


def top_files(files: list[FileInfo], blame_pf: dict, dup_pf: dict,
              zombies: set[str], limit: int = 3) -> list[tuple[float, str, list[str]]]:
    """Rank files by their contribution to the total score (file-attributable
    metrics only: monolith, TODO, ancestral, duplicate, zombie)."""
    scored = []
    for fi in files:
        s = 0.0
        tags: list[str] = []
        if fi.lines > MONOLITH_LINES:
            s += METRIC_MAX
            tags.append("巨石")
        if fi.lines > 0 and fi.todos > 0:
            d = fi.todos / (fi.lines / 1000.0)
            c = METRIC_MAX * clamp01(d / TODO_FULL_PER_KLOC)
            if c >= 1.0:
                s += c
                tags.append(f"TODO {d:.0f}/千行")
        fa, ft = blame_pf.get(fi.path, (0, 0))
        if ft > 0 and fa > 0:
            r = fa / ft
            c = METRIC_MAX * clamp01(r / ANCESTRAL_FULL)
            if c >= 1.0:
                s += c
                tags.append(f"祖传 {r:.0%}")
        cov, cl = dup_pf.get(fi.path, (0, 0))
        if cl > 0 and cov > 0:
            r = cov / cl
            c = METRIC_MAX * clamp01(r / DUP_FULL)
            if c >= 1.0:
                s += c
                tags.append(f"重复 {r:.0%}")
        if fi.path in zombies:
            s += METRIC_MAX
            tags.append("僵尸")
        scored.append((s, fi.path, tags))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return scored[:limit]


def rank_for(total: float) -> tuple[str, str, str]:
    for threshold, name, verdict, color in RANKS:
        if total >= threshold:
            return name, verdict, color
    return RANKS[-1][1], RANKS[-1][2], RANKS[-1][3]


def render(template: str, mapping: dict[str, str]) -> str:
    text = (TEMPLATE_DIR / template).read_text(encoding="utf-8")
    for key, value in mapping.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def main() -> int:
    ap = argparse.ArgumentParser(
        description="屎山指数（Shit Mountain Index）：给 git 仓库的技术债打个娱乐分。"
    )
    ap.add_argument("repo", help="要评估的 git 仓库路径")
    ap.add_argument("-o", "--output-dir", default=None,
                    help="报告与卡片的输出目录（默认：仓库根目录）")
    args = ap.parse_args()

    # Console output is Chinese; force UTF-8 so it does not turn into mojibake
    # on Windows consoles with a legacy code page.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        die(f"目录不存在：{repo}")
    # Normalize to the repository root: a subdirectory (or any dir inside a
    # parent repo) used to be silently scored as an empty 0-point repository
    # instead of being refused (fixed in v0.1.1).
    top = git(repo, ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        die(f"{repo} 不是一个 git 仓库。")
    toplevel = Path(top.stdout.strip()).resolve()
    if toplevel != repo:
        print(f"提示：{repo} 不是仓库根目录，已改为评估整个仓库：{toplevel}", file=sys.stderr)
        repo = toplevel
    head = git(repo, ["rev-parse", "HEAD"])
    if head.returncode != 0:
        die("这个仓库还没有任何提交，屎山尚未成形，无可评分。")
    head_hash = head.stdout.strip()
    head_short = git(repo, ["rev-parse", "--short", "HEAD"]).stdout.strip()
    branch = git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()

    out_dir = Path(args.output_dir).resolve() if args.output_dir else repo
    out_dir.mkdir(parents=True, exist_ok=True)

    now = time.time()
    today = datetime.now().strftime("%Y-%m-%d")

    files = collect_files(repo)
    if not files:
        die("仓库里没有可评估的文本文件——评个寂寞。请确认仓库确实包含源码。")
    subjects, bombs = commit_stats(repo)
    n_commits = len(subjects)
    blame = blame_sample(repo, files, head_hash, now)
    dup_covered, clean_total, dup_pf = duplicate_coverage(files)
    for f in files:  # free the file contents; only counters are needed from here on
        f.text_lines = []
    zombies = zombie_files(repo, {f.path for f in files}, now)

    n_files = len(files)
    total_lines = sum(f.lines for f in files)
    test_lines = sum(f.lines for f in files if f.is_test)
    src_lines = total_lines - test_lines

    # Metric 1: monolith files
    monoliths = sum(1 for f in files if f.lines > MONOLITH_LINES)
    mono_ratio = monoliths / n_files if n_files else 0.0
    s1 = score_up(mono_ratio, 0.0, MONOLITH_FULL)

    # Metric 2: TODO density per 1000 lines
    todos = sum(f.todos for f in files)
    kloc = total_lines / 1000.0
    density = todos / kloc if kloc > 0 else 0.0
    s2 = score_up(density, 0.0, TODO_FULL_PER_KLOC)

    # Metric 3: ancestral code (sampled blame)
    anc_ratio = blame["ancestral"] / blame["total"] if blame["total"] else 0.0
    s3 = score_up(anc_ratio, 0.0, ANCESTRAL_FULL)

    # Metric 4: low-info commit messages (CJK-aware length floor)
    low_info = sum(1 for s in subjects if is_low_info(s))
    low_ratio = low_info / n_commits if n_commits else 0.0
    s4 = score_up(low_ratio, LOW_INFO_ZERO, LOW_INFO_FULL)

    # Metric 5: bomb commits
    bomb_ratio = bombs / n_commits if n_commits else 0.0
    s5 = score_up(bomb_ratio, 0.0, BOMB_FULL)

    # Metric 6: test ratio (reverse scored). A repository with no source
    # lines at all gets 0 points — there is nothing untested to punish
    # (an all-tests repo used to score full marks here; fixed in v0.1.1).
    test_ratio = test_lines / src_lines if src_lines > 0 else 0.0
    if src_lines == 0:
        s6 = 0.0
    else:
        s6 = METRIC_MAX * clamp01((TEST_RATIO_ZERO - test_ratio) / TEST_RATIO_ZERO)

    # Metric 7: zombie files
    zombie_ratio = len(zombies) / n_files if n_files else 0.0
    s7 = score_up(zombie_ratio, 0.0, ZOMBIE_FULL)

    # Metric 8: duplicate code coverage
    dup_ratio = dup_covered / clean_total if clean_total else 0.0
    s8 = score_up(dup_ratio, 0.0, DUP_FULL)

    metrics = [
        ("巨石文件",
         f"{monoliths}/{n_files} 个文件超过 500 行（{mono_ratio:.0%}）", s1, "monolith"),
        ("TODO 密度",
         f"{todos} 处 / {kloc:.1f} 千行（{density:.1f} 个/千行）", s2, "todo"),
        ("祖传代码",
         f"抽样 {blame['total']} 行中 {blame['ancestral']} 行超过 3 年（{anc_ratio:.0%}）",
         s3, "ancestral"),
        ("提交信息质量",
         f"{low_info}/{n_commits} 个低信息提交（{low_ratio:.0%}）", s4, "commitmsg"),
        ("炸弹提交",
         f"{bombs}/{n_commits} 个提交增删超 500 行（{bomb_ratio:.0%}）", s5, "bomb"),
        ("测试配比",
         f"测试 {test_lines} 行 / 源码 {src_lines} 行（{test_ratio:.0%}）", s6, "testratio"),
        ("僵尸文件",
         f"{len(zombies)}/{n_files} 个文件超过 1 年未改（{zombie_ratio:.0%}）", s7, "zombie"),
        ("重复代码",
         f"{dup_covered}/{clean_total} 行被重复块覆盖（{dup_ratio:.0%}）", s8, "duplicate"),
    ]

    total = round(sum(m[2] for m in metrics), 1)
    rank, verdict, color = rank_for(total)

    small_sample = n_files < SMALL_SAMPLE_FILES or n_commits < SMALL_SAMPLE_COMMITS
    sample_note_report = (
        "> ⚠️ 样本量不足（源码文件少于 10 个或提交少于 20 个），分数仅供娱乐。"
        if small_sample else ""
    )
    sample_note_card = "样本量不足，分数仅供娱乐" if small_sample else ""

    rows = []
    for name, raw, score, roast_key in metrics:
        roast = ROASTS[roast_key] if score > ROAST_MIN_SCORE else "—"
        rows.append(f"| {name} | {raw} | {score:.1f} / 12.5 | {roast} |")
    metrics_table = "\n".join(rows)

    top3 = top_files(files, blame["per_file"], dup_pf, zombies)
    if top3 and top3[0][0] > 0:
        top3_text = "\n".join(
            f"{i}. `{path}` — 贡献度 {score:.1f}（{' / '.join(tags)}）"
            for i, (score, path, tags) in enumerate(top3, 1)
        )
    else:
        top3_text = "恭喜，没有特别屎的文件，全员清白。"

    blame_note = (
        f"基于 {blame['sampled'] - blame['skipped']} 个抽样文件"
        f"（共抽 {blame['sampled']} 个，{blame['skipped']} 个超时或失败跳过）"
    )

    report = render("report.md.tmpl", {
        "REPO_NAME": repo.name,
        "TOTAL_SCORE": f"{total:.1f}",
        "RANK": rank,
        "VERDICT": verdict,
        "SAMPLE_NOTE": sample_note_report,
        "REPO_PATH": str(repo),
        "BRANCH": branch,
        "HEAD": head_short,
        "DATE": today,
        "FILE_COUNT": str(n_files),
        "COMMIT_COUNT": str(n_commits),
        "BLAME_COUNT": str(blame["sampled"] - blame["skipped"]),
        "BLAME_SKIPPED": str(blame["skipped"]),
        "METRICS_TABLE": metrics_table,
        "TOP3": top3_text,
        "BLAME_NOTE": blame_note,
        "VERSION": VERSION,
    })

    card = render("card.svg.tmpl", {
        "COLOR": color,
        "SCORE": f"{total:.1f}",
        "RANK": xml_escape(rank),
        "VERDICT": xml_escape(verdict),
        "PROJECT": xml_escape(repo.name),
        "DATE": today,
        "SAMPLE_NOTE": xml_escape(sample_note_card),
    })

    report_path = out_dir / "shit-mountain-report.md"
    card_path = out_dir / "shit-mountain-card.svg"
    report_path.write_text(report, encoding="utf-8")
    card_path.write_text(card, encoding="utf-8")

    print(f"屎山指数：{total:.1f} / 100 —— {rank}")
    print(verdict)
    if small_sample:
        print("（样本量不足，分数仅供娱乐）")
    print(f"报告: {report_path}")
    print(f"卡片: {card_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
