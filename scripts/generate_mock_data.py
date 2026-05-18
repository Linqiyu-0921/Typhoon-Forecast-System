"""
台风预报系统 - 模拟数据生成器
用于开发和测试环境，生成逼真的台风数据
"""
import json
import math
import random
from datetime import datetime, timedelta
from typing import List, Optional


def generate_typhoon_track(
    start_lon: float = 140.0,
    start_lat: float = 12.0,
    move_dir: float = 300,  # 西北方向 (度)
    move_speed: float = 20.0,
    max_wind: float = 55.0,
    min_pressure: float = 920.0,
    hours: int = 144,
    interval: int = 6,
    intensify_hours: int = 48,
    peak_hours: int = 72
) -> List[dict]:
    """生成台风路径模拟数据

    模拟台风从热带低压发展到超强台风再减弱的过程
    """
    points = []
    lon = start_lon
    lat = start_lat
    current_wind = 15.0
    current_pressure = 1005.0

    for h in range(0, hours + 1, interval):
        # 强度变化模型：先增强后减弱
        if h < intensify_hours:
            # 快速增强阶段
            wind_factor = (h / intensify_hours) ** 0.8
        elif h < peak_hours:
            # 巅峰维持阶段
            wind_factor = 1.0
        else:
            # 减弱阶段
            decay_factor = (h - peak_hours) / (hours - peak_hours)
            wind_factor = max(0.3, 1.0 - decay_factor * 0.7)

        current_wind = min(max_wind, 15.0 + (max_wind - 15.0) * wind_factor)
        current_wind += random.uniform(-2, 2)
        current_pressure = 1010 - (1010 - min_pressure) * wind_factor
        current_pressure += random.uniform(-3, 3)

        # 移动方向逐渐偏北
        actual_dir = move_dir + (h / hours) * 30 + random.uniform(-5, 5)

        # 经纬度更新
        speed_deg = move_speed / 111.0  # 粗略转换
        lon -= speed_deg * math.cos(math.radians(actual_dir)) * (interval / 6)
        lat += speed_deg * math.sin(math.radians(actual_dir)) * (interval / 6)

        # 添加随机扰动
        lon += random.uniform(-0.1, 0.1)
        lat += random.uniform(-0.05, 0.05)

        # 强度分类
        strong = classify_strength(current_wind)

        # 风圈半径 (简化模型)
        circle7 = generate_wind_circle(current_wind, 7)
        circle10 = generate_wind_circle(current_wind, 10) if current_wind > 25 else None
        circle12 = generate_wind_circle(current_wind, 12) if current_wind > 35 else None

        point = {
            "lon": round(lon, 2),
            "lat": round(lat, 2),
            "wind_speed": round(current_wind, 1),
            "wind_grade": int(current_wind / 3),
            "pressure": round(current_pressure, 1),
            "move_speed": round(move_speed + random.uniform(-3, 3), 1),
            "move_dir": get_direction_text(actual_dir),
            "strong": strong,
            "circle7": json.dumps(circle7) if circle7 else None,
            "circle10": json.dumps(circle10) if circle10 else None,
            "circle12": json.dumps(circle12) if circle12 else None,
            "pass_time": (datetime(2024, 7, 15, 0, 0) + timedelta(hours=h)).isoformat(),
            "data_source": "SIMULATED"
        }
        points.append(point)

    return points


def classify_strength(wind_speed: float) -> str:
    if wind_speed >= 51.0:
        return "SuperTY"
    elif wind_speed >= 41.5:
        return "STY"
    elif wind_speed >= 32.7:
        return "TY"
    elif wind_speed >= 24.5:
        return "STS"
    elif wind_speed >= 17.2:
        return "TS"
    else:
        return "TD"


def generate_wind_circle(wind_speed: float, level: int) -> Optional[dict]:
    """生成风圈半径数据"""
    if level == 7:
        base = max(50, wind_speed * 3)
    elif level == 10:
        base = max(30, wind_speed * 1.5) if wind_speed > 25 else 0
    elif level == 12:
        base = max(20, wind_speed * 0.8) if wind_speed > 35 else 0
    else:
        return None

    if base <= 0:
        return None

    return {
        "ne": round(base * random.uniform(1.0, 1.3)),
        "se": round(base * random.uniform(0.8, 1.0)),
        "sw": round(base * random.uniform(0.7, 0.9)),
        "nw": round(base * random.uniform(0.8, 1.1))
    }


def get_direction_text(degrees: float) -> str:
    """角度转方向文字"""
    dirs = ["北", "东北北", "东北", "东北东", "东", "东南东", "东南", "东南南",
            "南", "西南南", "西南", "西南西", "西", "西北西", "西北", "西北北"]
    index = int((degrees % 360) / 22.5)
    return dirs[index % 16]


