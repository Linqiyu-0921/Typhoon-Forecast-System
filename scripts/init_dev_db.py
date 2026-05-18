"""
台风预报系统 - SQLite 开发数据加载器
无需安装 PostgreSQL，使用 SQLite 快速启动开发环境
"""
import json
import sqlite3
import os
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "database" / "typhoon_dev.db"
MOCK_DATA_PATH = Path(__file__).parent.parent / "database" / "mock_data.json"


def create_tables(conn: sqlite3.Connection):
    """创建 SQLite 表（简化版，无 PostGIS 扩展）"""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS typhoon_list (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tfbh TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            name_en TEXT NOT NULL,
            year INTEGER NOT NULL,
            is_active INTEGER DEFAULT 0,
            start_time TEXT,
            end_time TEXT,
            min_pressure REAL,
            max_wind_speed REAL,
            landfall_count INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS typhoon_live_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tfbh TEXT NOT NULL,
            lon REAL NOT NULL,
            lat REAL NOT NULL,
            wind_speed REAL,
            wind_grade INTEGER,
            pressure REAL,
            move_speed REAL,
            move_dir TEXT,
            strong TEXT,
            circle7 TEXT,
            circle10 TEXT,
            circle12 TEXT,
            pass_time TEXT NOT NULL,
            data_source TEXT DEFAULT 'CMA',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS typhoon_forecast_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tfbh TEXT NOT NULL,
            lon REAL NOT NULL,
            lat REAL NOT NULL,
            wind_speed REAL,
            wind_grade INTEGER,
            pressure REAL,
            move_speed REAL,
            move_dir TEXT,
            strong TEXT,
            circle7 TEXT,
            circle10 TEXT,
            circle12 TEXT,
            forecast_hour INTEGER,
            forecast_time TEXT,
            base_time TEXT NOT NULL,
            org TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS typhoon_land_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tfbh TEXT NOT NULL,
            lon REAL NOT NULL,
            lat REAL NOT NULL,
            land_time TEXT,
            land_position TEXT,
            land_strength TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS typhoon_forecast_org (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            short_name TEXT,
            color TEXT NOT NULL,
            line_style TEXT DEFAULT 'solid',
            sort_order INTEGER DEFAULT 0,
            is_enabled INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS typhoon_power_legend (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            label TEXT NOT NULL,
            color TEXT NOT NULL,
            wind_min REAL,
            wind_max REAL,
            sort_order INTEGER DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_live_tfbh ON typhoon_live_info(tfbh);
        CREATE INDEX IF NOT EXISTS idx_live_time ON typhoon_live_info(pass_time);
        CREATE INDEX IF NOT EXISTS idx_forecast_tfbh ON typhoon_forecast_info(tfbh);
        CREATE INDEX IF NOT EXISTS idx_forecast_org ON typhoon_forecast_info(org);
        CREATE INDEX IF NOT EXISTS idx_land_tfbh ON typhoon_land_info(tfbh);
    """)
    conn.commit()


def seed_reference_data(conn: sqlite3.Connection):
    """插入参考数据（机构、图例）"""
    # 预报机构
    conn.executemany("""
        INSERT OR IGNORE INTO typhoon_forecast_org (code, name, short_name, color, line_style, sort_order)
        VALUES (?, ?, ?, ?, ?, ?)
    """, [
        ("CMA", "中国气象局", "中国", "#e5000e", "solid", 1),
        ("JMA", "日本气象厅", "日本", "#1a73e8", "solid", 2),
        ("JTWC", "美国联合台风警报中心", "JTWC", "#3187d6", "dashed", 3),
        ("HK", "香港天文台", "中国香港", "#6533b5", "solid", 4),
        ("TW", "台湾气象部门", "中国台湾", "#1f46b0", "solid", 5),
        ("KMA", "韩国气象厅", "韩国", "#41c1f6", "dashed", 6),
    ])

    # 强度图例
    conn.executemany("""
        INSERT OR IGNORE INTO typhoon_power_legend (code, label, color, wind_min, wind_max, sort_order)
        VALUES (?, ?, ?, ?, ?, ?)
    """, [
        ("TD", "热带低压", "#00ff00", 10.8, 17.1, 1),
        ("TS", "热带风暴", "#00bfff", 17.2, 24.4, 2),
        ("STS", "强热带风暴", "#ffff00", 24.5, 32.6, 3),
        ("TY", "台风", "#ff9900", 32.7, 41.4, 4),
        ("STY", "强台风", "#ff3300", 41.5, 50.9, 5),
        ("SuperTY", "超强台风", "#cc00ff", 51.0, 999.0, 6),
    ])

    conn.commit()


def load_mock_data(conn: sqlite3.Connection):
    """加载模拟数据"""
    if not MOCK_DATA_PATH.exists():
        print(f"模拟数据文件不存在: {MOCK_DATA_PATH}")
        return

    with open(MOCK_DATA_PATH, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    for typhoon in dataset.get("typhoons", []):
        info = typhoon["info"]

        # 插入台风基本信息
        conn.execute("""
            INSERT OR REPLACE INTO typhoon_list
                (tfbh, name, name_en, year, is_active, start_time, end_time, min_pressure, max_wind_speed, landfall_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            info["tfbh"], info["name"], info["name_en"], info["year"],
            1 if info.get("is_active") else 0,
            info.get("start_time"), info.get("end_time"),
            info.get("min_pressure"), info.get("max_wind_speed"),
            info.get("landfall_count", 0)
        ))

        # 批量插入实况路径
        conn.executemany("""
            INSERT INTO typhoon_live_info
                (tfbh, lon, lat, wind_speed, wind_grade, pressure, move_speed, move_dir, strong, circle7, circle10, circle12, pass_time, data_source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (info["tfbh"], p["lon"], p["lat"], p.get("wind_speed"), p.get("wind_grade"),
             p.get("pressure"), p.get("move_speed"), p.get("move_dir"), p.get("strong"),
             p.get("circle7"), p.get("circle10"), p.get("circle12"),
             p["pass_time"], p.get("data_source", "SIMULATED"))
            for p in typhoon["live_points"]
        ])

        # 批量插入预报数据
        conn.executemany("""
            INSERT INTO typhoon_forecast_info
                (tfbh, lon, lat, wind_speed, wind_grade, pressure, move_speed, move_dir, strong, circle7, circle10, circle12, forecast_hour, forecast_time, base_time, org)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (info["tfbh"], p["lon"], p["lat"], p.get("wind_speed"), p.get("wind_grade"),
             p.get("pressure"), p.get("move_speed"), p.get("move_dir"), p.get("strong"),
             p.get("circle7"), p.get("circle10"), p.get("circle12"),
             p.get("forecast_hour"), p.get("forecast_time"), p["base_time"], p["org"])
            for p in typhoon["forecasts"]
        ])

        # 批量插入登陆点
        if typhoon["land_points"]:
            conn.executemany("""
                INSERT INTO typhoon_land_info (tfbh, lon, lat, land_time, land_position, land_strength)
                VALUES (?, ?, ?, ?, ?, ?)
            """, [
                (info["tfbh"], p["lon"], p["lat"], p.get("land_time"),
                 p.get("land_position"), p.get("land_strength"))
                for p in typhoon["land_points"]
            ])

    conn.commit()

    # 统计
    cursor = conn.execute("SELECT COUNT(*) FROM typhoon_list")
    typhoon_count = cursor.fetchone()[0]
    cursor = conn.execute("SELECT COUNT(*) FROM typhoon_live_info")
    live_count = cursor.fetchone()[0]
    cursor = conn.execute("SELECT COUNT(*) FROM typhoon_forecast_info")
    forecast_count = cursor.fetchone()[0]

    print(f"模拟数据加载完成:")
    print(f"  台风: {typhoon_count} 条")
    print(f"  实况点: {live_count} 条")
    print(f"  预报点: {forecast_count} 条")


def main():
    """初始化开发数据库"""
    if DB_PATH.exists():
        os.remove(DB_PATH)
        print(f"已删除旧数据库: {DB_PATH}")

    conn = sqlite3.connect(str(DB_PATH))
    try:
        create_tables(conn)
        seed_reference_data(conn)
        load_mock_data(conn)
        print(f"\n开发数据库创建成功: {DB_PATH}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
