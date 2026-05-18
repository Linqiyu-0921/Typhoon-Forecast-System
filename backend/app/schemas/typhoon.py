"""台风预报系统 - Pydantic 数据模式"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# ============================================================
# 通用响应
# ============================================================
class ResponseBase(BaseModel):
    code: int = 200
    msg: str = "success"
    data: Optional[dict | list] = None


class PageResult(BaseModel):
    items: List = []
    total: int = 0
    page: int = 1
    page_size: int = 20


# ============================================================
# 台风列表
# ============================================================
class TyphoonListQuery(BaseModel):
    year: Optional[int] = None
    is_active: Optional[bool] = None
    keyword: Optional[str] = None
    page: int = 1
    page_size: int = 20


class TyphoonListItem(BaseModel):
    id: int
    tfbh: str
    name: str
    name_en: str
    year: int
    is_active: bool
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    min_pressure: Optional[float] = None
    max_wind_speed: Optional[float] = None
    landfall_count: int = 0

    class Config:
        from_attributes = True


class TyphoonDetail(TyphoonListItem):
    """台风详情，含最新实况"""
    latest_lon: Optional[float] = None
    latest_lat: Optional[float] = None
    latest_wind: Optional[float] = None
    latest_pressure: Optional[float] = None
    latest_strong: Optional[str] = None
    latest_time: Optional[datetime] = None
    strength_color: Optional[str] = None
    strength_label: Optional[str] = None


# ============================================================
# 台风实况
# ============================================================
class LivePoint(BaseModel):
    id: int
    tfbh: str
    lon: float
    lat: float
    wind_speed: Optional[float] = None
    wind_grade: Optional[int] = None
    pressure: Optional[float] = None
    move_speed: Optional[float] = None
    move_dir: Optional[str] = None
    strong: Optional[str] = None
    circle7: Optional[str] = None
    circle10: Optional[str] = None
    circle12: Optional[str] = None
    pass_time: datetime

    class Config:
        from_attributes = True


class LivePathResponse(BaseModel):
    """台风实况路径完整数据"""
    tfbh: str
    name: str
    points: List[LivePoint]
    geojson: Optional[dict] = None  # LineString GeoJSON


# ============================================================
# 台风预报
# ============================================================
class ForecastPoint(BaseModel):
    id: int
    tfbh: str
    lon: float
    lat: float
    wind_speed: Optional[float] = None
    wind_grade: Optional[int] = None
    pressure: Optional[float] = None
    strong: Optional[str] = None
    forecast_hour: Optional[int] = None
    forecast_time: Optional[datetime] = None
    base_time: datetime
    org: str

    class Config:
        from_attributes = True


class ForecastByOrgResponse(BaseModel):
    """按机构分组的预报数据"""
    tfbh: str
    base_time: datetime
    agencies: List[dict]  # [{org, org_name, color, points: [...]}]


class ForecastCompareRequest(BaseModel):
    """预报对比请求"""
    tfbh: str
    base_time: Optional[datetime] = None
    agencies: Optional[List[str]] = None


# ============================================================
-- 登陆点
# ============================================================
class LandPoint(BaseModel):
    id: int
    tfbh: str
    lon: float
    lat: float
    land_time: Optional[datetime] = None
    land_position: Optional[str] = None
    land_strength: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================
# 深度分析
# ============================================================
class SimilarityRequest(BaseModel):
    """相似性分析请求"""
    tfbh: str
    top_k: int = Field(default=10, ge=1, le=50)
    weights: Optional[dict] = Field(
        default={"dtw": 0.4, "hausdorff": 0.3, "frechet": 0.3},
        description="各距离度量权重"
    )


class SimilarityResult(BaseModel):
    """相似性分析结果"""
    target_tfbh: str
    target_name: Optional[str] = None
    target_year: Optional[int] = None
    combined_score: float
    similarity: float
    dtw_score: Optional[float] = None
    hausdorff_score: Optional[float] = None
    frechet_score: Optional[float] = None


class LandfallHeatmapRequest(BaseModel):
    """登陆概率热力图请求"""
    month: Optional[int] = Field(default=None, ge=1, le=12)
    tfbh: Optional[str] = None
    grid_resolution: float = Field(default=1.0, description="网格分辨率(度)")


class AnimationRequest(BaseModel):
    """路径动画请求"""
    tfbh: str
    speed: int = Field(default=1, ge=1, le=10, description="播放速度倍率")


# ============================================================
# 预报机构 & 图例
# ============================================================
class ForecastOrgItem(BaseModel):
    code: str
    name: str
    short_name: Optional[str] = None
    color: str
    line_style: str = "solid"

    class Config:
        from_attributes = True


class PowerLegendItem(BaseModel):
    code: str
    label: str
    color: str
    wind_min: Optional[float] = None
    wind_max: Optional[float] = None

    class Config:
        from_attributes = True
