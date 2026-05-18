"""台风预报系统 - 业务逻辑层"""
from datetime import datetime
from typing import Optional, List
from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from geoalchemy2.functions import ST_SetSRID, ST_MakePoint, ST_AsGeoJSON
import json

from ..models.typhoon import (
    TyphoonList, TyphoonLiveInfo, TyphoonForecastInfo,
    TyphoonLandInfo, TyphoonForecastOrg, TyphoonPowerLegend,
    DataCollectionLog
)
from ..schemas.typhoon import (
    TyphoonListItem, TyphoonDetail, LivePoint, LivePathResponse,
    ForecastPoint, LandPoint, ForecastOrgItem, PowerLegendItem
)


class TyphoonService:
    """台风数据服务"""

    @staticmethod
    async def get_typhoon_list(
        db: AsyncSession,
        year: Optional[int] = None,
        is_active: Optional[bool] = None,
        keyword: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> dict:
        """获取台风列表（分页）"""
        query = select(TyphoonList)

        if year is not None:
            query = query.where(TyphoonList.year == year)
        if is_active is not None:
            query = query.where(TyphoonList.is_active == is_active)
        if keyword:
            query = query.where(
                TyphoonList.name.ilike(f"%{keyword}%") |
                TyphoonList.name_en.ilike(f"%{keyword}%") |
                TyphoonList.tfbh.ilike(f"%{keyword}%")
            )

        # 统计总数
        count_q = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_q)).scalar()

        # 分页
        query = query.order_by(desc(TyphoonList.start_time))
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await db.execute(query)
        typhoons = result.scalars().all()

        return {
            "items": [TyphoonListItem.model_validate(t).model_dump() for t in typhoons],
            "total": total,
            "page": page,
            "page_size": page_size
        }

    @staticmethod
    async def get_typhoon_detail(db: AsyncSession, tfbh: str) -> Optional[dict]:
        """获取台风详情"""
        # 基本信息
        result = await db.execute(
            select(TyphoonList).where(TyphoonList.tfbh == tfbh)
        )
        typhoon = result.scalar_one_or_none()
        if not typhoon:
            return None

        detail = TyphoonDetail.model_validate(typhoon)

        # 最新实况
        latest = await db.execute(
            select(TyphoonLiveInfo)
            .where(TyphoonLiveInfo.tfbh == tfbh)
            .order_by(desc(TyphoonLiveInfo.pass_time))
            .limit(1)
        )
        latest_point = latest.scalar_one_or_none()
        if latest_point:
            detail.latest_lon = float(latest_point.lon)
            detail.latest_lat = float(latest_point.lat)
            detail.latest_wind = float(latest_point.wind_speed) if latest_point.wind_speed else None
            detail.latest_pressure = float(latest_point.pressure) if latest_point.pressure else None
            detail.latest_strong = latest_point.strong
            detail.latest_time = latest_point.pass_time

        return detail.model_dump()

    @staticmethod
    async def get_active_typhoons(db: AsyncSession) -> List[dict]:
        """获取所有活跃台风"""
        result = await db.execute(
            select(TyphoonList).where(TyphoonList.is_active == True)
            .order_by(desc(TyphoonList.start_time))
        )
        typhoons = result.scalars().all()
        return [TyphoonListItem.model_validate(t).model_dump() for t in typhoons]

    @staticmethod
    async def get_live_path(db: AsyncSession, tfbh: str) -> Optional[dict]:
        """获取台风实况路径"""
        # 验证台风存在
        t_result = await db.execute(
            select(TyphoonList).where(TyphoonList.tfbh == tfbh)
        )
        typhoon = t_result.scalar_one_or_none()
        if not typhoon:
            return None

        # 查询所有实况点
        result = await db.execute(
            select(TyphoonLiveInfo)
            .where(TyphoonLiveInfo.tfbh == tfbh)
            .order_by(TyphoonLiveInfo.pass_time)
        )
        points = result.scalars().all()

        # 构建 GeoJSON LineString
        coordinates = [[float(p.lon), float(p.lat)] for p in points]
        geojson = {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates
            },
            "properties": {
                "tfbh": tfbh,
                "name": typhoon.name,
                "point_count": len(points)
            }
        }

        return {
            "tfbh": tfbh,
            "name": typhoon.name,
            "points": [LivePoint.model_validate(p).model_dump() for p in points],
            "geojson": geojson
        }

    @staticmethod
    async def get_forecast_by_agencies(
        db: AsyncSession,
        tfbh: str,
        base_time: Optional[datetime] = None
    ) -> Optional[dict]:
        """获取台风多机构预报数据"""
        query = select(TyphoonForecastInfo).where(TyphoonForecastInfo.tfbh == tfbh)
        if base_time:
            query = query.where(TyphoonForecastInfo.base_time == base_time)
        query = query.order_by(TyphoonForecastInfo.org, TyphoonForecastInfo.forecast_hour)

        result = await db.execute(query)
        forecasts = result.scalars().all()

        if not forecasts:
            return None

        # 获取机构配色
        orgs = await TyphoonService.get_forecast_orgs(db)
        org_map = {o["code"]: o for o in orgs}

        # 按机构分组
        agencies_dict = {}
        for f in forecasts:
            org_code = f.org
            if org_code not in agencies_dict:
                org_info = org_map.get(org_code, {"name": org_code, "short_name": org_code, "color": "#999999", "line_style": "solid"})
                agencies_dict[org_code] = {
                    "org": org_code,
                    "org_name": org_info.get("name", org_code),
                    "color": org_info.get("color", "#999999"),
                    "line_style": org_info.get("line_style", "solid"),
                    "points": []
                }
            agencies_dict[org_code]["points"].append(
                ForecastPoint.model_validate(f).model_dump()
            )

        # 确定 base_time
        actual_base_time = base_time or forecasts[0].base_time

        return {
            "tfbh": tfbh,
            "base_time": actual_base_time.isoformat() if isinstance(actual_base_time, datetime) else str(actual_base_time),
            "agencies": list(agencies_dict.values())
        }

    @staticmethod
    async def get_land_points(db: AsyncSession, tfbh: str) -> List[dict]:
        """获取台风登陆点"""
        result = await db.execute(
            select(TyphoonLandInfo).where(TyphoonLandInfo.tfbh == tfbh)
            .order_by(TyphoonLandInfo.land_time)
        )
        points = result.scalars().all()
        return [LandPoint.model_validate(p).model_dump() for p in points]

    @staticmethod
    async def get_forecast_orgs(db: AsyncSession) -> List[dict]:
        """获取预报机构列表"""
        result = await db.execute(
            select(TyphoonForecastOrg)
            .where(TyphoonForecastOrg.is_enabled == True)
            .order_by(TyphoonForecastOrg.sort_order)
        )
        orgs = result.scalars().all()
        return [ForecastOrgItem.model_validate(o).model_dump() for o in orgs]

    @staticmethod
    async def get_power_legends(db: AsyncSession) -> List[dict]:
        """获取台风强度图例"""
        result = await db.execute(
            select(TyphoonPowerLegend).order_by(TyphoonPowerLegend.sort_order)
        )
        legends = result.scalars().all()
        return [PowerLegendItem.model_validate(l).model_dump() for l in legends]

    @staticmethod
    async def get_years(db: AsyncSession) -> List[int]:
        """获取有台风数据的年份列表"""
        result = await db.execute(
            select(TyphoonList.year).distinct().order_by(desc(TyphoonList.year))
        )
        return [row[0] for row in result.all()]

    @staticmethod
    async def get_wind_pressure_chart(db: AsyncSession, tfbh: str) -> Optional[dict]:
        """获取风速气压时序数据（用于ECharts图表）"""
        result = await db.execute(
            select(TyphoonLiveInfo)
            .where(TyphoonLiveInfo.tfbh == tfbh)
            .order_by(TyphoonLiveInfo.pass_time)
        )
        points = result.scalars().all()
        if not points:
            return None

        return {
            "tfbh": tfbh,
            "times": [p.pass_time.strftime("%m-%d %H:%M") for p in points if p.pass_time],
            "wind_speeds": [float(p.wind_speed) if p.wind_speed else None for p in points],
            "pressures": [float(p.pressure) if p.pressure else None for p in points],
            "strengths": [p.strong for p in points]
        }
