"""
台风预报系统 - 轻量级开发服务器
基于 SQLite + FastAPI，无需 PostgreSQL 即可运行
"""
import json
import sqlite3
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

DB_PATH = Path(__file__).parent / "database" / "typhoon_dev.db"


def get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row) if row else {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🌀 WebGIS 台风预报系统 - 开发服务器启动")
    if not DB_PATH.exists():
        print("⚠️  开发数据库不存在，请先运行: python scripts/init_dev_db.py")
    yield
    print("👋 开发服务器关闭")


app = FastAPI(
    title="WebGIS 台风预报系统 (开发版)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# 台风数据接口
# ============================================================

@app.get("/api/v1/typhoons/years", summary="获取年份列表")
def get_years():
    conn = get_db()
    rows = conn.execute("SELECT DISTINCT year FROM typhoon_list ORDER BY year DESC").fetchall()
    conn.close()
    return {"code": 200, "msg": "success", "data": [r["year"] for r in rows]}


@app.get("/api/v1/typhoons/list", summary="获取台风列表")
def get_typhoon_list(
    year: Optional[int] = Query(None),
    is_active: Optional[bool] = Query(None),
    keyword: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    conn = get_db()

    where_clauses = []
    params = []

    if year is not None:
        where_clauses.append("year = ?")
        params.append(year)
    if is_active is not None:
        where_clauses.append("is_active = ?")
        params.append(1 if is_active else 0)
    if keyword:
        where_clauses.append("(name LIKE ? OR name_en LIKE ? OR tfbh LIKE ?)")
        params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])

    where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

    total = conn.execute(f"SELECT COUNT(*) FROM typhoon_list WHERE {where_sql}", params).fetchone()[0]

    rows = conn.execute(
        f"SELECT * FROM typhoon_list WHERE {where_sql} ORDER BY start_time DESC LIMIT ? OFFSET ?",
        params + [page_size, (page - 1) * page_size]
    ).fetchall()
    conn.close()

    items = [row_to_dict(r) for r in rows]
    return {"code": 200, "msg": "success", "data": {"items": items, "total": total, "page": page, "page_size": page_size}}


@app.get("/api/v1/typhoons/active", summary="获取活跃台风")
def get_active_typhoons():
    conn = get_db()
    rows = conn.execute("SELECT * FROM typhoon_list WHERE is_active = 1 ORDER BY start_time DESC").fetchall()
    conn.close()
    return {"code": 200, "msg": "success", "data": [row_to_dict(r) for r in rows]}


@app.get("/api/v1/typhoons/{tfbh}", summary="获取台风详情")
def get_typhoon_detail(tfbh: str):
    conn = get_db()
    typhoon = conn.execute("SELECT * FROM typhoon_list WHERE tfbh = ?", (tfbh,)).fetchone()
    if not typhoon:
        conn.close()
        raise HTTPException(404, f"台风 {tfbh} 不存在")

    # 最新实况
    latest = conn.execute(
        "SELECT * FROM typhoon_live_info WHERE tfbh = ? ORDER BY pass_time DESC LIMIT 1", (tfbh,)
    ).fetchone()

    result = row_to_dict(typhoon)
    result["is_active"] = bool(result.get("is_active"))

    if latest:
        result["latest_lon"] = latest["lon"]
        result["latest_lat"] = latest["lat"]
        result["latest_wind"] = latest["wind_speed"]
        result["latest_pressure"] = latest["pressure"]
        result["latest_strong"] = latest["strong"]
        result["latest_time"] = latest["pass_time"]

        # 强度颜色
        legend = conn.execute(
            "SELECT color, label FROM typhoon_power_legend WHERE code = ?", (latest["strong"],)
        ).fetchone()
        if legend:
            result["strength_color"] = legend["color"]
            result["strength_label"] = legend["label"]

    conn.close()
    return {"code": 200, "msg": "success", "data": result}


@app.get("/api/v1/typhoons/{tfbh}/path", summary="获取台风实况路径")
def get_typhoon_path(tfbh: str):
    conn = get_db()
    typhoon = conn.execute("SELECT * FROM typhoon_list WHERE tfbh = ?", (tfbh,)).fetchone()
    if not typhoon:
        conn.close()
        raise HTTPException(404, f"台风 {tfbh} 不存在")

    points = conn.execute(
        "SELECT * FROM typhoon_live_info WHERE tfbh = ? ORDER BY pass_time", (tfbh,)
    ).fetchall()

    # 构建 GeoJSON
    coordinates = [[p["lon"], p["lat"]] for p in points]
    geojson = {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coordinates},
        "properties": {"tfbh": tfbh, "name": typhoon["name"], "point_count": len(points)}
    }

    conn.close()
    return {
        "code": 200, "msg": "success",
        "data": {
            "tfbh": tfbh,
            "name": typhoon["name"],
            "points": [row_to_dict(p) for p in points],
            "geojson": geojson
        }
    }


