"""台风预报系统 - 数据采集调度器"""
import asyncio
from datetime import datetime
from typing import Optional

from ...core.config import get_settings
from ...db.database import AsyncSessionLocal
from ...models.typhoon import (
    TyphoonList, TyphoonLiveInfo, TyphoonForecastInfo,
    TyphoonLandInfo, DataCollectionLog
)
from .crawlers import CMADataCollector, JMADataCollector, IBTrACSImporter

settings = get_settings()


class DataCollectionScheduler:
    """数据采集调度器

    负责：
    1. 定时采集实时台风数据
    2. 历史数据批量导入
    3. 采集日志记录
    """

    def __init__(self):
        self.cma = CMADataCollector()
        self.jma = JMADataCollector()
        self.ibtracs = IBTrACSImporter()

    async def collect_realtime_data(self):
        """采集实时台风数据"""
        log = DataCollectionLog(
            source="CMA",
            task_type="realtime",
            status="running",
            started_at=datetime.utcnow()
        )

        async with AsyncSessionLocal() as session:
            try:
                # 1. 获取活跃台风列表
                active_list = await self.cma.get_active_typhoons()
                print(f"[采集器] 发现 {len(active_list)} 个活跃台风")

                # 2. 逐个获取详情
                total_records = 0
                for typhoon_summary in active_list:
                    tfbh = typhoon_summary.get("tfbh", "")
                    if not tfbh:
                        continue

                    detail = await self.cma.get_typhoon_detail(tfbh)
                    if not detail:
                        continue

                    # 3. 更新/插入台风基本信息
                    await self._upsert_typhoon(session, detail)

                    # 4. 插入实况路径
                    for point in detail.get("live_points", []):
                        await self._insert_live_point(session, point)
                        total_records += 1

                    # 5. 插入预报数据
                    for forecast in detail.get("forecasts", []):
                        await self._insert_forecast(session, forecast)
                        total_records += 1

                    # 6. 插入登陆点
                    for land in detail.get("land_points", []):
                        await self._insert_land_point(session, land)
                        total_records += 1

                await session.commit()

                log.status = "success"
                log.records_count = total_records
                log.finished_at = datetime.utcnow()
                print(f"[采集器] 采集完成，共 {total_records} 条记录")

            except Exception as e:
                await session.rollback()
                log.status = "failed"
                log.error_msg = str(e)
                log.finished_at = datetime.utcnow()
                print(f"[采集器] 采集失败: {e}")

            finally:
                session.add(log)
                await session.commit()

    async def import_historical_data(self, year_start: int = 1945, year_end: int = 2024):
        """导入 IBTrACS 历史数据"""
        print(f"[导入器] 开始导入 {year_start}-{year_end} 年历史数据...")

        log = DataCollectionLog(
            source="IBTrACS",
            task_type="history",
            status="running",
            started_at=datetime.utcnow()
        )

        async with AsyncSessionLocal() as session:
            try:
                # 1. 下载 CSV
                csv_content = await self.ibtracs.download_csv()
                if not csv_content:
                    raise Exception("下载 IBTrACS 数据失败")

                # 2. 解析数据
                parsed = self.ibtracs.parse_csv(csv_content)
                typhoons = parsed.get("typhoons", [])

                # 3. 筛选年份范围
                typhoons = [
                    t for t in typhoons
                    if year_start <= t.get("year", 0) <= year_end
                ]

                print(f"[导入器] 解析到 {len(typhoons)} 个台风")

                # 4. 批量入库
                total_records = 0
                for typhoon_data in typhoons:
                    # 插入台风信息
                    await self._upsert_typhoon(session, typhoon_data)

                    # 插入实况路径
                    for point in typhoon_data.get("points", []):
                        await self._insert_live_point(session, point)
                        total_records += 1

                await session.commit()

                log.status = "success"
                log.records_count = total_records
                log.finished_at = datetime.utcnow()
                print(f"[导入器] 导入完成，共 {total_records} 条记录")

            except Exception as e:
                await session.rollback()
                log.status = "failed"
                log.error_msg = str(e)
                log.finished_at = datetime.utcnow()
                print(f"[导入器] 导入失败: {e}")

            finally:
                session.add(log)
                await session.commit()

    async def _upsert_typhoon(self, session, data: dict):
        """插入或更新台风基本信息"""
        from sqlalchemy import select

        tfbh = data.get("tfbh", "")
        result = await session.execute(
            select(TyphoonList).where(TyphoonList.tfbh == tfbh)
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.is_active = data.get("is_active", False)
            if data.get("start_time"):
                existing.start_time = data["start_time"]
            if data.get("end_time"):
                existing.end_time = data["end_time"]
        else:
            typhoon = TyphoonList(
                tfbh=tfbh,
                name=data.get("name", ""),
                name_en=data.get("name_en", data.get("ename", "")),
                year=data.get("year", 0),
                is_active=data.get("is_active", False),
                start_time=data.get("start_time"),
                end_time=data.get("end_time")
            )
            session.add(typhoon)

    async def _insert_live_point(self, session, data: dict):
        """插入实况路径点"""
        point = TyphoonLiveInfo(
            tfbh=data.get("tfbh", ""),
            lon=data.get("lon", 0),
            lat=data.get("lat", 0),
            wind_speed=data.get("wind_speed"),
            wind_grade=data.get("wind_grade"),
            pressure=data.get("pressure"),
            move_speed=data.get("move_speed"),
            move_dir=data.get("move_dir", ""),
            strong=data.get("strong", ""),
            circle7=data.get("circle7"),
            circle10=data.get("circle10"),
            circle12=data.get("circle12"),
            pass_time=data.get("pass_time"),
            data_source=data.get("data_source", "CMA")
        )
        session.add(point)

    async def _insert_forecast(self, session, data: dict):
        """插入预报数据"""
        forecast = TyphoonForecastInfo(
            tfbh=data.get("tfbh", ""),
            lon=data.get("lon", 0),
            lat=data.get("lat", 0),
            wind_speed=data.get("wind_speed"),
            wind_grade=data.get("wind_grade"),
            pressure=data.get("pressure"),
            move_speed=data.get("move_speed"),
            move_dir=data.get("move_dir", ""),
            strong=data.get("strong", ""),
            circle7=data.get("circle7"),
            circle10=data.get("circle10"),
            circle12=data.get("circle12"),
            forecast_hour=data.get("forecast_hour"),
            forecast_time=data.get("forecast_time"),
            base_time=data.get("base_time"),
            org=data.get("org", "CMA")
        )
        session.add(forecast)

    async def _insert_land_point(self, session, data: dict):
        """插入登陆点"""
        land = TyphoonLandInfo(
            tfbh=data.get("tfbh", ""),
            lon=data.get("lon", 0),
            lat=data.get("lat", 0),
            land_time=data.get("land_time"),
            land_position=data.get("land_position", ""),
            land_strength=data.get("land_strength", "")
        )
        session.add(land)

    async def close(self):
        """关闭所有采集器"""
        await self.cma.close()
        await self.jma.close()
        await self.ibtracs.close()
