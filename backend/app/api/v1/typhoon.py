"""台风预报系统 - API 路由"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..services.typhoon_service import TyphoonService
from ..schemas.typhoon import (
    SimilarityRequest, LandfallHeatmapRequest, AnimationRequest,
    ForecastCompareRequest
)

router = APIRouter(prefix="/api/v1", tags=["台风预报系统"])


# ============================================================
# 台风数据接口
# ============================================================

@router.get("/typhoons/years", summary="获取年份列表")
async def get_years(db: AsyncSession = Depends(get_db)):
    years = await TyphoonService.get_years(db)
    return {"code": 200, "msg": "success", "data": years}


@router.get("/typhoons/list", summary="获取台风列表")
async def get_typhoon_list(
    year: Optional[int] = Query(None, description="年份筛选"),
    is_active: Optional[bool] = Query(None, description="是否活跃"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: AsyncSession = Depends(get_db)
):
    result = await TyphoonService.get_typhoon_list(
        db, year=year, is_active=is_active, keyword=keyword,
        page=page, page_size=page_size
    )
    return {"code": 200, "msg": "success", "data": result}


@router.get("/typhoons/active", summary="获取活跃台风")
async def get_active_typhoons(db: AsyncSession = Depends(get_db)):
    data = await TyphoonService.get_active_typhoons(db)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/typhoons/{tfbh}", summary="获取台风详情")
async def get_typhoon_detail(tfbh: str, db: AsyncSession = Depends(get_db)):
    data = await TyphoonService.get_typhoon_detail(db, tfbh)
    if not data:
        raise HTTPException(status_code=404, detail=f"台风 {tfbh} 不存在")
    return {"code": 200, "msg": "success", "data": data}


@router.get("/typhoons/{tfbh}/path", summary="获取台风实况路径")
async def get_typhoon_path(tfbh: str, db: AsyncSession = Depends(get_db)):
    data = await TyphoonService.get_live_path(db, tfbh)
    if not data:
        raise HTTPException(status_code=404, detail=f"台风 {tfbh} 实况数据不存在")
    return {"code": 200, "msg": "success", "data": data}


@router.get("/typhoons/{tfbh}/land", summary="获取台风登陆点")
async def get_land_points(tfbh: str, db: AsyncSession = Depends(get_db)):
    data = await TyphoonService.get_land_points(db, tfbh)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/typhoons/{tfbh}/wind-pressure", summary="获取风速气压时序图数据")
async def get_wind_pressure_chart(tfbh: str, db: AsyncSession = Depends(get_db)):
    data = await TyphoonService.get_wind_pressure_chart(db, tfbh)
    if not data:
        raise HTTPException(status_code=404, detail=f"台风 {tfbh} 数据不存在")
    return {"code": 200, "msg": "success", "data": data}


# ============================================================
# 预报数据接口
# ============================================================

@router.get("/forecast/{tfbh}/agencies", summary="获取多机构预报数据")
async def get_forecast_by_agencies(
    tfbh: str,
    base_time: Optional[datetime] = Query(None, description="起报时间"),
    db: AsyncSession = Depends(get_db)
):
    data = await TyphoonService.get_forecast_by_agencies(db, tfbh, base_time)
    if not data:
        raise HTTPException(status_code=404, detail=f"台风 {tfbh} 预报数据不存在")
    return {"code": 200, "msg": "success", "data": data}


@router.post("/forecast/compare", summary="多机构预报对比")
async def compare_forecasts(
    req: ForecastCompareRequest,
    db: AsyncSession = Depends(get_db)
):
    data = await TyphoonService.get_forecast_by_agencies(
        db, req.tfbh, req.base_time
    )
    if not data:
        raise HTTPException(status_code=404, detail="预报数据不存在")
    return {"code": 200, "msg": "success", "data": data}


@router.get("/forecast/orgs", summary="获取预报机构列表")
async def get_forecast_orgs(db: AsyncSession = Depends(get_db)):
    data = await TyphoonService.get_forecast_orgs(db)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/forecast/accuracy/{tfbh}", summary="获取预报偏差统计")
async def get_forecast_accuracy(tfbh: str, db: AsyncSession = Depends(get_db)):
    # 获取预报和实况数据后计算偏差
    live_data = await TyphoonService.get_live_path(db, tfbh)
    forecast_data = await TyphoonService.get_forecast_by_agencies(db, tfbh)
    if not live_data or not forecast_data:
        raise HTTPException(status_code=404, detail="数据不足")
    # 偏差计算由分析模块完成
    return {"code": 200, "msg": "success", "data": {"message": "偏差统计计算中"}}


# ============================================================
# 深度分析接口
# ============================================================

@router.post("/analysis/similarity", summary="台风路径相似性分析")
async def analyze_similarity(
    req: SimilarityRequest,
    db: AsyncSession = Depends(get_db)
):
    from ..analysis.similarity.track_similarity import TrackSimilarity, TrackPoint

    # 获取源台风路径
    source_path = await TyphoonService.get_live_path(db, req.tfbh)
    if not source_path:
        raise HTTPException(status_code=404, detail=f"台风 {req.tfbh} 数据不存在")

    source_track = [
        TrackPoint(lon=p["lon"], lat=p["lat"])
        for p in source_path["points"]
    ]

    # 获取历史台风进行匹配（简化：从活跃台风列表中筛选）
    # 实际应查询 typhoon_history_archive 表
    return {
        "code": 200,
        "msg": "success",
        "data": {
            "source_tfbh": req.tfbh,
            "source_points_count": len(source_track),
            "similar_tracks": [],
            "message": "相似性分析需要历史数据支撑，请先导入历史台风数据"
        }
    }


@router.post("/analysis/heatmap/landfall", summary="登陆概率热力图")
async def get_landfall_heatmap(
    req: LandfallHeatmapRequest,
    db: AsyncSession = Depends(get_db)
):
    return {
        "code": 200,
        "msg": "success",
        "data": {
            "grid_resolution": req.grid_resolution,
            "month": req.month,
            "points": [],
            "message": "需要历史台风数据支撑"
        }
    }


# ============================================================
# 图例与配置接口
# ============================================================

@router.get("/legends/power", summary="获取台风强度图例")
async def get_power_legends(db: AsyncSession = Depends(get_db)):
    data = await TyphoonService.get_power_legends(db)
    return {"code": 200, "msg": "success", "data": data}


# ============================================================
# 健康检查
# ============================================================

@router.get("/health", summary="健康检查")
async def health_check():
    return {"status": "ok", "service": "台风预报系统", "version": "1.0.0"}
