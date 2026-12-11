# -*- coding: utf-8 -*-
"""坐标原点两听（贴窗起算 / 贴同步尾起算）的单一事实来源。

对应任务 scanord-13-origin-window-or-syncend 与政策桩
``policies/coord_origin_porch``（贴后肩尾=贴窗起算）/
``policies/coord_origin_sync``（贴同步尾起算）。

同一份宽后肩样本上，两种口径的样点读数互斥不同：

=============  ==================  ==================
样点            贴窗起算             贴同步尾起算
=============  ==================  ==================
后肩样点        非零 (+h_back,+v_back)  (0, 0)
有效窗起点      (0, 0)              非零 (+h_back,+v_back)
=============  ==================  ==================

窗外驱零按所选原点口径统一贯彻：可读区固定为「后肩角域 ∪ 有效窗」，
区外横纵一齐归零；绝不允许半套按窗口起点、半套按同步尾沿。宽后肩与
更宽后肩两组样本在切到对面口径后样点表整表对调；更窄后肩样本同样走
这条口径（前后贯通）。邻签左右两槽的原点样点记录必须各自成串、不得
写成同一串，也不得串改。

口径持久化在 ``data/runs/origin.state``，每次读取都落盘校验；新进程 /
API / 通关总页冷启动后仍认同一坐标原点。本模块只用标准库，可被 shell
脚本、FastAPI 与验收脚本共同调用。
"""

from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

# 允许直接 `python3 harness/origin_policy.py` 运行：把仓库根放上 sys.path。
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from harness import timing_table  # noqa: E402

ROOT = _ROOT
FIX = ROOT / "data" / "fixtures"
RUNS = ROOT / "data" / "runs"

SAMPLE_CSV = FIX / "origin_samples.csv"
STATE_PATH = RUNS / "origin.state"
MIRROR_PATH = RUNS / "origin.txt"
LOG_MARKER_PASS = "ORIGIN_ACCEPT_PASS"
LOG_MARKER_FAIL = "ORIGIN_ACCEPT_FAIL"
CONV_ENV = "SCANORD_ORIGIN_CONVENTION"

WINDOW = "window"   # 贴窗起算 · 坐标零点贴后肩尾
SYNC = "sync"       # 贴同步尾起算
CONVENTIONS: tuple[str, ...] = (WINDOW, SYNC)

CONV_LABELS: dict[str, str] = {
    WINDOW: "贴窗起算（coord_origin_porch）",
    SYNC: "贴同步尾起算（coord_origin_sync）",
}
CONV_POLICY: dict[str, str] = {
    WINDOW: "coord_origin_porch",
    SYNC: "coord_origin_sync",
}

# 外部调用方可能用各种写法指定口径，统一归一到 window / sync。
CONV_ALIASES: dict[str, str] = {
    "window": WINDOW,
    "win": WINDOW,
    "w": WINDOW,
    "porch": WINDOW,
    "porch-start": WINDOW,
    "window-start": WINDOW,
    "coord_origin_porch": WINDOW,
    "贴窗": WINDOW,
    "贴窗起算": WINDOW,
    "贴后肩尾": WINDOW,
    "贴窗起点": WINDOW,
    "sync": SYNC,
    "sync-end": SYNC,
    "syncend": SYNC,
    "s": SYNC,
    "trailing": SYNC,
    "coord_origin_sync": SYNC,
    "贴同步尾": SYNC,
    "贴同步尾起算": SYNC,
    "贴同步沿": SYNC,
}

KIND_WIDE = "wide"
KIND_WIDER = "wider"
KIND_NARROW = "narrow"
KIND_NEIGHBOR = "neighbor"

WIDE = "wide_porch"
WIDER = "origin_wider_porch"
NARROW = "origin_narrow_porch"
PORCH_SAMPLES: tuple[str, ...] = (WIDE, WIDER, NARROW)
SWAP_SAMPLES: tuple[str, ...] = (WIDE, WIDER)

