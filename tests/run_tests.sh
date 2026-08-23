#!/usr/bin/env bash
# Test suite: two-pole anchoring (clean 0-19 / extreme 80-100), wide mid-range
# assertion for mixed, behavior assertions (artifacts, valid SVG XML, methodology
# section, non-git rejection, sampling annotation) and a <10s perf budget.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
FIX="$ROOT/tests/fixtures"
OUT="$ROOT/tests/.out"
PY="${PYTHON:-python}"

PASS=0
FAIL=0
ok()  { PASS=$((PASS + 1)); echo "PASS: $1"; }
bad() { FAIL=$((FAIL + 1)); echo "FAIL: $1"; }

echo "== Generating fixtures =="
bash tests/make_fixture.sh > /dev/null

run_case() { # run_case <repo> <outdir> -> prints "<exit_code> <elapsed_seconds>"
  local repo="$1" out="$2"
  rm -rf "$out"
  mkdir -p "$out"
  local t0=$SECONDS
  "$PY" "$ROOT/shitshan.py" "$repo" -o "$out" > "$out/stdout.txt" 2>&1
  local rc=$?
  echo "$rc $((SECONDS - t0))"
}

score_of() {
  sed -n 's/^\*\*总分：\([0-9.]*\) \/ 100.*/\1/p' "$1/shit-mountain-report.md" | head -1
}

assert_range() { # assert_range <name> <score> <lo> <hi>
  if [ -n "$2" ] && awk -v s="$2" -v lo="$3" -v hi="$4" 'BEGIN{exit !(s>=lo && s<=hi)}'; then
    ok "$1 (score $2 in [$3, $4])"
  else
    bad "$1 (score '$2' not in [$3, $4])"
  fi
}

check_common() { # check_common <label> <outdir>: artifact + content assertions
  local label="$1" out="$2"
  [ -f "$out/shit-mountain-report.md" ] && ok "$label: report generated" || bad "$label: report missing"
  [ -f "$out/shit-mountain-card.svg" ] && ok "$label: card generated" || bad "$label: card missing"
  if [ -f "$out/shit-mountain-card.svg" ]; then
    SVG_PATH="$out/shit-mountain-card.svg" "$PY" -c \
      "import os, xml.etree.ElementTree as ET; ET.parse(os.environ['SVG_PATH'])" \
      && ok "$label: SVG is valid XML" || bad "$label: SVG is not valid XML"
  fi
  grep -q "口径说明" "$out/shit-mountain-report.md" \
    && ok "$label: methodology section present" || bad "$label: methodology section missing"
  grep -q "抽样" "$out/shit-mountain-report.md" \
    && ok "$label: sampling annotation present" || bad "$label: sampling annotation missing"
  grep -q "洗白建议" "$out/shit-mountain-report.md" \
    && ok "$label: remediation section present" || bad "$label: remediation section missing"
}

echo "== Clean fixture (expect 0-19, 名门正派) =="
read -r rc el <<< "$(run_case "$FIX/clean" "$OUT/clean")"
[ "$rc" -eq 0 ] && ok "clean: exit 0" || bad "clean: exit code $rc"
s=$(score_of "$OUT/clean")
assert_range "clean: score anchored low" "$s" 0 19
grep -q "名门正派" "$OUT/clean/shit-mountain-report.md" \
  && ok "clean: rank 名门正派" || bad "clean: rank not 名门正派"
[ "$el" -lt 10 ] && ok "clean: perf ${el}s < 10s" || bad "clean: too slow (${el}s)"
check_common "clean" "$OUT/clean"

echo "== Extreme fixture (expect 80-100, 东方不败) =="
read -r rc el <<< "$(run_case "$FIX/extreme" "$OUT/extreme")"
[ "$rc" -eq 0 ] && ok "extreme: exit 0" || bad "extreme: exit code $rc"
s=$(score_of "$OUT/extreme")
assert_range "extreme: score anchored high" "$s" 80 100
grep -q "东方不败" "$OUT/extreme/shit-mountain-report.md" \
  && ok "extreme: rank 东方不败" || bad "extreme: rank not 东方不败"
[ "$el" -lt 10 ] && ok "extreme: perf ${el}s < 10s" || bad "extreme: too slow (${el}s)"
check_common "extreme" "$OUT/extreme"

