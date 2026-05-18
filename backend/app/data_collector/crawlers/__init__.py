"""台风预报系统 - CMA 数据采集器"""
import httpx
import asyncio
from datetime import datetime
from typing import List, Optional
from bs4 import BeautifulSoup
import json
import re

from ...core.config import get_settings

settings = get_settings()


class CMADataCollector:
    """中国气象局台风数据采集器

    数据来源：中国台风网 (typhoon.org.cn)
    采集内容：台风列表、实况路径、预报数据、登陆点
    """

    # 中国台风网接口（公开接口，可能需要更新）
    BASE_URL = "http://typhoon.nmc.cn/weatherservice"

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.CRAWLER_TIMEOUT,
            headers={"User-Agent": settings.CRAWLER_USER_AGENT},
            follow_redirects=True
        )

    async def close(self):
        await self.client.aclose()

    async def get_typhoon_list(self, year: int) -> List[dict]:
        """获取指定年份的台风列表

        Returns:
            [{tfbh, name, name_en, year, start_time, end_time, is_active}]
        """
        try:
            # 尝试从 CMA 接口获取
            url = f"{self.BASE_URL}/typhoon/list"
            params = {"year": year}
            resp = await self.client.get(url, params=params)

            if resp.status_code == 200:
                data = resp.json()
                return self._parse_typhoon_list(data)

            return []
        except Exception as e:
            print(f"[CMA] 获取台风列表失败: {e}")
            return []

    async def get_typhoon_detail(self, tfbh: str) -> Optional[dict]:
        """获取台风详情（实况路径 + 预报数据 + 登陆点）

        Returns:
            {tfbh, live_points: [...], forecasts: [...], land_points: [...]}
        """
        try:
            url = f"{self.BASE_URL}/typhoon/detail"
            params = {"tfbh": tfbh}
            resp = await self.client.get(url, params=params)

            if resp.status_code == 200:
                data = resp.json()
                return self._parse_typhoon_detail(data)

            return None
        except Exception as e:
            print(f"[CMA] 获取台风详情失败: {e}")
            return None

    async def get_active_typhoons(self) -> List[dict]:
        """获取当前活跃台风列表"""
        try:
            url = f"{self.BASE_URL}/typhoon/active"
            resp = await self.client.get(url)

            if resp.status_code == 200:
                return resp.json().get("data", [])
            return []
        except Exception as e:
            print(f"[CMA] 获取活跃台风失败: {e}")
            return []

    def _parse_typhoon_list(self, data: dict) -> List[dict]:
        """解析台风列表数据"""
        results = []
        items = data.get("data", []) if isinstance(data, dict) else data

        for item in items:
            results.append({
                "tfbh": item.get("tfbh", ""),
                "name": item.get("name", ""),
                "name_en": item.get("ename", item.get("name_en", "")),
                "year": int(item.get("year", 0)),
                "start_time": item.get("start_time"),
                "end_time": item.get("end_time"),
                "is_active": item.get("is_current", False)
            })

        return results

    def _parse_typhoon_detail(self, data: dict) -> Optional[dict]:
        """解析台风详情数据"""
        if not data:
            return None

        info = data.get("typhoon", data)

        # 解析实况路径
        live_points = []
        for pt in info.get("live", []):
            live_points.append({
                "tfbh": info.get("tfbh", ""),
                "lon": float(pt.get("lon", 0)),
                "lat": float(pt.get("lat", 0)),
                "wind_speed": self._safe_float(pt.get("wind")),
                "wind_grade": self._safe_int(pt.get("grade")),
                "pressure": self._safe_float(pt.get("pressure")),
                "move_speed": self._safe_float(pt.get("move_speed")),
                "move_dir": pt.get("move_dir", ""),
                "strong": pt.get("strong", ""),
                "circle7": pt.get("radius7"),
                "circle10": pt.get("radius10"),
                "circle12": pt.get("radius12"),
                "pass_time": pt.get("time", pt.get("pass_time")),
                "data_source": "CMA"
            })

        # 解析预报数据
        forecasts = []
        for fc in info.get("forecast", []):
            org = fc.get("sets", fc.get("org", "CMA"))
            for pt in fc.get("points", []):
                forecasts.append({
                    "tfbh": info.get("tfbh", ""),
                    "lon": float(pt.get("lon", 0)),
                    "lat": float(pt.get("lat", 0)),
                    "wind_speed": self._safe_float(pt.get("wind")),
                    "wind_grade": self._safe_int(pt.get("grade")),
                    "pressure": self._safe_float(pt.get("pressure")),
                    "move_speed": self._safe_float(pt.get("move_speed")),
                    "move_dir": pt.get("move_dir", ""),
                    "strong": pt.get("strong", ""),
                    "forecast_hour": self._safe_int(pt.get("hour")),
                    "forecast_time": pt.get("forecast_time"),
                    "base_time": fc.get("base_time", fc.get("time")),
                    "org": org
                })

        # 解析登陆点
        land_points = []
        for lp in info.get("land", []):
            land_points.append({
                "tfbh": info.get("tfbh", ""),
                "lon": float(lp.get("lon", 0)),
                "lat": float(lp.get("lat", 0)),
                "land_time": lp.get("land_time", lp.get("time")),
                "land_position": lp.get("land_position", lp.get("position", "")),
                "land_strength": lp.get("strong", "")
            })

        return {
            "tfbh": info.get("tfbh", ""),
            "live_points": live_points,
            "forecasts": forecasts,
            "land_points": land_points
        }

    @staticmethod
    def _safe_float(val) -> Optional[float]:
        try:
            return float(val) if val is not None else None
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _safe_int(val) -> Optional[int]:
        try:
            return int(val) if val is not None else None
        except (ValueError, TypeError):
            return None


