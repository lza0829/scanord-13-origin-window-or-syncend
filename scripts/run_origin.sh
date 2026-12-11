#!/bin/sh
# 坐标原点两听合取：
#   1) RTL 对拍：贴窗核 vs 贴同步尾核同跑，后肩样点一非零一零、窗起点零 vs 后移；
#   2) 账本验收：互斥、更宽/更窄前后贯通、翻面整表对调、邻签不串、双边冷启同口径。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

iverilog -g2012 -I rtl -o "$OUT/tb_origin_fork.vvp" $RTL tb/tb_origin_fork.v
vvp "$OUT/tb_origin_fork.vvp" | tee "$OUT/origin.log"
grep -q "ORIGIN_PASS" "$OUT/origin.log"
echo "ORIGIN_SUITE_PASS" | tee -a "$OUT/origin.log"

python3 -m harness.origin_policy --accept 2>&1 | tee "$OUT/origin_accept.log"
grep -q "ORIGIN_ACCEPT_PASS" "$OUT/origin_accept.log"
echo "ORIGIN_ACCEPT_SUITE_PASS" | tee -a "$OUT/origin_accept.log"
