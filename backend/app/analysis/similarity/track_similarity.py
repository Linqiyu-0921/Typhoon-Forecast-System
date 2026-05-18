"""台风预报系统 - 深度分析模块"""
import numpy as np
from typing import List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class TrackPoint:
    """路径点"""
    lon: float
    lat: float
    time: Optional[str] = None
    wind_speed: Optional[float] = None
    pressure: Optional[float] = None


class TrackSimilarity:
    """台风路径相似性分析"""

    @staticmethod
    def haversine(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
        """计算两点间的球面距离 (km)"""
        R = 6371.0  # 地球半径 km
        lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
        c = 2 * np.arcsin(np.sqrt(a))
        return R * c

    @staticmethod
    def dtw_distance(track1: List[TrackPoint], track2: List[TrackPoint]) -> float:
        """DTW 动态时间规整距离

        允许路径长度不同，通过弹性匹配找到最优对齐
        """
        n, m = len(track1), len(track2)
        if n == 0 or m == 0:
            return float('inf')

        # 构建距离矩阵
        dtw_matrix = np.full((n + 1, m + 1), float('inf'))
        dtw_matrix[0, 0] = 0

        for i in range(1, n + 1):
            for j in range(1, m + 1):
                cost = TrackSimilarity.haversine(
                    track1[i - 1].lon, track1[i - 1].lat,
                    track2[j - 1].lon, track2[j - 1].lat
                )
                dtw_matrix[i, j] = cost + min(
                    dtw_matrix[i - 1, j],      # 插入
                    dtw_matrix[i, j - 1],       # 删除
                    dtw_matrix[i - 1, j - 1]    # 匹配
                )

        return dtw_matrix[n, m]

    @staticmethod
    def hausdorff_distance(track1: List[TrackPoint], track2: List[TrackPoint]) -> float:
        """Hausdorff 距离

        衡量两条路径之间的最大不匹配程度
        """
        def directed_hausdorff(t1, t2):
            return max(
                min(TrackSimilarity.haversine(p1.lon, p1.lat, p2.lon, p2.lat) for p2 in t2)
                for p1 in t1
            )

        d1 = directed_hausdorff(track1, track2)
        d2 = directed_hausdorff(track2, track1)
        return max(d1, d2)

    @staticmethod
    def frechet_distance(track1: List[TrackPoint], track2: List[TrackPoint]) -> float:
        """离散 Fréchet 距离

        考虑路径点顺序的"狗绳距离"
        """
        n, m = len(track1), len(track2)
        if n == 0 or m == 0:
            return float('inf')

        ca = np.full((n, m), -1.0)

        def _c(i, j):
            if ca[i, j] > -1:
                return ca[i, j]

            d = TrackSimilarity.haversine(
                track1[i].lon, track1[i].lat,
                track2[j].lon, track2[j].lat
            )

            if i == 0 and j == 0:
                ca[i, j] = d
            elif i > 0 and j == 0:
                ca[i, j] = max(_c(i - 1, 0), d)
            elif i == 0 and j > 0:
                ca[i, j] = max(_c(0, j - 1), d)
            else:
                ca[i, j] = max(min(_c(i - 1, j), _c(i - 1, j - 1), _c(i, j - 1)), d)

            return ca[i, j]

        return _c(n - 1, m - 1)

    @staticmethod
    def combined_similarity(
        track1: List[TrackPoint],
        track2: List[TrackPoint],
        weights: dict = None
    ) -> dict:
        """综合相似性评估

        Args:
            track1: 源路径
            track2: 目标路径
            weights: 各指标权重 {"dtw": 0.4, "hausdorff": 0.3, "frechet": 0.3}

        Returns:
            {dtw_score, hausdorff_score, frechet_score, combined_score, similarity}
        """
        if weights is None:
            weights = {"dtw": 0.4, "hausdorff": 0.3, "frechet": 0.3}

        dtw = TrackSimilarity.dtw_distance(track1, track2)
        haus = TrackSimilarity.hausdorff_distance(track1, track2)
        fret = TrackSimilarity.frechet_distance(track1, track2)

        # 归一化到 0-1 (使用 sigmoid 变换)
        max_dist = 5000.0  # 西太平洋最大可能距离
        dtw_norm = 1.0 / (1.0 + np.exp(-(dtw / max_dist - 0.5) * 10))
        haus_norm = 1.0 / (1.0 + np.exp(-(haus / max_dist - 0.5) * 10))
        fret_norm = 1.0 / (1.0 + np.exp(-(fret / max_dist - 0.5) * 10))

        combined = (
            weights.get("dtw", 0.4) * dtw_norm +
            weights.get("hausdorff", 0.3) * haus_norm +
            weights.get("frechet", 0.3) * fret_norm
        )

        similarity = round((1.0 - combined) * 100, 2)

        return {
            "dtw_score": round(dtw, 2),
            "hausdorff_score": round(haus, 2),
            "frechet_score": round(fret, 2),
            "combined_score": round(combined, 4),
            "similarity": max(0, similarity)
        }


class LandfallProbability:
    """登陆概率热力图生成"""

    @staticmethod
    def compute_kde_heatmap(
        tracks: List[List[TrackPoint]],
        grid_resolution: float = 1.0,
        bounds: Tuple[float, float, float, float] = (100, 5, 145, 45),
        bandwidth: float = 2.0
    ) -> List[dict]:
        """基于核密度估计生成登陆概率热力图

        Args:
            tracks: 多条台风路径
            grid_resolution: 网格分辨率(度)
            bounds: (lon_min, lat_min, lon_max, lat_max)
            bandwidth: KDE 带宽

        Returns:
            [{grid_lon, grid_lat, probability, sample_count}]
        """
        from scipy.stats import gaussian_kde

        # 收集所有登陆点（简化：取路径最后一个点或实际登陆点）
        all_lons = []
        all_lats = []
        for track in tracks:
            if track:
                all_lons.append(track[-1].lon)
                all_lats.append(track[-1].lat)

        if len(all_lons) < 3:
            return []

        # KDE 估计
        values = np.vstack([all_lons, all_lats])
        try:
            kde = gaussian_kde(values, bw_method=bandwidth / len(all_lons) ** 0.5)
        except Exception:
            return []

        # 生成网格
        lon_min, lat_min, lon_max, lat_max = bounds
        lons = np.arange(lon_min, lon_max, grid_resolution)
        lats = np.arange(lat_min, lat_max, grid_resolution)
        grid_lon, grid_lat = np.meshgrid(lons, lats)

        # 计算概率密度
        positions = np.vstack([grid_lon.ravel(), grid_lat.ravel()])
        density = kde(positions).reshape(grid_lon.shape)

        # 归一化
        density = density / density.max() if density.max() > 0 else density

        # 转换结果
        results = []
        for i in range(len(lats)):
            for j in range(len(lons)):
                if density[i, j] > 0.01:
                    results.append({
                        "grid_lon": round(float(grid_lon[i, j]), 2),
                        "grid_lat": round(float(grid_lat[i, j]), 2),
                        "probability": round(float(density[i, j]), 4),
                        "sample_count": len(all_lons)
                    })

        return results


class ForecastAccuracy:
    """预报偏差统计"""

    @staticmethod
    def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
        """球面距离 (km)"""
        R = 6371.0
        lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
        return R * 2 * np.arcsin(np.sqrt(a))

    @staticmethod
    def compute_accuracy_stats(
        forecast_points: List[dict],
        actual_points: List[dict]
    ) -> dict:
        """计算预报偏差统计

        Returns:
            {
                mean_error: 平均距离误差(km),
                by_hour: {24: {mean, min, max, count}, ...},
                by_org: {CMA: {mean, count}, ...}
            }
        """
        errors = []

        for fp in forecast_points:
            # 找到对应时效的实况点
            for ap in actual_points:
                if fp.get("forecast_time") and ap.get("pass_time"):
                    if abs((fp["forecast_time"] - ap["pass_time"]).total_seconds()) < 3600:
                        dist = ForecastAccuracy.haversine_km(
                            fp["lon"], fp["lat"], ap["lon"], ap["lat"]
                        )
                        errors.append({
                            "org": fp.get("org", "UNKNOWN"),
                            "forecast_hour": fp.get("forecast_hour", 0),
                            "distance_km": dist,
                            "wind_error": abs(fp.get("wind_speed", 0) - ap.get("wind_speed", 0)) if fp.get("wind_speed") and ap.get("wind_speed") else None,
                            "pressure_error": abs(fp.get("pressure", 0) - ap.get("pressure", 0)) if fp.get("pressure") and ap.get("pressure") else None,
                        })
                        break

        if not errors:
            return {"mean_error": 0, "by_hour": {}, "by_org": {}}

        # 按时效分组
        by_hour = {}
        for e in errors:
            h = e["forecast_hour"]
            if h not in by_hour:
                by_hour[h] = {"distances": [], "count": 0}
            by_hour[h]["distances"].append(e["distance_km"])
            by_hour[h]["count"] += 1

        for h in by_hour:
            dists = by_hour[h]["distances"]
            by_hour[h] = {
                "mean": round(np.mean(dists), 2),
                "min": round(np.min(dists), 2),
                "max": round(np.max(dists), 2),
                "std": round(np.std(dists), 2),
                "count": len(dists)
            }

        # 按机构分组
        by_org = {}
        for e in errors:
            org = e["org"]
            if org not in by_org:
                by_org[org] = {"distances": [], "count": 0}
            by_org[org]["distances"].append(e["distance_km"])
            by_org[org]["count"] += 1

        for org in by_org:
            dists = by_org[org]["distances"]
            by_org[org] = {
                "mean": round(np.mean(dists), 2),
                "std": round(np.std(dists), 2),
                "count": len(dists)
            }

        all_dists = [e["distance_km"] for e in errors]
        return {
            "mean_error": round(np.mean(all_dists), 2),
            "by_hour": by_hour,
            "by_org": by_org,
            "total_samples": len(errors)
        }
