#!/usr/bin/env bash
# Builds three fixture repositories under tests/fixtures/:
#   clean   - should anchor at 0-19 (名门正派)
#   extreme - should anchor at 80-100 (东方不败), hitting all 8 metrics at full marks
#   mixed   - should land in the mid range
# Git Bash compatible: commits use -c user.name/-c user.email and faked
# GIT_AUTHOR_DATE/GIT_COMMITTER_DATE (ancestral code needs >3y, zombies >1y).
set -euo pipefail
cd "$(dirname "$0")"
FIX="$(pwd)/fixtures"

mk() { # fresh git repo at $1
  rm -rf "$1"
  mkdir -p "$1"
  git -C "$1" init -q -b main
}

commit() { # commit <repo> <date> <msg>
  local repo="$1" date="$2" msg="$3"
  git -C "$repo" add -A
  GIT_AUTHOR_DATE="$date" GIT_COMMITTER_DATE="$date" \
    git -C "$repo" -c user.name=Fixture -c user.email=fixture@example.com \
    commit -q --allow-empty -m "$msg"
}

# ---------------------------------------------------------------- clean ----
CLEAN="$FIX/clean"
mk "$CLEAN"
mkdir -p "$CLEAN/src" "$CLEAN/tests"
for i in $(seq 1 15); do
  f="$CLEAN/src/module_$i.py"
  : > "$f"
  for j in $(seq 1 40); do
    echo "def helper_${i}_${j}(x): return x + $((i * 1000 + j))  # unique ${i}.${j}" >> "$f"
  done
  commit "$CLEAN" "2026-08-01T10:00:00" "Add module $i with helper functions"
done
for i in $(seq 1 6); do
  f="$CLEAN/tests/test_module_$i.py"
  : > "$f"
  for j in $(seq 1 50); do
    echo "def test_case_${i}_${j}(): assert helper_${i}_${j}(1) >= 0  # case ${i}.${j}" >> "$f"
  done
  commit "$CLEAN" "2026-08-05T10:00:00" "Add tests for module $i covering helpers"
done
for i in 1 2 3 4; do
  echo "def extra_helper_${i}(x): return x * $i  # follow-up $i" >> "$CLEAN/src/module_$i.py"
  commit "$CLEAN" "2026-08-10T10:00:00" "Add extra helper $i for follow-up work"
done
echo "clean:   21 files, 25 commits, all recent, tests 300/600 lines"

# -------------------------------------------------------------- extreme ----
EX="$FIX/extreme"
mk "$EX"
OLD_MSGS=("fix" "update" "wip" "123" "a" "x" "tmp" "bug")
# 8 monolith files (~630 lines each), committed in 2020, never touched again:
# monolith 8/12, ancestral ~97%, zombie 8/12, 8 bomb commits, garbage messages.
for i in $(seq 1 8); do
  f="$EX/core_$i.py"
  : > "$f"
  for j in $(seq 1 90); do
    cat >> "$f" <<'EOF'
def legacy_handler(payload):
    result = payload.get('value')
    if result is None:
        result = 0
    result = result * 2 + 1
    return result
EOF
    echo "# TODO: fix this someday" >> "$f"
  done
  commit "$EX" "2020-03-0${i}T10:00:00" "${OLD_MSGS[$((i - 1))]}"
done
NEW_MSGS=("fix" "update" "wip" "123" "111" "222" "aa" "bb" "cc" "dd"
  "Refactor config loader for clarity" "Handle empty input edge case"
  "Add retry logic for network calls" "Extract constants into settings module"
  "Improve logging around startup" "Rename variables for readability")
for i in $(seq 1 4); do
  f="$EX/util_$i.py"
  : > "$f"
  for j in $(seq 1 40); do
    echo "def util_${i}_${j}(x): return x - $((i * 100 + j))  # fresh ${i}.${j}" >> "$f"
  done
  commit "$EX" "2026-08-0${i}T10:00:00" "${NEW_MSGS[$((i - 1))]}"
done
for i in $(seq 5 16); do
  k=$(( (i - 5) % 4 + 1 ))
  echo "def extra_${i}(x): return x + $i  # extra $i" >> "$EX/util_$k.py"
  commit "$EX" "2026-08-10T10:00:00" "${NEW_MSGS[$((i - 1))]}"
done
echo "extreme: 12 files, 24 commits, no tests, 720 TODOs, heavy duplication"

# ---------------------------------------------------------------- mixed ----
MIX="$FIX/mixed"
mk "$MIX"
mkdir -p "$MIX/tests"
# 2 old files (2020): ancestral + zombie (2/16 files, 400/~2300 lines).
for i in 1 2; do
  f="$MIX/old_$i.py"
  : > "$f"
  for j in $(seq 1 200); do
    echo "def old_${i}_${j}(x): return x - $((i * 10000 + j))  # old ${i}.${j}" >> "$f"
  done
  commit "$MIX" "2020-06-0${i}T10:00:00" "Add legacy module $i for reporting"
done
# 2 recent monolith files (600 lines each): 2/16 monolith, 2/24 bomb commits.
for i in 1 2; do
  f="$MIX/big_$i.py"
  : > "$f"
  for j in $(seq 1 596); do
    echo "def big_${i}_${j}(x): return x + $((i * 100000 + j))  # big ${i}.${j}" >> "$f"
  done
  echo "# TODO: split this file" >> "$f"
  echo "# TODO: add logging" >> "$f"
  commit "$MIX" "2026-07-0${i}T10:00:00" "Add big module $i for data processing"
done
# 8 normal recent files; files 1-5 carry the same 8-line block x5 (duplication).
for i in $(seq 1 8); do
  f="$MIX/mod_$i.py"
  : > "$f"
  if [ "$i" -le 5 ]; then
    for j in 1 2 3 4 5; do
      cat >> "$f" <<'EOF'
def process_record(rec):
    total = rec.get('amount', 0)
    if total < 0:
        raise ValueError('negative')
    tax = total * 0.13
    fee = total * 0.02
    net = total - tax - fee
    return round(net, 2)
EOF
    done
    echo "# TODO: deduplicate this block" >> "$f"
  else
    for j in $(seq 1 37); do
      echo "def mod_${i}_${j}(x): return x * $((i * 1000 + j))  # mod ${i}.${j}" >> "$f"
    done
    echo "# TODO: refactor this module" >> "$f"
    echo "# TODO: add error handling" >> "$f"
    echo "# TODO: write docstrings" >> "$f"
  fi
  commit "$MIX" "2026-07-1${i}T10:00:00" "Add module $i for business logic"
done
# 4 test files x100 lines: test ratio ~20%.
for i in $(seq 1 4); do
  f="$MIX/tests/test_mod_$i.py"
  : > "$f"
  for j in $(seq 1 100); do
    echo "def test_${i}_${j}(): assert process_${i}_${j}(2) is not None  # t ${i}.${j}" >> "$f"
  done
  commit "$MIX" "2026-07-2${i}T10:00:00" "Add tests for module $i behavior"
done
# 8 follow-up commits with garbage messages: 8/24 low-info.
MSGS=("fix" "update" "wip" "123" "aaa" "bbb" "ccc" "ddd")
for i in $(seq 1 8); do
  k=$(( (i - 1) % 8 + 1 ))
  echo "def tweak_${i}(x): return x + $i  # tweak $i" >> "$MIX/mod_$k.py"
  commit "$MIX" "2026-08-0${i}T10:00:00" "${MSGS[$((i - 1))]}"
done
echo "mixed:   16 files, 24 commits, mid-range on every metric"

echo "Fixtures ready under $FIX"
