#!/usr/bin/env python3
"""
IBTrACS 历史数据导入脚本
从 NOAA 下载西太平洋台风最佳路径数据并导入 SQLite 开发数据库

用法:
  python3 scripts/import_ibtracs.py                    # 导入全部
  python3 scripts/import_ibtracs.py --year-start 2000  # 只导入2000年以后
  python3 scripts/import_ibtracs.py --year-start 2010 --year-end 2024
  python3 scripts/import_ibtracs.py --local ibtracs.csv  # 从本地CSV导入
"""
import argparse
import csv
import io
import os
import sqlite3
import sys
import urllib.request
from pathlib import Path
from typing import Optional

# IBTrACS 西太平洋 CSV 数据 URL
IBTRACS_URL = "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.WP.list.v04r01.csv"

# 本地路径
DB_PATH = Path(__file__).parent.parent / "database" / "typhoon_dev.db"

# 强度分类标准（基于风速，单位：节 → m/s 转换）
STORM_CLASS = {
    "TD":     (0,    17.2),   # 热带低压
    "TS":     (17.2, 24.5),   # 热带风暴
    "STS":    (24.5, 32.7),   # 强热带风暴
    "TY":     (32.7, 41.5),   # 台风
    "STY":    (41.5, 51.0),   # 强台风
    "SuperTY": (51.0, 999),   # 超强台风
}


def classify_strength(wind_ms: float) -> str:
    """根据风速分类台风强度"""
    for code, (lo, hi) in STORM_CLASS.items():
        if lo <= wind_ms < hi:
            return code
    return "TD"


def knots_to_ms(knots) -> Optional[float]:
    """节转 m/s"""
    try:
        return float(knots) * 0.514444
    except (ValueError, TypeError):
        return None


def hpa_to_float(val) -> Optional[float]:
    """安全转换气压值"""
    try:
        v = float(val)
        return v if 800 < v < 1100 else None
    except (ValueError, TypeError):
        return None


def download_csv(target_path: str) -> bool:
    """下载 IBTrACS CSV 文件"""
    print(f"正在下载 IBTrACS 数据...")
    print(f"URL: {IBTRACS_URL}")

    try:
        urllib.request.urlretrieve(IBTRACS_URL, target_path)
        size_mb = os.path.getsize(target_path) / 1024 / 1024
        print(f"下载完成: {target_path} ({size_mb:.1f} MB)")
        return True
    except Exception as e:
        print(f"下载失败: {e}")
        print("提示：可手动下载 CSV 文件后使用 --local 参数导入")
        return False


def parse_and_import(csv_path: str, db_path: str, year_start: int, year_end: int):
    """解析 CSV 并导入数据库"""
    print(f"解析 CSV 文件: {csv_path}")

    # 打开数据库
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # 确保 UTC_TIME 列存在（旧版数据库可能没有）
    # 不需要，我们用 ISO_TIME

    typhoon_count = 0
    point_count = 0
    skip_count = 0

    with open(csv_path, 'r', encoding='utf-8', errors='replace') as f:
        # IBTrACS CSV 前两行是表头
        # 第一行: 单位说明
        # 第二行: 字段名
        lines = f.readlines()

        if len(lines) < 3:
            print("CSV 文件格式错误：行数不足")
            conn.close()
            return

        # 解析表头（第2行，索引1）
        header_line = lines[1].strip()
        reader = csv.DictReader(io.StringIO('\n'.join(lines[1:])), delimiter=',')

        current_tfbh = None
        current_points = []

        for row in reader:
            try:
                sid = row.get("SID", "").strip()
                if not sid or sid == "SID":
                    continue

                season = row.get("SEASON", "").strip()
                number = row.get("NUMBER", "").strip()
                name = row.get("NAME", "").strip()
                iso_time = row.get("ISO_TIME", "").strip()
                nature = row.get("NATURE", "").strip()
                lat_str = row.get("LAT", "").strip()
                lon_str = row.get("LON", "").strip()
                wmo_wind = row.get("WMO_WIND", "").strip()   # 节
                wmo_pres = row.get("WMO_PRES", "").strip()     # hPa

                # 验证数据
                if not season or not number or not lat_str or not lon_str:
                    skip_count += 1
                    continue

                year = int(season)
                if year < year_start or year > year_end:
                    skip_count += 1
                    continue

                lat = float(lat_str)
                lon = float(lon_str)
                if lat < -90 or lat > 90 or lon < -180 or lon > 180:
                    skip_count += 1
                    continue

                # 风速转换（节 → m/s）
                wind_ms = knots_to_ms(wmo_wind) if wmo_wind and wmo_wind != " " else None
                pressure = hpa_to_float(wmo_pres) if wmo_pres and wmo_pres != " " else None

                # 构建台风编号
                try:
                    num = int(number)
                    tfbh = f"{year}{num:02d}"
                except ValueError:
                    skip_count += 1
                    continue

                # 当切换台风时，批量插入
                if tfbh != current_tfbh:
                    if current_tfbh and current_points:
                        _insert_typhoon_batch(conn, current_tfbh, current_name, current_year, current_points)
                        typhoon_count += 1
                        point_count += len(current_points)
                        if typhoon_count % 50 == 0:
                            print(f"  已导入 {typhoon_count} 个台风, {point_count} 个路径点...")
                            conn.commit()

                    current_tfbh = tfbh
                    current_name = name if name and name != "NOT_NAMED" else f"未命名{tfbh}"
                    current_year = year
                    current_points = []

                strong = classify_strength(wind_ms) if wind_ms else "TD"

                current_points.append({
                    "lon": round(lon, 2),
                    "lat": round(lat, 2),
                    "wind_speed": round(wind_ms, 1) if wind_ms else None,
                    "pressure": round(pressure, 1) if pressure else None,
                    "strong": strong,
                    "pass_time": iso_time,
                    "move_dir": "",
                    "move_speed": None,
                    "data_source": "IBTrACS"
                })

            except Exception as e:
                skip_count += 1
                continue

        # 插入最后一个台风
        if current_tfbh and current_points:
            _insert_typhoon_batch(conn, current_tfbh, current_name, current_year, current_points)
            typhoon_count += 1
            point_count += len(current_points)

        conn.commit()

        # 更新统计信息
        total_typhoons = conn.execute("SELECT COUNT(*) FROM typhoon_list").fetchone()[0]
        total_points = conn.execute("SELECT COUNT(*) FROM typhoon_live_info").fetchone()[0]

        conn.close()

        print(f"\n导入完成!")
        print(f"  本次导入: {typhoon_count} 个台风, {point_count} 个路径点")
        print(f"  跳过: {skip_count} 条无效记录")
        print(f"  数据库总计: {total_typhoons} 个台风, {total_points} 个路径点")