SLOT_A = "slot_a_baseline"
SLOT_B = "slot_b_neighbor"
NEIGHBOR_SAMPLES: tuple[str, ...] = (SLOT_A, SLOT_B)


class ConventionError(ValueError):
    """未知原点口径。"""


# ------------------------------------------------------------ convention ----

def normalize_convention(value: str | None) -> str:
    if value is None:
        raise ConventionError("原点口径不能为空")
    key = str(value).strip().lower()
    key = key.replace(" ", "").replace("_", "-")
    for alias, canon in CONV_ALIASES.items():
        alias_key = alias.replace(" ", "").replace("_", "-")
        if key == alias_key:
            return canon
    raw = str(value).strip()
    if raw in CONV_ALIASES:
        return CONV_ALIASES[raw]
    raise ConventionError(f"未知原点口径：{value!r}（只接受 window / sync）")


def _load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        data: dict[str, str] = {}
        for line in STATE_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            data[key.strip()] = val.strip()
        raw = data.get("convention") or data.get("origin") or data.get("adopt_origin")
        try:
            return {"convention": normalize_convention(raw), "valid": True, "source": "state"}
        except ConventionError:
            pass
    if MIRROR_PATH.exists():
        match = re.search(r"ORIGIN\s*=\s*([A-Za-z_-]+)", MIRROR_PATH.read_text(encoding="utf-8"))
        if match:
            try:
                return {
                    "convention": normalize_convention(match.group(1)),
                    "valid": True,
                    "source": "mirror",
                }
            except ConventionError:
                pass
    return {"convention": WINDOW, "valid": False, "source": "default"}


def read_state() -> dict[str, Any]:
    """读取持久化口径；状态文件每次调用都重读（冷启安全）。"""
    return _load_state()


def current_convention() -> str:
    """当前口径：显式环境变量优先，其次持久化状态，最后缺省贴窗。"""
    env = os.environ.get(CONV_ENV, "").strip()
    if env:
        try:
            return normalize_convention(env)
        except ConventionError:
            pass
    return _load_state()["convention"]


def convention_label(conv: str | None = None) -> str:
    conv = conv or current_convention()
    return CONV_LABELS[conv]


def set_convention(value: str, *, reason: str = "set") -> str:
    """持久化口径（原子替换），并写一份便于外部 grep 的镜像标记。"""
    canon = normalize_convention(value)
    RUNS.mkdir(parents=True, exist_ok=True)
    content = (
        "# scanord 坐标原点口径：坐标校尺 / 有效窗格 / 通关总页同认此原点\n"
        f"convention={canon}\n"
        f"adopt_origin={canon}\n"
        f"label={CONV_LABELS[canon]}\n"
        f"policy={CONV_POLICY[canon]}\n"
        f"reason={reason}\n"
    )
    tmp = STATE_PATH.with_name(STATE_PATH.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, STATE_PATH)
    MIRROR_PATH.write_text(f"ORIGIN={canon}\n", encoding="utf-8")
    return canon


# -------------------------------------------------------------- geometry ----

def _int(book: dict[str, str], key: str, default: int = 0) -> int:
    try:
        return int(str(book.get(key, default)).strip())
    except (TypeError, ValueError):
        return default


def geometry(name: str) -> dict[str, int]:
    book = timing_table.read_book(name)
    g = {
        "h_sync": _int(book, "h_sync"),
        "h_back": _int(book, "h_back"),
        "h_active": _int(book, "h_active"),
        "h_front": _int(book, "h_front"),
        "v_sync": _int(book, "v_sync"),
        "v_back": _int(book, "v_back"),
        "v_active": _int(book, "v_active"),
        "v_front": _int(book, "v_front"),
    }
    g["h0"] = g["h_sync"] + g["h_back"]
    g["v0"] = g["v_sync"] + g["v_back"]
    g["h_total"] = g["h_sync"] + g["h_back"] + g["h_active"] + g["h_front"]
    g["v_total"] = g["v_sync"] + g["v_back"] + g["v_active"] + g["v_front"]
    g["active_pixels"] = g["h_active"] * g["v_active"]
    return g