def generate_forecast_points(
    base_point: dict,
    org: str = "CMA",
    hours_ahead: List[int] = None
) -> List[dict]:
    """基于某实况点生成预报数据"""
    if hours_ahead is None:
        hours_ahead = [24, 48, 72, 96, 120]

    forecasts = []
    for h in hours_ahead:
        # 预报偏差随时效增大
        error_scale = h * 0.05
        forecasts.append({
            "lon": round(base_point["lon"] - h * 0.05 + random.uniform(-error_scale, error_scale), 2),
            "lat": round(base_point["lat"] + h * 0.03 + random.uniform(-error_scale * 0.7, error_scale * 0.7), 2),
            "wind_speed": round(base_point.get("wind_speed", 30) + random.uniform(-5, 5), 1),
            "wind_grade": None,
            "pressure": round(base_point.get("pressure", 960) + random.uniform(-10, 10), 1),
            "move_speed": round(base_point.get("move_speed", 20) + random.uniform(-3, 3), 1),
            "move_dir": base_point.get("move_dir", "西北"),
            "strong": classify_strength(base_point.get("wind_speed", 30)),
            "forecast_hour": h,
            "forecast_time": (datetime.fromisoformat(base_point["pass_time"]) + timedelta(hours=h)).isoformat(),
            "base_time": base_point["pass_time"],
            "org": org
        })

    return forecasts


def generate_mock_dataset() -> dict:
    """生成完整的模拟数据集

    包含多个台风的实况、预报、登陆点数据
    """
    typhoons = [
        {"tfbh": "202401", "name": "艾云尼", "name_en": "EWINIAR", "start_lon": 140.0, "start_lat": 10.5,
         "move_dir": 310, "max_wind": 42.0, "min_pressure": 960, "year": 2024},
        {"tfbh": "202402", "name": "马力斯", "name_en": "MALISI", "start_lon": 135.0, "start_lat": 14.0,
         "move_dir": 300, "max_wind": 55.0, "min_pressure": 930, "year": 2024},
        {"tfbh": "202403", "name": "格美", "name_en": "GAEMI", "start_lon": 142.0, "start_lat": 11.0,
         "move_dir": 295, "max_wind": 62.0, "min_pressure": 915, "year": 2024},
        {"tfbh": "202404", "name": "派比安", "name_en": "PRAPIROON", "start_lon": 128.0, "start_lat": 16.0,
         "move_dir": 320, "max_wind": 28.0, "min_pressure": 985, "year": 2024},
        {"tfbh": "202405", "name": "玛莉亚", "name_en": "MARIA", "start_lon": 148.0, "start_lat": 13.0,
         "move_dir": 280, "max_wind": 48.0, "min_pressure": 945, "year": 2024},
    ]

    dataset = {"typhoons": []}

    for t in typhoons:
        # 生成实况路径
        live_points = generate_typhoon_track(
            start_lon=t["start_lon"],
            start_lat=t["start_lat"],
            move_dir=t["move_dir"],
            max_wind=t["max_wind"],
            min_pressure=t["min_pressure"]
        )

        # 生成预报数据 (基于不同时效的实况点)
        forecasts = []
        orgs = ["CMA", "JMA", "JTWC"]
        for i, point in enumerate(live_points[::4]):  # 每24h一个起报点
            for org in orgs:
                fc = generate_forecast_points(point, org)
                forecasts.extend(fc)

        # 生成登陆点
        land_points = []
        if t["max_wind"] > 35:  # 强台风及以上才模拟登陆
            landing_idx = len(live_points) * 2 // 3
            if landing_idx < len(live_points):
                lp = live_points[landing_idx]
                land_points.append({
                    "lon": lp["lon"],
                    "lat": lp["lat"],
                    "land_time": lp["pass_time"],
                    "land_position": "模拟登陆点",
                    "land_strength": lp["strong"]
                })

        typhoon_data = {
            "info": {
                "tfbh": t["tfbh"],
                "name": t["name"],
                "name_en": t["name_en"],
                "year": t["year"],
                "is_active": t["tfbh"] == "202405",  # 最后一个为活跃台风
                "start_time": live_points[0]["pass_time"],
                "end_time": live_points[-1]["pass_time"] if t["tfbh"] != "202405" else None,
                "min_pressure": t["min_pressure"],
                "max_wind_speed": t["max_wind"],
                "landfall_count": len(land_points)
            },
            "live_points": live_points,
            "forecasts": forecasts,
            "land_points": land_points
        }

        dataset["typhoons"].append(typhoon_data)

    return dataset


if __name__ == "__main__":
    data = generate_mock_dataset()

    with open("/workspace/typhoon-forecast-system/database/mock_data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"生成模拟数据完成:")
    print(f"  台风数量: {len(data['typhoons'])}")
    for t in data['typhoons']:
        print(f"  - {t['info']['tfbh']} {t['info']['name']}: "
              f"{len(t['live_points'])} 实况点, {len(t['forecasts'])} 预报点, "
              f"{len(t['land_points'])} 登陆点")