class JMADataCollector:
    """日本气象厅台风数据采集器

    数据来源：JMA RSMC Best Track Data
    """

    BASE_URL = "https://www.jma.go.jp/bosai/typhoon"

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.CRAWLER_TIMEOUT,
            headers={"User-Agent": settings.CRAWLER_USER_AGENT},
            follow_redirects=True
        )

    async def close(self):
        await self.client.aclose()

    async def get_active_typhoons(self) -> List[dict]:
        """获取活跃台风列表"""
        try:
            url = f"{self.BASE_URL}/list.json"
            resp = await self.client.get(url)
            if resp.status_code == 200:
                return resp.json()
            return []
        except Exception as e:
            print(f"[JMA] 获取活跃台风失败: {e}")
            return []


class IBTrACSImporter:
    """IBTrACS 历史数据导入器

    数据来源：NOAA IBTrACS
    URL: https://www.ncei.noaa.gov/products/international-best-track-archive
    """

    # IBTrACS 西太平洋数据 URL
    DOWNLOAD_URL = "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.WP.list.v04r01.csv"

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=120, follow_redirects=True)

    async def close(self):
        await self.client.aclose()

    async def download_csv(self) -> Optional[str]:
        """下载 IBTrACS 西太平洋 CSV 数据"""
        try:
            resp = await self.client.get(self.DOWNLOAD_URL)
            if resp.status_code == 200:
                return resp.text
            return None
        except Exception as e:
            print(f"[IBTrACS] 下载失败: {e}")
            return None

    def parse_csv(self, csv_content: str) -> dict:
        """解析 IBTrACS CSV 数据

        IBTrACS CSV 格式：
        - 前2行是表头
        - 每行包含: SID, SEASON, NUMBER, BASIN, SUBBASIN, NAME, ISO_TIME, NATURE, LAT, LON, WMO_WIND, WMO_PRES, ...

        Returns:
            {typhoons: [{tfbh, name, year, points: [...]}]}
        """
        import csv
        import io

        typhoons = {}
        current_sid = None

        reader = csv.DictReader(io.StringIO(csv_content), delimiter=',')

        for row in reader:
            # 跳过表头行
            sid = row.get("SID", "")
            if not sid or sid.startswith("SID"):
                continue

            season = row.get("SEASON", "")
            name = row.get("NAME", "UNKNOWN")
            basin = row.get("BASIN", "WP")
            lat = row.get("LAT", "")
            lon = row.get("LON", "")
            wind = row.get("WMO_WIND", "")
            pres = row.get("WMO_PRES", "")
            iso_time = row.get("ISO_TIME", "")
            nature = row.get("NATURE", "")

            if not lat or not lon:
                continue

            # 构建台风编号
            try:
                num = int(row.get("NUMBER", 0))
                tfbh = f"{season}{num:02d}"
            except (ValueError, TypeError):
                continue

            if tfbh not in typhoons:
                typhoons[tfbh] = {
                    "tfbh": tfbh,
                    "name": name if name != "NOT_NAMED" else f"未命名{tfbh}",
                    "name_en": name if name != "NOT_NAMED" else f"UNNAMED{tfbh}",
                    "year": int(season) if season else 0,
                    "is_active": False,
                    "points": []
                }

            typhoons[tfbh]["points"].append({
                "lon": float(lon),
                "lat": float(lat),
                "wind_speed": float(wind) if wind and wind != " " else None,
                "pressure": float(pres) if pres and pres != " " else None,
                "pass_time": iso_time,
                "strong": self._classify_strength(wind),
                "data_source": "IBTrACS"
            })

        return {"typhoons": list(typhoons.values())}

    @staticmethod
    def _classify_strength(wind_str: str) -> str:
        """根据风速分类台风强度"""
        try:
            wind = float(wind_str) if wind_str and wind_str.strip() else 0
        except (ValueError, TypeError):
            return "TD"

        if wind >= 51.0:
            return "SuperTY"
        elif wind >= 41.5:
            return "STY"
        elif wind >= 32.7:
            return "TY"
        elif wind >= 24.5:
            return "STS"
        elif wind >= 17.2:
            return "TS"
        else:
            return "TD"
