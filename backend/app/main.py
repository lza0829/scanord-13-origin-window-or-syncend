"""
场序控制面：只回 title/summary/lines/table/report/ok，禁止把原始结构包甩给页面。
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from harness import dual_slot, origin_policy, suite

app = FastAPI(title="场序", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# 坐标原点账本需要透传给观测页的结构化字段（仍不是原始结构包）。
_UI_EXTRA_KEYS = (
    "adopt_origin",
    "adopt_origin_label",
    "origin_ledger",
    "origin_table",
    "gate",
    "checks",
)


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    for key in _UI_EXTRA_KEYS:
        if payload.get(key) is not None:
            out[key] = payload[key]
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("report"):
        out["report"] = payload["report"]
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    return out


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "场序控制面可用",
            "lines": ["扫描线时序观测就绪"],
            "ok": True,
        }
    )


@app.get("/api/catalog")
def api_catalog():
    return ui_only(suite.catalog_view())


@app.post("/api/hline")
def api_hline():
    return ui_only(suite.run_simulation())


@app.get("/api/vline")
def api_vline():
    return ui_only(suite.vline_view())


@app.get("/api/sync")
def api_sync():
    return ui_only(suite.sync_view())


@app.post("/api/porch")
def api_porch():
    return ui_only(suite.run_porch())


@app.get("/api/window")
def api_window():
    return ui_only(suite.window_view())


@app.get("/api/coords")
def api_coords():
    return ui_only(suite.coords_view())


class OriginBody(BaseModel):
    origin: str


@app.get("/api/origin")
def api_origin_get():
    """坐标原点口径当前值与样点账本；每次读盘，冷启安全。"""
    return ui_only(origin_policy.origin_view())


@app.post("/api/origin")
def api_origin_set(body: OriginBody):
    """切换原点口径：{"origin": "window"} 或 {"origin": "sync"}（也接受贴窗/贴同步尾别名）。"""
    try:
        return ui_only(origin_policy.set_convention_view(body.origin))
    except origin_policy.ConventionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/origin/accept")
def api_origin_accept():
    """完整坐标原点验收（双边冷启 + 两页同原点 + 整表对调 + 邻签回归），结束恢复缺省。"""
    return ui_only(origin_policy.run_acceptance())


@app.post("/api/origin/{origin}")
def api_origin_path(origin: str):
    """路径式切换，方便 curl / 外部验收：POST /api/origin/sync。"""
    try:
        return ui_only(origin_policy.set_convention_view(origin))
    except origin_policy.ConventionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/mid")
def api_mid():
    return ui_only(suite.run_mid())


@app.post("/api/synth")
def api_synth():
    return ui_only(suite.run_synth())


@app.get("/api/dual")
def api_dual():
    return ui_only(dual_slot.dual_view())


@app.post("/api/neighbor")
def api_neighbor():
    return ui_only(suite.run_neighbor())


@app.post("/api/suite")
def api_suite():
    return ui_only(suite.run_suite())


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())