@app.get("/api/v1/typhoons/{tfbh}/land", summary="获取台风登陆点")
def get_land_points(tfbh: str):
    conn = get_db()
    rows = conn.execute("SELECT * FROM typhoon_land_info WHERE tfbh = ? ORDER BY land_time", (tfbh,)).fetchall()
    conn.close()
    return {"code": 200, "msg": "success", "data": [row_to_dict(r) for r in rows]}


@app.get("/api/v1/typhoons/{tfbh}/wind-pressure", summary="获取风速气压时序数据")
def get_wind_pressure(tfbh: str):
    conn = get_db()
    points = conn.execute(
        "SELECT pass_time, wind_speed, pressure, strong FROM typhoon_live_info WHERE tfbh = ? ORDER BY pass_time",
        (tfbh,)
    ).fetchall()
    if not points:
        conn.close()
        raise HTTPException(404, "数据不存在")

    conn.close()
    return {
        "code": 200, "msg": "success",
        "data": {
            "tfbh": tfbh,
            "times": [p["pass_time"][:16] for p in points if p["pass_time"]],
            "wind_speeds": [p["wind_speed"] for p in points],
            "pressures": [p["pressure"] for p in points],
            "strengths": [p["strong"] for p in points]
        }
    }


# ============================================================
# 预报数据接口
# ============================================================

@app.get("/api/v1/forecast/{tfbh}/agencies", summary="获取多机构预报数据")
def get_forecast_by_agencies(tfbh: str, base_time: Optional[str] = Query(None)):
    conn = get_db()

    # 获取机构配置
    orgs = conn.execute("SELECT * FROM typhoon_forecast_org WHERE is_enabled = 1 ORDER BY sort_order").fetchall()
    org_map = {o["code"]: row_to_dict(o) for o in orgs}

    # 获取预报数据
    query = "SELECT * FROM typhoon_forecast_info WHERE tfbh = ?"
    params = [tfbh]
    if base_time:
        query += " AND base_time = ?"
        params.append(base_time)
    query += " ORDER BY org, forecast_hour"

    rows = conn.execute(query, params).fetchall()
    conn.close()

    if not rows:
        raise HTTPException(404, "预报数据不存在")

    # 按机构分组
    agencies_dict = {}
    for f in rows:
        org_code = f["org"]
        if org_code not in agencies_dict:
            org_info = org_map.get(org_code, {"name": org_code, "short_name": org_code, "color": "#999", "line_style": "solid"})
            agencies_dict[org_code] = {
                "org": org_code,
                "org_name": org_info.get("name", org_code),
                "color": org_info.get("color", "#999"),
                "line_style": org_info.get("line_style", "solid"),
                "points": []
            }
        agencies_dict[org_code]["points"].append(row_to_dict(f))

    return {
        "code": 200, "msg": "success",
        "data": {
            "tfbh": tfbh,
            "base_time": rows[0]["base_time"],
            "agencies": list(agencies_dict.values())
        }
    }


@app.get("/api/v1/forecast/orgs", summary="获取预报机构列表")
def get_forecast_orgs():
    conn = get_db()
    rows = conn.execute("SELECT * FROM typhoon_forecast_org WHERE is_enabled = 1 ORDER BY sort_order").fetchall()
    conn.close()
    return {"code": 200, "msg": "success", "data": [row_to_dict(r) for r in rows]}


# ============================================================
# 图例与配置接口
# ============================================================

@app.get("/api/v1/legends/power", summary="获取台风强度图例")
def get_power_legends():
    conn = get_db()
    rows = conn.execute("SELECT * FROM typhoon_power_legend ORDER BY sort_order").fetchall()
    conn.close()
    return {"code": 200, "msg": "success", "data": [row_to_dict(r) for r in rows]}


# ============================================================
# 深度分析接口（开发版返回模拟数据）
# ============================================================

@app.post("/api/v1/analysis/similarity", summary="台风路径相似性分析")
def analyze_similarity(request: dict):
    tfbh = request.get("tfbh", "")
    top_k = request.get("top_k", 10)

    conn = get_db()
    # 获取其他台风作为"相似"结果
    other_typhoons = conn.execute(
        "SELECT tfbh, name, year FROM typhoon_list WHERE tfbh != ? ORDER BY RANDOM() LIMIT ?",
        (tfbh, top_k)
    ).fetchall()
    conn.close()

    import random
    results = []
    for t in other_typhoons:
        similarity = round(random.uniform(30, 85), 2)
        results.append({
            "target_tfbh": t["tfbh"],
            "target_name": t["name"],
            "target_year": t["year"],
            "dtw_score": round(random.uniform(100, 2000), 2),
            "hausdorff_score": round(random.uniform(50, 1500), 2),
            "frechet_score": round(random.uniform(80, 1800), 2),
            "combined_score": round(random.uniform(0.1, 0.7), 4),
            "similarity": similarity
        })

    results.sort(key=lambda x: x["similarity"], reverse=True)

    return {
        "code": 200, "msg": "success",
        "data": {
            "source_tfbh": tfbh,
            "source_points_count": 0,
            "similar_tracks": results
        }
    }