def _insert_typhoon_batch(conn, tfbh, name, year, points):
    """批量插入一个台风的数据"""
    # 台风基本信息
    existing = conn.execute("SELECT id FROM typhoon_list WHERE tfbh = ?", (tfbh,)).fetchone()
    if existing:
        # 已存在则更新
        conn.execute("""
            UPDATE typhoon_list SET is_active = 0,
                end_time = ?,
                min_pressure = (SELECT MIN(pressure) FROM typhoon_live_info WHERE tfbh = ? AND pressure IS NOT NULL),
                max_wind_speed = (SELECT MAX(wind_speed) FROM typhoon_live_info WHERE tfbh = ? AND wind_speed IS NOT NULL)
            WHERE tfbh = ?
        """, (points[-1]["pass_time"] if points else None, tfbh, tfbh, tfbh))
        return

    # 获取英文名（IBTrACS 的 NAME 字段就是英文名）
    name_en = name if name != f"未命名{tfbh}" else f"UNNAMED{tfbh}"

    # 计算最大风速和最低气压
    max_wind = max((p["wind_speed"] for p in points if p["wind_speed"]), default=None)
    min_pres = min((p["pressure"] for p in points if p["pressure"]), default=None)

    conn.execute("""
        INSERT OR IGNORE INTO typhoon_list
            (tfbh, name, name_en, year, is_active, start_time, end_time, min_pressure, max_wind_speed, landfall_count)
        VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, 0)
    """, (
        tfbh, name, name_en, year,
        points[0]["pass_time"] if points else None,
        points[-1]["pass_time"] if points else None,
        min_pres, max_wind
    ))

    # 批量插入路径点
    conn.executemany("""
        INSERT INTO typhoon_live_info
            (tfbh, lon, lat, wind_speed, wind_grade, pressure, move_speed, move_dir, strong, circle7, circle10, circle12, pass_time, data_source)
        VALUES (?, ?, ?, ?, NULL, ?, NULL, ?, ?, NULL, NULL, NULL, ?, ?)
    """, [
        (tfbh, p["lon"], p["lat"], p["wind_speed"], p["pressure"],
         p["move_dir"], p["strong"], p["pass_time"], p["data_source"])
        for p in points
    ])


def main():
    parser = argparse.ArgumentParser(description="IBTrACS 历史台风数据导入工具")
    parser.add_argument("--local", type=str, help="本地 CSV 文件路径（跳过下载）")
    parser.add_argument("--year-start", type=int, default=1945, help="起始年份（默认1945）")
    parser.add_argument("--year-end", type=int, default=2024, help="结束年份（默认2024）")
    parser.add_argument("--output", type=str, default=str(DB_PATH), help="数据库路径")
    args = parser.parse_args()

    if not Path(args.output).exists():
        print(f"数据库不存在: {args.output}")
        print("请先运行: python3 scripts/init_dev_db.py")
        sys.exit(1)

    if args.local:
        csv_path = args.local
        if not Path(csv_path).exists():
            print(f"CSV 文件不存在: {csv_path}")
            sys.exit(1)
    else:
        # 下载 CSV
        csv_path = str(Path(__file__).parent.parent / "database" / "ibtracs_wp.csv")
        if not Path(csv_path).exists():
            if not download_csv(csv_path):
                sys.exit(1)
        else:
            size_mb = os.path.getsize(csv_path) / 1024 / 1024
            print(f"使用缓存文件: {csv_path} ({size_mb:.1f} MB)")

    print(f"导入范围: {args.year_start} - {args.year_end}")
    print(f"目标数据库: {args.output}")
    print()

    parse_and_import(csv_path, args.output, args.year_start, args.year_end)


if __name__ == "__main__":
    main()