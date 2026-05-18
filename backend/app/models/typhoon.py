"""台风预报系统 - 数据模型"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, ForeignKey, Text
from geoalchemy2 import Geometry
from .db.database import Base


class TyphoonList(Base):
    """台风基本信息表"""
    __tablename__ = "typhoon_list"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tfbh = Column(String(12), unique=True, nullable=False, comment="台风编号")
    name = Column(String(32), nullable=False, comment="中文名称")
    name_en = Column(String(32), nullable=False, comment="英文名称")
    year = Column(Integer, nullable=False, comment="生成年份")
    is_active = Column(Boolean, default=False, comment="是否活动")
    start_time = Column(DateTime, comment="生成时间")
    end_time = Column(DateTime, comment="消亡时间")
    min_pressure = Column(Numeric(7, 1), comment="最低气压")
    max_wind_speed = Column(Numeric(5, 1), comment="最大风速")
    landfall_count = Column(Integer, default=0, comment="登陆次数")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TyphoonLiveInfo(Base):
    """台风实况路径表"""
    __tablename__ = "typhoon_live_info"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tfbh = Column(String(12), nullable=False, comment="台风编号")
    lon = Column(Numeric(8, 4), nullable=False, comment="经度")
    lat = Column(Numeric(7, 4), nullable=False, comment="纬度")
    geom = Column(Geometry("POINT", srid=4326), comment="空间点")
    wind_speed = Column(Numeric(5, 1), comment="风速")
    wind_grade = Column(Integer, comment="风力等级")
    pressure = Column(Numeric(7, 1), comment="气压")
    move_speed = Column(Numeric(5, 1), comment="移动速度")
    move_dir = Column(String(12), comment="移动方向")
    strong = Column(String(32), comment="强度")
    circle7 = Column(String(256), comment="七级风圈")
    circle10 = Column(String(256), comment="十级风圈")
    circle12 = Column(String(256), comment="十二级风圈")
    pass_time = Column(DateTime, nullable=False, comment="经过时间")
    data_source = Column(String(32), default="CMA", comment="���据来源")
    created_at = Column(DateTime, default=datetime.utcnow)


class TyphoonForecastInfo(Base):
    """台风预报数据表"""
    __tablename__ = "typhoon_forecast_info"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tfbh = Column(String(12), nullable=False, comment="台风编号")
    live_id = Column(Integer, ForeignKey("typhoon_live_info.id"), comment="关联实况ID")
    lon = Column(Numeric(8, 4), nullable=False, comment="预报经度")
    lat = Column(Numeric(7, 4), nullable=False, comment="预报纬度")
    geom = Column(Geometry("POINT", srid=4326), comment="空间点")
    wind_speed = Column(Numeric(5, 1), comment="预报风速")
    wind_grade = Column(Integer, comment="预报风力")
    pressure = Column(Numeric(7, 1), comment="预报气压")
    move_speed = Column(Numeric(5, 1), comment="预报移动速度")
    move_dir = Column(String(12), comment="预报移动方向")
    strong = Column(String(32), comment="预报强度")
    circle7 = Column(String(256), comment="七级风圈")
    circle10 = Column(String(256), comment="十级风圈")
    circle12 = Column(String(256), comment="十二级风圈")
    forecast_hour = Column(Integer, comment="预报时效")
    forecast_time = Column(DateTime, comment="预报目标时间")
    base_time = Column(DateTime, nullable=False, comment="起报时间")
    org = Column(String(32), nullable=False, comment="预报机构")
    created_at = Column(DateTime, default=datetime.utcnow)


class TyphoonLandInfo(Base):
    """台风登陆点表"""
    __tablename__ = "typhoon_land_info"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tfbh = Column(String(12), nullable=False, comment="台风编号")
    lon = Column(Numeric(8, 4), nullable=False, comment="登陆经度")
    lat = Column(Numeric(7, 4), nullable=False, comment="登陆纬度")
    geom = Column(Geometry("POINT", srid=4326), comment="空间点")
    land_time = Column(DateTime, comment="登陆时间")
    land_position = Column(String(64), comment="登陆位置")
    land_strength = Column(String(32), comment="登陆强度")
    created_at = Column(DateTime, default=datetime.utcnow)


class TyphoonForecastOrg(Base):
    """预报机构配置表"""
    __tablename__ = "typhoon_forecast_org"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(16), unique=True, nullable=False, comment="机构代码")
    name = Column(String(64), nullable=False, comment="机构全称")
    short_name = Column(String(32), comment="简称")
    color = Column(String(16), nullable=False, comment="颜色")
    line_style = Column(String(16), default="solid", comment="线型")
    sort_order = Column(Integer, default=0, comment="排序")
    is_enabled = Column(Boolean, default=True, comment="是否启用")


class TyphoonPowerLegend(Base):
    """台风强度图例表"""
    __tablename__ = "typhoon_power_legend"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(16), unique=True, nullable=False, comment="强度代码")
    label = Column(String(32), nullable=False, comment="显示文本")
    color = Column(String(16), nullable=False, comment="颜色")
    wind_min = Column(Numeric(5, 1), comment="风速下限")
    wind_max = Column(Numeric(5, 1), comment="风速上限")
    sort_order = Column(Integer, default=0)


class DataCollectionLog(Base):
    """数据采集日志表"""
    __tablename__ = "data_collection_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String(32), nullable=False, comment="数据源")
    task_type = Column(String(32), nullable=False, comment="任务类型")
    status = Column(String(16), nullable=False, comment="状态")
    records_count = Column(Integer, default=0, comment="记录数")
    error_msg = Column(Text, comment="错误信息")
    started_at = Column(DateTime, comment="开始时间")
    finished_at = Column(DateTime, comment="结束时间")
    created_at = Column(DateTime, default=datetime.utcnow)