echo "== Mixed fixture (expect mid range 30-70) =="
read -r rc el <<< "$(run_case "$FIX/mixed" "$OUT/mixed")"
[ "$rc" -eq 0 ] && ok "mixed: exit 0" || bad "mixed: exit code $rc"
s=$(score_of "$OUT/mixed")
assert_range "mixed: score in mid range" "$s" 30 70
[ "$el" -lt 10 ] && ok "mixed: perf ${el}s < 10s" || bad "mixed: too slow (${el}s)"
check_common "mixed" "$OUT/mixed"

echo "== Non-git directory rejection =="
# Must live OUTSIDE any git repository: when this skill repo itself is a git
# repo, a not-git dir inside it would resolve to the parent repo and the old
# script silently scored it as an empty 0-point repository.
NOTGIT="$(mktemp -d)"
r=0; "$PY" "$ROOT/shitshan.py" "$NOTGIT" -o "$OUT/notgit-out" > /dev/null 2>&1 || r=$?
[ "$r" -ne 0 ] && ok "non-git directory rejected with non-zero exit" || bad "non-git directory accepted"
rm -rf "$NOTGIT"

echo "== Subdirectory normalization & empty-repo defense =="
# A subdirectory of a real repo must be normalized to the repo root and
# still score the whole repository (not a silent empty 0-point run).
r=0; "$PY" "$ROOT/shitshan.py" "$FIX/clean/src" -o "$OUT/subdir" > /dev/null 2>&1 || r=$?
if [ "$r" -eq 0 ] && grep -q "21 个源码文件" "$OUT/subdir/shit-mountain-report.md"; then
  ok "subdirectory normalized to repo root (whole repo scored)"
else
  bad "subdirectory not normalized to repo root"
fi
# A repo with commits but zero trackable text files must be refused.
EMPTY="$(mktemp -d)"
git -C "$EMPTY" init -q -b main
git -C "$EMPTY" -c user.name=T -c user.email=t@t commit -q --allow-empty -m "init"
r=0; "$PY" "$ROOT/shitshan.py" "$EMPTY" -o "$OUT/empty-out" > /dev/null 2>&1 || r=$?
[ "$r" -ne 0 ] && ok "text-file-less repo rejected with non-zero exit" || bad "text-file-less repo accepted"
rm -rf "$EMPTY"

echo "== Unit: CJK-aware low-info & numeric-filename zombie parsing =="
ROOT="$ROOT" "$PY" - <<'PYEOF'
import os, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, os.environ["ROOT"])
import shitshan

# CJK-aware low-info (v0.1.1): Chinese subjects carry ~2x info per char,
# so the length floor is 6 for CJK vs 10 for ASCII.
assert shitshan.is_low_info("fix") is True
assert shitshan.is_low_info("wip draft") is True
assert shitshan.is_low_info("123") is True
assert shitshan.is_low_info("Add payment retry with exponential backoff") is False
assert shitshan.is_low_info("修复登录超时问题") is False   # 8 CJK chars, meaningful
assert shitshan.is_low_info("修一下") is True              # 3 CJK chars < 6-char floor
assert shitshan.is_low_info("适配搜索接口变更") is False   # real-world efinance subject

# Numeric-filename zombie parsing (v0.1.1): a bare %ct line used to be told
# apart from file lines by isdigit(), so a file named "123" was swallowed as
# a timestamp. With the T-prefixed format it must parse as a fresh file.
with tempfile.TemporaryDirectory() as d:
    def g(*a):
        subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    Path(d, "123").write_text("hello\n", encoding="utf-8")
    g("add", "-A")
    g("-c", "user.name=T", "-c", "user.email=t@t", "commit", "-qm", "init")
    zombies = shitshan.zombie_files(Path(d), {"123"}, time.time())
    assert "123" not in zombies, f"numeric filename misparsed as timestamp: {zombies}"
print("unit-ok")
PYEOF
if [ $? -eq 0 ]; then ok "unit: CJK low-info + numeric-filename zombie"; else bad "unit: CJK low-info + numeric-filename zombie"; fi

echo
echo "== Result: $PASS passed, $FAIL failed =="
[ "$FAIL" -eq 0 ]
