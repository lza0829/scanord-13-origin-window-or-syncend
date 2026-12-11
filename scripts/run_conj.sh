#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

sh scripts/run_sim.sh
sh scripts/run_mid.sh
sh scripts/run_porch.sh
sh scripts/run_synth.sh
sh scripts/run_dual.sh
sh scripts/run_batch.sh
sh scripts/run_origin.sh
python3 -c "from harness import suite; raise SystemExit(0 if suite.run_suite()['ok'] else 1)"

grep -q "SIM_SUITE_PASS" "$OUT/sim.log"
grep -q "XY_PASS" "$OUT/xy.log"
grep -q "MID_PASS" "$OUT/mid.log"
grep -q "PORCH_PASS" "$OUT/porch.log"
grep -q "SYNTH_PASS" "$OUT/synth.log"
grep -q "DUAL_PASS" "$OUT/dual.log"
grep -q "BATCH_PASS" "$OUT/batch.log"
grep -q "ORIGIN_SUITE_PASS" "$OUT/origin.log"
grep -q "ORIGIN_ACCEPT_PASS" "$OUT/origin_accept.log"

echo "ALL_CONJ_PASS"