@app.post("/api/v1/analysis/heatmap/landfall", summary="登陆概率热力图")
def get_landfall_heatmap(request: dict):
    # 开发版返回空数据
    return {
        "code": 200, "msg": "success",
        "data": {"grid_resolution": request.get("grid_resolution", 1), "month": request.get("month"), "points": []}
    }


# ============================================================
# 健康检查
# ============================================================

@app.get("/api/v1/health", summary="健康检查")
def health_check():
    conn = get_db()
    typhoon_count = conn.execute("SELECT COUNT(*) FROM typhoon_list").fetchone()[0]
    live_count = conn.execute("SELECT COUNT(*) FROM typhoon_live_info").fetchone()[0]
    conn.close()

    return {
        "status": "ok",
        "service": "台风预报系统 (开发版)",
        "version": "1.0.0",
        "data_stats": {
            "typhoons": typhoon_count,
            "live_points": live_count
        }
    }


@app.get("/", include_in_schema=False)
def root():
    return {"message": "WebGIS 台风预报系统 API", "docs": "/docs"}


# ============================================================
# WebSocket 实时推送
# ============================================================

active_ws_connections: set = set()
typhoon_ws_subscribers: dict = {}  # {tfbh: set(websocket)}


@app.websocket("/ws/typhoon-updates")
async def ws_typhoon_updates(websocket: WebSocket):
    """全局台风更新频道"""
    await websocket.accept()
    active_ws_connections.add(websocket)
    try:
        # 发送初始活跃台风
        conn = get_db()
        active = conn.execute("SELECT tfbh, name, name_en FROM typhoon_list WHERE is_active = 1").fetchall()
        conn.close()
        await websocket.send_json({
            "type": "active_list",
            "data": [dict(r) for r in active],
            "count": len(active)
        })

        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        active_ws_connections.discard(websocket)


@app.websocket("/ws/typhoon/{tfbh}")
async def ws_typhoon_detail(websocket: WebSocket, tfbh: str):
    """指定台风频道"""
    await websocket.accept()
    if tfbh not in typhoon_ws_subscribers:
        typhoon_ws_subscribers[tfbh] = set()
    typhoon_ws_subscribers[tfbh].add(websocket)

    try:
        # 发送当前路径数据
        conn = get_db()
        latest = conn.execute(
            "SELECT lon, lat, wind_speed, pressure, strong, pass_time FROM typhoon_live_info WHERE tfbh = ? ORDER BY pass_time DESC LIMIT 1",
            (tfbh,)
        ).fetchone()
        conn.close()

        if latest:
            await websocket.send_json({
                "type": "latest_point",
                "tfbh": tfbh,
                "data": dict(latest)
            })

        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "tfbh": tfbh})
    except WebSocketDisconnect:
        typhoon_ws_subscribers[tfbh].discard(websocket)
        if not typhoon_ws_subscribers[tfbh]:
            del typhoon_ws_subscribers[tfbh]


# ============================================================
# 模拟数据推送（演示用）
# ============================================================

async def simulate_typhoon_updates():
    """模拟台风数据实时更新推送"""
    import random
    while True:
        await asyncio.sleep(30)  # 每30秒推送一次
        if not active_ws_connections:
            continue

        # 模拟活跃台风位置微调
        conn = get_db()
        active = conn.execute("SELECT tfbh, name FROM typhoon_list WHERE is_active = 1").fetchall()
        for t in active:
            latest = conn.execute(
                "SELECT lon, lat FROM typhoon_live_info WHERE tfbh = ? ORDER BY pass_time DESC LIMIT 1",
                (t["tfbh"],)
            ).fetchone()
            if latest:
                update = {
                    "type": "position_update",
                    "tfbh": t["tfbh"],
                    "name": t["name"],
                    "lon": round(latest["lon"] + random.uniform(-0.1, 0.1), 2),
                    "lat": round(latest["lat"] + random.uniform(-0.05, 0.05), 2),
                }
                closed = set()
                for ws in active_ws_connections:
                    try:
                        await ws.send_json(update)
                    except Exception:
                        closed.add(ws)
                active_ws_connections -= closed

                # 推送给台风频道订阅者
                if t["tfbh"] in typhoon_ws_subscribers:
                    closed_sub = set()
                    for ws in typhoon_ws_subscribers[t["tfbh"]]:
                        try:
                            await ws.send_json(update)
                        except Exception:
                            closed_sub.add(ws)
                    typhoon_ws_subscribers[t["tfbh"]] -= closed_sub
        conn.close()


import asyncio


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
