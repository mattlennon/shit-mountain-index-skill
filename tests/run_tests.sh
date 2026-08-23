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
rm -rf "$OUT/notgit"
mkdir -p "$OUT/notgit"
"$PY" "$ROOT/shitshan.py" "$OUT/notgit" -o "$OUT/notgit-out" > /dev/null 2>&1
[ $? -ne 0 ] && ok "non-git directory rejected with non-zero exit" || bad "non-git directory accepted"

echo
echo "== Result: $PASS passed, $FAIL failed =="
[ "$FAIL" -eq 0 ]
