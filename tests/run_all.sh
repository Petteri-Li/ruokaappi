#!/usr/bin/env bash
# Ajaa kaikki testit. Vaatii: pip install playwright && playwright install chromium
# Käyttö repon juuresta: bash tests/run_all.sh
set -u
cd "$(dirname "$0")/.."
python3 -m http.server 8765 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT
sleep 1
fail=0
for t in tests/test_*.py; do
  echo "=== $t"
  if [ "$t" = "tests/test_sync.py" ]; then out=$(GAP=0.6 python3 "$t" 2>&1); else out=$(python3 "$t" 2>&1); fi
  echo "$out" | grep -E "FAIL|ALL PASS|SOME FAIL|Traceback|Error" | head -8
  echo "$out" | grep -qE "FAIL|Traceback" && fail=1
done
[ $fail -eq 0 ] && echo "KAIKKI OK" || { echo "VIRHEITÄ"; exit 1; }
