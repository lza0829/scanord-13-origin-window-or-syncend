# -*- coding: utf-8 -*-
"""合取闸与各观测页数据：波形 ∧ 中途 ∧ 肩宽 ∧ 综合 ∧ 双册 ∧ 并跑 ∧ 坐标。"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List

from harness import (
    batch_profiles,
    dual_slot,
    origin_policy,
    synth_parse,
    timing_table,
    wave_parse,
)

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"


def _run(script: str) -> tuple[bool, str]:
    path = ROOT / "scripts" / script
    RUNS.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["sh", str(path)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=240,
    )
    text = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    return proc.returncode == 0, text


def catalog_view() -> dict:
    rtl = sorted((ROOT / "rtl").glob("*.v"))
    hdr = sorted((ROOT / "rtl").glob("*.vh"))
    tb = sorted((ROOT / "tb").glob("*.v"))
    fix = timing_table.catalog_rows()
    return {
        "title": "时序总册",
        "summary": f"{len(rtl)} 个模块 · {len(tb)} 套激励 · {len(fix)} 份夹具",
        "lines": [f"{p.name}（器件）" for p in rtl]
        + [f"{p.name}（激励）" for p in tb]
        + [f"{r[0]}（夹具）" for r in fix[:8]],
        "table": {
            "headers": ["夹具", "说明", "行总", "场总", "有效拍"],
            "rows": fix,
        },
        "ok": len(rtl) >= 10 and len(tb) >= 5 and len(fix) >= 18,
    }


def run_simulation() -> dict:
    ok, log = _run("run_sim.sh")
    lines = [ln for ln in log.splitlines() if ln.strip()][-16:]
    return {
        "title": "行距刻度",
        "summary": "主激励与坐标激励均通过" if ok else "行距/坐标激励未通过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["主激励", "通过" if "TB_PASS" in log else "失败"],
                ["坐标激励", "通过" if "XY_PASS" in log else "失败"],
                ["标记", wave_parse.sim_banner()],
            ],
        },
        "ok": ok,
    }


def vline_view() -> dict:
    rows = timing_table.truth_rows_vline()
    mid_ok = "MID_PASS" in (RUNS / "mid.log").read_text(encoding="utf-8", errors="replace") if (RUNS / "mid.log").exists() else False
    return {
        "title": "场距刻度",
        "summary": "场向参数与中途清场激励对照",
        "lines": [
            "场同步、场肩与有效纵窗决定帧高。",
            f"中途清场激励：{wave_parse.mid_banner()}",
        ],
        "table": {"headers": ["项", "拍数"], "rows": rows},
        "ok": bool(rows) and mid_ok,
    }


def sync_view() -> dict:
    return {
        "title": "同步脉宽",
        "summary": "行/场同步默认低有效，极性可作分叉埋面",
        "lines": [
            f"主激励标记：{wave_parse.sim_banner()}",
            "同步脉宽必须落在消隐区内，不得吞掉有效窗。",
        ],
        "table": {
            "headers": ["项", "口径"],
            "rows": [
                ["行同步", "低有效默认"],
                ["场同步", "低有效默认"],
                ["极性钩子", "已接到成形模块"],
            ],
        },
        "ok": "TB_PASS" in wave_parse.sim_banner() or wave_parse.sim_banner() == "SIM_SUITE_PASS",
    }


def run_porch() -> dict:
    ok, log = _run("run_porch.sh")
    lines = [ln for ln in log.splitlines() if ln.strip()][-12:]
    return {
        "title": "消隐肩宽",
        "summary": "肩宽册可装载并读回" if ok else "肩宽装载未通过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["装载激励", "通过" if ok else "失败"],
                ["标记", wave_parse.porch_banner()],
            ],
        },
        "ok": ok,
    }


def window_view() -> dict:
    rows = timing_table.truth_rows_hline()
    xy = wave_parse.xy_banner()
    conv = origin_policy.current_convention()
    ledger = origin_policy.sample_ledger(origin_policy.WIDE, conv)
    other = origin_policy.SYNC if conv == origin_policy.WINDOW else origin_policy.WINDOW
    return {
        "title": "有效窗格",
        "summary": f"有效窗由行肩与场肩夹出；坐标原点贴{'窗' if conv == origin_policy.WINDOW else '同步尾'}起算",
        "lines": [
            f"坐标激励：{xy}",
            f"当前原点口径：{origin_policy.CONV_LABELS[conv]}",
            "窗外坐标必须归零，窗内横纵从零起算；驱零区之外横纵一齐归零，不做半套。"
            if conv == origin_policy.WINDOW
            else "同步尾沿为零点，有效窗起点随之后移；驱零区之外横纵一齐归零，不做半套。",
            f"宽后肩样本样点：后肩 {ledger['backporch_text']} · 窗起 {ledger['window_start_text']}。",
            f"切到{origin_policy.CONV_LABELS[other]}后两处读数整表对调。",
        ],
        "table": {"headers": ["行向项", "拍数"], "rows": rows},
        "origin_table": {
            "headers": ["锚点", "贴窗起算", "贴同步尾起算", "当前口径读数"],
            "rows": [
                [
                    "同步尾沿的后肩样点",
                    origin_policy.sample_ledger(origin_policy.WIDE, origin_policy.WINDOW)["backporch_text"],
                    origin_policy.sample_ledger(origin_policy.WIDE, origin_policy.SYNC)["backporch_text"],
                    ledger["backporch_text"],
                ],
                [
                    "有效窗第一拍",
                    origin_policy.sample_ledger(origin_policy.WIDE, origin_policy.WINDOW)["window_start_text"],
                    origin_policy.sample_ledger(origin_policy.WIDE, origin_policy.SYNC)["window_start_text"],
                    ledger["window_start_text"],
                ],
            ],
        },
        "ok": xy == "XY_PASS" and origin_policy.gate_ok(conv),
        "adopt_origin": conv,
        "adopt_origin_label": origin_policy.CONV_LABELS[conv],
        "origin_ledger": origin_policy.origin_view(conv)["origin_ledger"],
    }


def coords_view() -> dict:
    rows = wave_parse.scenario_rows()
    ok = all(r[2] == "过" for r in rows)
    conv = origin_policy.current_convention()
    origin_rows = origin_policy.sample_rows(conv)
    gate_ok = origin_policy.gate_ok(conv)
    rows = rows + [
        ["05", "原点样点互斥", "过" if origin_policy.mutual_exclusion()["ok"] else "未过"],
        ["06", "宽/更宽样点表对调", "过" if origin_policy.cross_sample_checks()["whole_table_swap"] else "未过"],
    ]
    return {
        "title": "坐标校尺",
        "summary": "多套激励对拍；样点表按选定原点如实呈现" if ok else "仍有激励未过",
        "lines": [
            "校尺覆盖主激励、坐标、中途清场、肩宽装载。",
            f"最近坐标标记：{wave_parse.xy_banner()}",
            f"当前原点口径：{origin_policy.CONV_LABELS[conv]}；样点表按此原点出账。",
        ],
        "table": {
            "headers": ["序号", "用例", "状态"],
            "rows": rows,
        },
        "origin_table": {
            "headers": ["夹具", "类别", "后肩样点", "有效窗起点", "驱零口径"],
            "rows": origin_rows,
        },
        "ok": ok and gate_ok,
        "adopt_origin": conv,
        "adopt_origin_label": origin_policy.CONV_LABELS[conv],
        "origin_ledger": origin_policy.origin_view(conv)["origin_ledger"],
    }


def run_mid() -> dict:
    ok, log = _run("run_mid.sh")
    lines = [ln for ln in log.splitlines() if ln.strip()][-10:]
    return {
        "title": "中途清场",
        "summary": "帧内清场脉冲可触发" if ok else "中途清场未通过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [["清场激励", "通过" if ok else "失败"]],
        },
        "ok": ok,
    }


def run_synth() -> dict:
    ok, log = _run("run_synth.sh")
    status = synth_parse.synth_status()
    latch_hit = synth_parse.latch_hit(log) if log else status["latch_hit"]
    ok = ok and (not latch_hit) and ("SYNTH_PASS" in log)
    lines = [ln for ln in log.splitlines() if ln.strip()][-12:] or status["lines"]
    return {
        "title": "综合净室",
        "summary": "未发现锁存器痕迹" if ok else "综合净室未通过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["综合脚本", "通过" if ok else "失败"],
                ["锁存器痕迹", "有" if latch_hit else "无"],
            ],
        },
        "ok": ok,
    }


def origin_gate_status() -> dict:
    """通关判定所需的原点片段：当前原点 + 校尺样点表 + 窗格叙述 + 总页门禁行。"""
    return origin_policy.origin_gate_status()


def guide_view() -> dict:
    return {
        "title": "使用须知",
        "summary": "通关总页与行场、综合、邻签须同时可核对",
        "lines": [
            "本仓是扫描线时序发生器，不是同步队列，也不是温度格网。",
            "页面只展示摘要、条目和表格，不展示原始结构包。",
            "合取要求：波形、中途、肩宽、坐标、综合、双册、邻签禁串、并跑、坐标原点同时过。",
            "坐标原点两听：贴窗起算与贴同步尾起算互斥；翻面后宽/更宽样点表整表对调，冷启仍认同一原点。",
            "不要做成游戏渲染器或 Canvas 画布。",
        ],
        "table": {
            "headers": ["只做一半", "后果"],
            "rows": [
                ["只仿真", "可能漏掉锁存器"],
                ["只综合", "可能漏掉坐标对拍"],
                ["不看双册/邻签", "听甲听乙与禁串无法核"],
            ],
        },
        "ok": True,
    }


def run_neighbor() -> dict:
    ok, log = _run("run_neighbor.sh")
    hooks_ok, hooks_log = _run("run_hooks.sh")
    conv = origin_policy.current_convention()
    nb = origin_policy.neighbor_checks()
    rec_a = nb["record_a"]
    rec_b = nb["record_b"]
    lines = [ln for ln in (log + "\n" + hooks_log).splitlines() if ln.strip()][-12:]
    lines = lines + [
        f"左侧原点样点记录：{rec_a or '（缺失）'}",
        f"右侧原点样点记录：{rec_b or '（缺失）'}",
        "两侧记录各自成串，绝不允许写成同一串。",
    ]
    return {
        "title": "邻签禁串",
        "summary": "双线程邻签与双核激励均过，左右原点样点各自成串"
        if (ok and hooks_ok and nb["ok"])
        else "邻签或双核激励未过，或左右原点样点被串写",
        "lines": lines,
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["双线程邻签", "通过" if ok else "失败"],
                ["双核激励", "通过" if hooks_ok else "失败"],
                ["左侧原点样点", rec_a or "缺失"],
                ["右侧原点样点", rec_b or "缺失"],
                ["左右不同串", "是" if nb["ok"] else "否"],
            ],
        },
        "ok": ok and hooks_ok and nb["ok"],
        "adopt_origin": conv,
        "adopt_origin_label": origin_policy.CONV_LABELS[conv],
    }


def run_suite() -> dict:
    sim = run_simulation()
    mid = run_mid()
    porch = run_porch()
    syn = run_synth()
    dual = dual_slot.dual_view()
    neighbor = run_neighbor()
    batch = batch_profiles.batch_view()
    coords = coords_view()
    conv = origin_policy.current_convention()
    origin_ok = origin_policy.gate_ok(conv)
    parts: List[str] = [
        f"行距/坐标：{'过' if sim['ok'] else '否'}",
        f"中途清场：{'过' if mid['ok'] else '否'}",
        f"消隐肩宽：{'过' if porch['ok'] else '否'}",
        f"综合净室：{'过' if syn['ok'] else '否'}",
        f"双册对读：{'过' if dual['ok'] else '否'}",
        f"邻签禁串：{'过' if neighbor['ok'] else '否'}",
        f"并跑时序：{'过' if batch['ok'] else '否'}",
        f"坐标校尺：{'过' if coords['ok'] else '否'}",
        origin_policy.suite_part(conv),
    ]
    ok = all(
        [
            sim["ok"],
            mid["ok"],
            porch["ok"],
            syn["ok"],
            dual["ok"],
            neighbor["ok"],
            batch["ok"],
            coords["ok"],
            origin_ok,
        ]
    )
    report = (
        "通关总页\n"
        + "\n".join(parts)
        + "\n"
        + "\n".join(origin_policy.suite_report_block(conv))
        + ("\n总评：通过" if ok else "\n总评：未通过")
    )
    (RUNS / "conj.txt").write_text("CONJ_PASS\n" if ok else "CONJ_FAIL\n", encoding="utf-8")
    return {
        "title": "通关总页",
        "summary": "全部通过" if ok else "未全部通过",
        "lines": parts,
        "report": report,
        "table": {
            "headers": ["门禁", "结果"],
            "rows": [[a.split("：")[0], a.split("：")[1]] for a in parts],
        },
        "ok": ok,
    }