def _model(g: dict[str, int], conv: str, h: int, v: int) -> tuple[int, int]:
    """逐拍参考模型，等价于 rtl/origin_pick.v 的组合裁决。"""
    hs, vs, h0, v0 = g["h_sync"], g["v_sync"], g["h0"], g["v0"]
    in_active = (h0 <= h < h0 + g["h_active"]) and (v0 <= v < v0 + g["v_active"])
    in_corner = (hs <= h < h0) and (vs <= v < v0)
    if conv == WINDOW:
        if in_active:
            return (h - h0, v - v0)
        if in_corner:
            return (h0 - h, v0 - v)
        return (0, 0)
    if in_active or in_corner:
        return (h - hs, v - vs)
    return (0, 0)


def _fmt(pt: tuple[int, int]) -> str:
    return f"({pt[0]}, {pt[1]})"


def _reading(cell: str) -> str:
    """从样点表的展示单元（「后肩样点 (3, 2)」）取出读数文本。"""
    text = str(cell)
    if " " in text:
        text = text.split(" ", 1)[1]
    return text.strip()


def _load_manifest() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    lines = [
        ln for ln in SAMPLE_CSV.read_text(encoding="utf-8-sig").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    for row in csv.DictReader(lines):
        scenario = (row.get("scenario") or "").strip()
        kind = (row.get("kind") or "").strip()
        if scenario:
            rows.append({"scenario": scenario, "kind": kind})
    return rows


def _kind_of(name: str) -> str:
    for item in _load_manifest():
        if item["scenario"] == name:
            return item["kind"]
    return ""


def sample_ledger(name: str, conv: str | None = None) -> dict[str, Any]:
    """一个夹具在指定口径下的两处锚点读数（后肩样点 / 有效窗起点）。"""
    conv = conv or current_convention()
    g = geometry(name)
    back = _model(g, conv, g["h_sync"], g["v_sync"])
    start = _model(g, conv, g["h0"], g["v0"])
    book = timing_table.read_book(name)
    return {
        "name": name,
        "title": book.get("title", name),
        "kind": _kind_of(name),
        "convention": conv,
        "geometry": g,
        "backporch": back,
        "window_start": start,
        "backporch_text": _fmt(back),
        "window_start_text": _fmt(start),
        "mutually_different": back != start and (back == (0, 0)) != (start == (0, 0)),
    }


def sample_rows(conv: str | None = None) -> list[list[str]]:
    """样点表：按选定原点如实呈现三组后肩样本的两处锚点读数。"""
    conv = conv or current_convention()
    rows: list[list[str]] = []
    for name in PORCH_SAMPLES:
        led = sample_ledger(name, conv)
        kind_cn = {
            KIND_WIDE: "宽后肩",
            KIND_WIDER: "更宽后肩",
            KIND_NARROW: "更窄后肩",
        }.get(led["kind"], led["kind"] or "后肩样本")
        g = led["geometry"]
        rows.append(
            [
                name,
                kind_cn,
                f"后肩样点 {led['backporch_text']}",
                f"有效窗起点 {led['window_start_text']}",
                f"驱零区外横纵同零（后肩宽 {g['h_back']}×{g['v_back']}）",
            ]
        )
    return rows


def neighbor_rows(conv: str | None = None) -> list[list[str]]:
    """邻签两槽的原点样点记录：左右各成一串，绝不相同。"""
    conv = conv or current_convention()
    rows: list[list[str]] = []
    for name in NEIGHBOR_SAMPLES:
        led = sample_ledger(name, conv)
        g = led["geometry"]
        tag = "槽甲" if name == SLOT_A else "槽乙"
        record = (
            f"{tag}/{name}｜{CONV_LABELS[conv]}｜"
            f"行有效{g['h_active']}×场有效{g['v_active']}｜"
            f"后肩{_fmt((g['h_back'], g['v_back']))}｜"
            f"窗起{led['window_start_text']}"
        )
        rows.append([tag, name, record])
    return rows


def neighbor_record(name: str, conv: str | None = None) -> str:
    conv = conv or current_convention()
    for row in neighbor_rows(conv):
        if row[1] == name:
            return row[2]
    return ""


# -------------------------------------------------------------- checks ----

def _check_full_frame(name: str, conv: str) -> list[str]:
    """整帧逐拍核对驱零规则：可读区之外横纵一齐归零，不出现半套。"""
    g = geometry(name)
    problems: list[str] = []
    for v in range(g["v_total"]):
        for h in range(g["h_total"]):
            x, y = _model(g, conv, h, v)
            hs, vs, h0, v0 = g["h_sync"], g["v_sync"], g["h0"], g["v0"]
            in_active = (h0 <= h < h0 + g["h_active"]) and (v0 <= v < v0 + g["v_active"])
            in_corner = (hs <= h < h0) and (vs <= v < v0)
            if in_active:
                expect = (h - h0, v - v0) if conv == WINDOW else (h - hs, v - vs)
                if (x, y) != expect:
                    problems.append(f"{name}/{conv} 窗内 ({h},{v}) 读数 {x},{y} 期望 {expect}")
            elif in_corner:
                expect = (h0 - h, v0 - v) if conv == WINDOW else (h - hs, v - vs)
                if (x, y) != expect:
                    problems.append(f"{name}/{conv} 后肩 ({h},{v}) 读数 {x},{y} 期望 {expect}")
            else:
                if (x, y) != (0, 0):
                    problems.append(f"{name}/{conv} 消隐 ({h},{v}) 未驱零 ({x},{y})")
    return problems


def mutual_exclusion() -> dict[str, Any]:
    """同一宽后肩样本上，两口径的后肩零性与窗起横坐标必须互斥不同。"""
    problems: list[str] = []
    rows: list[list[str]] = []
    for name in PORCH_SAMPLES:
        w = sample_ledger(name, WINDOW)
        s = sample_ledger(name, SYNC)
        zero_w = w["backporch"] == (0, 0)
        zero_s = s["backporch"] == (0, 0)
        x_w = w["window_start"][0]
        x_s = s["window_start"][0]
        if zero_w == zero_s:
            problems.append(f"{name} 两口径后肩样点零性未互斥")
        if x_w == x_s:
            problems.append(f"{name} 两口径有效窗起点横坐标相同")
        if w["backporch"] != s["window_start"]:
            problems.append(f"{name} 贴窗后肩读数未对调为贴尾窗起读数")
        if w["window_start"] != s["backporch"]:
            problems.append(f"{name} 贴窗窗起读数未对调为贴尾后肩读数")
        rows.append(
            [
                name,
                f"后肩 {w['backporch_text']} / {s['backporch_text']}",
                f"窗起 {w['window_start_text']} / {s['window_start_text']}",
                "互斥" if zero_w != zero_s and x_w != x_s else "未互斥",
            ]
        )
    return {"ok": not problems, "problems": problems, "rows": rows}


def cross_sample_checks() -> dict[str, Any]:
    """更宽 / 更窄样本前后贯通，翻面后宽本与更宽样本整表对调。"""
    problems: list[str] = []
    g_wide = geometry(WIDE)
    g_wider = geometry(WIDER)
    g_narrow = geometry(NARROW)

    # 更宽后肩：后肩更宽，读数更大；更窄后肩同样跟同一口径。
    if not (g_wide["h_back"] < g_wider["h_back"]):
        problems.append("更宽后肩样本的 h_back 未大于宽后肩样本")
    if not (g_narrow["h_back"] < g_wide["h_back"]):
        problems.append("更窄后肩样本的 h_back 未小于宽后肩样本")

    for name in PORCH_SAMPLES:
        g = geometry(name)
        w = sample_ledger(name, WINDOW)
        s = sample_ledger(name, SYNC)
        if w["backporch"] != (g["h_back"], g["v_back"]):
            problems.append(f"{name} 贴窗后肩读数未等于后肩宽")
        if s["window_start"] != (g["h_back"], g["v_back"]):
            problems.append(f"{name} 贴尾窗起读数未等于后肩宽")
        if w["window_start"] != (0, 0) or s["backporch"] != (0, 0):
            problems.append(f"{name} 另一锚点未落零")

    # 两组样本的整表对调：口径翻面 = 两处锚点列整列交换。
    def _cols(conv: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
        led = [sample_ledger(n, conv) for n in SWAP_SAMPLES]
        return ([r["backporch"] for r in led], [r["window_start"] for r in led])

    back_w, start_w = _cols(WINDOW)
    back_s, start_s = _cols(SYNC)
    whole_swap = back_w == start_s and start_w == back_s
    if not whole_swap:
        problems.append(f"翻面后宽/更宽样本样点表未整表对调：{back_w},{start_w} ↔ {back_s},{start_s}")

    per_sample_swap = all(
        [sample_ledger(n, WINDOW)["backporch"], sample_ledger(n, WINDOW)["window_start"]]
        == [sample_ledger(n, SYNC)["window_start"], sample_ledger(n, SYNC)["backporch"]]
        for n in SWAP_SAMPLES
    )
    if not per_sample_swap:
        problems.append("单样本两锚点读数未逐行对调")

    # 整帧驱零规则：三种后肩样本、两种口径都不得半套。
    for name in PORCH_SAMPLES:
        for conv in CONVENTIONS:
            problems.extend(_check_full_frame(name, conv))

    return {
        "ok": not problems,
        "problems": problems,
        "whole_table_swap": whole_swap,
        "per_sample_swap": per_sample_swap,
        "back_w": back_w,
        "start_w": start_w,
        "back_s": back_s,
        "start_s": start_s,
    }


def neighbor_checks() -> dict[str, Any]:
    """邻签左右两槽的原点样点记录各自成串，且坐标读数未被串改。"""
    problems: list[str] = []
    rec_a = neighbor_record(SLOT_A)
    rec_b = neighbor_record(SLOT_B)
    ga = geometry(SLOT_A)
    gb = geometry(SLOT_B)
    if not rec_a or not rec_b:
        problems.append("邻签原点样点记录缺失")
    if rec_a == rec_b:
        problems.append("邻签左右两侧原点样点记录被写成同一串")
    if f"行有效{ga['h_active']}×场有效{ga['v_active']}" not in rec_a:
        problems.append("槽甲记录未引用自身几何")
    if f"行有效{gb['h_active']}×场有效{gb['v_active']}" not in rec_b:
        problems.append("槽乙记录未引用自身几何")
    if f"行有效{gb['h_active']}×场有效{gb['v_active']}" in rec_a:
        problems.append("槽甲记录出现槽乙几何（串写）")
    if f"行有效{ga['h_active']}×场有效{ga['v_active']}" in rec_b:
        problems.append("槽乙记录出现槽甲几何（串写）")
    if ga["active_pixels"] == gb["active_pixels"]:
        problems.append("邻签两槽有效拍相同，无法区分")
    return {"ok": not problems, "problems": problems, "record_a": rec_a, "record_b": rec_b}


def gate_ok(conv: str | None = None) -> bool:
    """合取总闸使用的原点闸：状态合法 + 互斥 + 贯通 + 邻签不串。"""
    conv = conv or current_convention()
    if conv not in CONVENTIONS:
        return False
    me = mutual_exclusion()
    cs = cross_sample_checks()
    nb = neighbor_checks()
    return bool(me["ok"] and cs["ok"] and nb["ok"])


# ----------------------------------------------------------------- view ----

def origin_view(conv: str | None = None) -> dict[str, Any]:
    conv = conv or current_convention()
    me = mutual_exclusion()
    cs = cross_sample_checks()
    nb = neighbor_checks()
    ok = bool(me["ok"] and cs["ok"] and nb["ok"])
    rows: list[list[str]] = []
    for name in PORCH_SAMPLES:
        led = sample_ledger(name, conv)
        kind_cn = {
            KIND_WIDE: "宽后肩",
            KIND_WIDER: "更宽后肩",
            KIND_NARROW: "更窄后肩",
        }.get(led["kind"], led["kind"])
        rows.append(
            [
                name,
                kind_cn,
                led["backporch_text"],
                led["window_start_text"],
                "过" if led["mutually_different"] else "未过",
            ]
        )
    for row in neighbor_rows(conv):
        rows.append([row[1], "邻签旁路", "—", "—", row[2]])
    return {
        "title": "坐标原点",
        "summary": (
            f"当前口径：{CONV_LABELS[conv]}；后肩样点与有效窗起点两锚点互斥，"
            f"翻面整表对调{'通过' if cs['whole_table_swap'] else '未过'}"
            if ok else "坐标原点两听核对存在违规"
        ),
        "lines": [
            f"原点口径：{CONV_LABELS[conv]}（环境变量 {CONV_ENV} 可对调，冷启缺省贴窗）。",
            "贴窗起算：有效窗第一拍为 (0,0)；同步尾沿落到后肩内的样点必为非零。",
            "贴同步尾起算：同步尾沿为 (0,0)；有效窗起点样点随之后移一个后肩宽。",
            "窗外驱零按同一原点统一贯彻：可读区之外横纵一齐归零，不做半套。",
            "宽后肩与更宽后肩两组样本：翻面后样点表整表对调；更窄后肩同样贯通。",
            "邻签左右两槽的原点样点记录各自成串，不得写成同一串。",
            *(f"核对问题：{p}" for p in me["problems"] + cs["problems"] + nb["problems"]),
        ],
        "table": {
            "headers": ["夹具", "类别", "后肩样点", "有效窗起点", "判定"],
            "rows": rows,
        },
        "ok": ok,
        "adopt_origin": conv,
        "adopt_origin_label": CONV_LABELS[conv],
        "origin_ledger": {
            "convention": conv,
            "samples": [sample_ledger(n, conv) for n in PORCH_SAMPLES],
            "neighbors": neighbor_rows(conv),
        },
        "gate": {"mutual": me, "cross": cs, "neighbor": nb},
    }


def set_convention_view(value: str) -> dict[str, Any]:
    conv = set_convention(value, reason="api-set")
    view = origin_view(conv)
    view["lines"] = [f"已切换原点口径为 {conv}（{CONV_LABELS[conv]}）并持久化。", *view["lines"]]
    return view


def suite_part(conv: str | None = None) -> str:
    """通关总页门禁行（单全角冒号，便于既有表格拆分）。"""
    conv = conv or current_convention()
    return f"坐标原点/{conv}：{'过' if gate_ok(conv) else '否'}"


def suite_report_block(conv: str | None = None) -> list[str]:
    conv = conv or current_convention()
    cs = cross_sample_checks()
    return [
        f"坐标原点：{conv}（{CONV_LABELS[conv]}；政策桩 {CONV_POLICY[conv]}）——校尺/窗格/总页同原点",
        "后肩样点与有效窗起点两锚点互斥：贴窗=非零/零，贴尾=零/非零",
        "翻面整表对调：" + ("过" if cs["whole_table_swap"] else "否")
        + "；更窄后肩贯通：" + ("过" if cs["ok"] else "否"),
    ]


def origin_gate_status() -> dict[str, Any]:
    """冷启核对用：当前原点 + 校尺样点表 + 有效窗格叙述 + 总页门禁行。"""
    from harness import suite  # 延迟导入，避免循环依赖

    conv = current_convention()
    wv = suite.window_view()
    cv = suite.coords_view()
    return {
        "origin": conv,
        "label": CONV_LABELS[conv],
        "coords_rows": list(cv.get("origin_table", {}).get("rows") or sample_rows(conv)),
        "window_lines": list(wv.get("lines") or []),
        "window_origin": wv.get("adopt_origin"),
        "coords_origin": cv.get("adopt_origin"),
        "suite_part": suite_part(conv),
        "gate_ok": gate_ok(conv),
    }


def _fresh_json_view(conv: str) -> dict[str, Any]:
    """起一个全新解释器进程读状态并出账，模拟冷启。"""
    env = os.environ.copy()
    env.pop(CONV_ENV, None)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [sys.executable, "-m", "harness.origin_policy", "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"冷启子进程出账失败 rc={proc.returncode}: {proc.stderr.strip()[-400:]}")
    return json.loads(proc.stdout)


def _fresh_suite_status(conv: str) -> dict[str, Any]:
    """全新进程里的通关判定片段：有效窗格叙述 + 坐标校尺样点表 + 总页门禁行。"""
    env = os.environ.copy()
    env.pop(CONV_ENV, None)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    code = (
        "import json\n"
        "from harness import suite\n"
        "print(json.dumps(suite.origin_gate_status(), ensure_ascii=False))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"冷启子进程的关卡状态失败 rc={proc.returncode}: {proc.stderr.strip()[-400:]}")
    return json.loads(proc.stdout)


# ------------------------------------------------------------ acceptance ----

def run_acceptance() -> dict[str, Any]:
    """完整验收：互斥 ∧ 贯通 ∧ 整表对调 ∧ 邻签不串 ∧ 双边冷启同口径。

    结束时把口径恢复为缺省 ``window``，保证交付态确定。
    """
    checks: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str = "") -> bool:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    me = mutual_exclusion()
    cs = cross_sample_checks()
    nb = neighbor_checks()
    record(
        "三组后肩样本齐备且清单可读",
        all((FIX / n / "timing_book.txt").exists() for n in PORCH_SAMPLES),
        ", ".join(PORCH_SAMPLES),
    )
    record(
        "同一样本两口径：后肩零性与窗起横坐标互斥不同",
        me["ok"],
        "; ".join(me["problems"]) or "三组样本均互斥",
    )
    record(
        "更宽/更窄后肩样本前后贯通",
        cs["ok"],
        "; ".join(cs["problems"]) or "三种后肩样本两种口径逐拍驱零核对通过",
    )
    record(
        "翻面后宽后肩与更宽后肩样点表整表对调",
        cs["whole_table_swap"] and cs["per_sample_swap"],
        f"back@window={cs['back_w']} start@sync={cs['start_s']}",
    )
    record(
        "邻签左右两侧原点样点记录各自成串",
        nb["ok"],
        f"甲={nb['record_a']} | 乙={nb['record_b']}",
    )
    record("合取原点闸 gate_ok", gate_ok(), "状态合法且互斥/贯通/邻签不串均成立")

    # 动态：逐口径落盘 → 全新进程冷启读账 → 两页与总页同口径。
    try:
        from harness import dual_slot, suite

        dual_ok = dual_slot.run_dual()
        record(
            "邻路双线程邻签未串改（槽甲 128 / 槽乙 200）",
            dual_ok
            and geometry(SLOT_A)["active_pixels"] == 128
            and geometry(SLOT_B)["active_pixels"] == 200,
            f"dual_ok={dual_ok}",
        )

        child_rows: dict[str, list[list[str]]] = {}
        for conv in CONVENTIONS:
            set_convention(conv, reason="accept-matrix")
            view = _fresh_json_view(conv)
            child_rows[conv] = view["table"]["rows"]
            record(
                f"冷启后通关判定仍认同一原点（{conv}）",
                view.get("adopt_origin") == conv,
                f"子进程 adopt_origin={view.get('adopt_origin')}",
            )
            status = _fresh_suite_status(conv)
            record(
                f"闸1 坐标校尺样点表按 {conv} 如实呈现",
                status.get("origin") == conv
                and status.get("coords_rows") == sample_rows(conv),
                f"coords_rows={status.get('coords_rows')}",
            )
            record(
                f"闸2 有效窗格叙述与通关总页跟同一 {conv} 口径",
                status.get("origin") == conv
                and CONV_LABELS[conv] in " ".join(status.get("window_lines", []))
                and suite.origin_gate_status()["suite_part"].startswith(f"坐标原点/{conv}："),
                f"window_lines={status.get('window_lines')}",
            )

        swap_dynamic = True
        for i in range(len(PORCH_SAMPLES)):
            win_back, win_start = _reading(child_rows[WINDOW][i][2]), _reading(child_rows[WINDOW][i][3])
            sync_back, sync_start = _reading(child_rows[SYNC][i][2]), _reading(child_rows[SYNC][i][3])
            if (sync_back, sync_start) != (win_start, win_back):
                swap_dynamic = False
        record(
            "冷启实测：贴尾口径的两锚点列 == 贴窗口径的两锚点列整表对调",
            swap_dynamic,
            f"window={child_rows[WINDOW][:len(PORCH_SAMPLES)]} sync={child_rows[SYNC][:len(PORCH_SAMPLES)]}",
        )
    finally:
        # 交付态固定回缺省贴窗口径；不依赖运行前的临时选择。
        set_convention(WINDOW, reason="accept-restore-default")

    ok = all(c["ok"] for c in checks)
    text = render_acceptance_text(checks, ok)
    result = {
        "title": "坐标原点验收",
        "summary": LOG_MARKER_PASS if ok else LOG_MARKER_FAIL,
        "lines": [
            f"[{'过' if c['ok'] else '否'}] {c['name']}" + (f" — {c['detail']}" if c["detail"] else "")
            for c in checks
        ],
        "report": text,
        "table": origin_view(WINDOW)["table"],
        "ok": ok,
        "adopt_origin": WINDOW,
        "adopt_origin_label": CONV_LABELS[WINDOW],
        "checks": checks,
    }
    return result


def render_acceptance_text(checks: list[dict[str, Any]], ok: bool) -> str:
    cs = cross_sample_checks()
    lines = [
        "=== scanord 坐标原点两听验收（window vs sync-end）===",
        f"样本：{', '.join(PORCH_SAMPLES)}；邻签：{', '.join(NEIGHBOR_SAMPLES)}",
        f"贴窗锚点向量 back={cs['back_w']} start={cs['start_w']}",
        f"贴尾锚点向量 back={cs['back_s']} start={cs['start_s']}",
        f"整表对调={'PASS' if cs['whole_table_swap'] else 'FAIL'}",
    ]
    for c in checks:
        lines.append(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['name']}" + (f" | {c['detail']}" if c["detail"] else ""))
    lines.append(LOG_MARKER_PASS if ok else LOG_MARKER_FAIL)
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ CLI ----

def format_status() -> str:
    conv = current_convention()
    return json.dumps(
        {
            "convention": conv,
            "label": CONV_LABELS[conv],
            "state": read_state(),
            "rows": sample_rows(conv),
            "neighbors": neighbor_rows(conv),
            "ok": gate_ok(conv),
            "state_file": str(STATE_PATH),
        },
        ensure_ascii=False,
        indent=2,
    )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(format_status())
        return 0
    cmd = args[0]
    if cmd == "--json":
        print(json.dumps(origin_view(), ensure_ascii=False, indent=2))
        return 0
    if cmd in ("get", "status"):
        print(current_convention())
        return 0
    if cmd in ("--set", "set", "choose"):
        if len(args) < 2:
            print("usage: python3 -m harness.origin_policy set <window|sync>", file=sys.stderr)
            return 2
        try:
            view = set_convention_view(args[1])
        except ConventionError as exc:
            print(f"{LOG_MARKER_FAIL} {exc}", file=sys.stderr)
            return 2
        print(f"convention={view['adopt_origin']} label={view['adopt_origin_label']} ok={view['ok']}")
        return 0
    if cmd == "--accept":
        result = run_acceptance()
        print(result["report"], end="")
        return 0 if result["ok"] else 1
    print(f"未知子命令：{cmd}", file=sys.stderr)
    print("可用：get | set <window|sync> | --json | --accept", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
