-- ============================================================
-- WebGIS 台风预报系统 - 数据库初始化脚本
-- 技术栈: PostgreSQL 15 + PostGIS 3.4
-- ============================================================

-- 启用 PostGIS 扩展
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- 模糊搜索

-- ============================================================
-- 1. 台风基本信息表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_list CASCADE;
CREATE TABLE public.typhoon_list (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL UNIQUE,       -- 台风编号 (如 202401)
    name            VARCHAR(32) NOT NULL,              -- 中文名称
    name_en         VARCHAR(32) NOT NULL,              -- 英文名称
    year            INTEGER NOT NULL,                  -- 生成年份
    is_active       BOOLEAN DEFAULT FALSE,             -- 是否活动
    start_time      TIMESTAMP,                         -- 生成时间
    end_time        TIMESTAMP,                         -- 消亡时间
    min_pressure    NUMERIC(7,1),                      -- 最低气压 (hPa)
    max_wind_speed  NUMERIC(5,1),                      -- 最大风速 (m/s)
    landfall_count  INTEGER DEFAULT 0,                 -- 登陆次数
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_typhoon_list_year ON public.typhoon_list(year);
CREATE INDEX idx_typhoon_list_active ON public.typhoon_list(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_typhoon_list_tfbh ON public.typhoon_list(tfbh);

COMMENT ON TABLE public.typhoon_list IS '台风基本信息表';
COMMENT ON COLUMN public.typhoon_list.tfbh IS '台风编号，4位年份+2位序号';
COMMENT ON COLUMN public.typhoon_list.is_active IS '是否为当前活动台风';

-- ============================================================
-- 2. 台风实况路径表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_live_info CASCADE;
CREATE TABLE public.typhoon_live_info (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL,              -- 台风编号
    lon             NUMERIC(8,4) NOT NULL,             -- 经度
    lat             NUMERIC(7,4) NOT NULL,             -- 纬度
    geom            GEOMETRY(POINT, 4326),             -- 空间点
    wind_speed      NUMERIC(5,1),                      -- 风速 (m/s)
    wind_grade      INTEGER,                           -- 风力等级
    pressure        NUMERIC(7,1),                      -- 大气压强 (hPa)
    move_speed      NUMERIC(5,1),                      -- 移动速度 (km/h)
    move_dir        VARCHAR(12),                       -- 移动方向
    strong          VARCHAR(32),                       -- 台风强度
    circle7         VARCHAR(256),                      -- 七级风圈 JSON
    circle10        VARCHAR(256),                      -- 十级风圈 JSON
    circle12        VARCHAR(256),                      -- 十二级风圈 JSON
    pass_time       TIMESTAMP NOT NULL,                -- 经过时间
    data_source     VARCHAR(32) DEFAULT 'CMA',         -- 数据来源
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_live_tfbh ON public.typhoon_live_info(tfbh);
CREATE INDEX idx_live_time ON public.typhoon_live_info(pass_time);
CREATE INDEX idx_live_strong ON public.typhoon_live_info(strong);
CREATE INDEX idx_live_geom ON public.typhoon_live_info USING GIST(geom);

COMMENT ON TABLE public.typhoon_live_info IS '台风实况路径表';
COMMENT ON COLUMN public.typhoon_live_info.circle7 IS '七级风圈JSON，格式: {"ne":70,"se":60,"sw":50,"nw":60}';

-- ============================================================
-- 3. 台风预报数据表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_forecast_info CASCADE;
CREATE TABLE public.typhoon_forecast_info (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL,              -- 台风编号
    live_id         INTEGER,                           -- 关联实况记录ID
    lon             NUMERIC(8,4) NOT NULL,             -- 预报经度
    lat             NUMERIC(7,4) NOT NULL,             -- 预报纬度
    geom            GEOMETRY(POINT, 4326),             -- 空间点
    wind_speed      NUMERIC(5,1),                      -- 预报风速
    wind_grade      INTEGER,                           -- 预报风力等级
    pressure        NUMERIC(7,1),                      -- 预报气压
    move_speed      NUMERIC(5,1),                      -- 预报移动速度
    move_dir        VARCHAR(12),                       -- 预报移动方向
    strong          VARCHAR(32),                       -- 预报强度
    circle7         VARCHAR(256),                      -- 七级风圈
    circle10        VARCHAR(256),                      -- 十级风圈
    circle12        VARCHAR(256),                      -- 十二级风圈
    forecast_hour   INTEGER,                           -- 预报时效 (小时)
    forecast_time   TIMESTAMP,                         -- 预报目标时间
    base_time       TIMESTAMP NOT NULL,                -- 预报起报时间
    org             VARCHAR(32) NOT NULL,              -- 预报机构
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_forecast_tfbh ON public.typhoon_forecast_info(tfbh);
CREATE INDEX idx_forecast_org ON public.typhoon_forecast_info(org);
CREATE INDEX idx_forecast_base ON public.typhoon_forecast_info(base_time);
CREATE INDEX idx_forecast_geom ON public.typhoon_forecast_info USING GIST(geom);

COMMENT ON TABLE public.typhoon_forecast_info IS '台风多机构预报数据表';

-- ============================================================
-- 4. 台风登陆点表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_land_info CASCADE;
CREATE TABLE public.typhoon_land_info (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL,              -- 台风编号
    lon             NUMERIC(8,4) NOT NULL,             -- 登陆经度
    lat             NUMERIC(7,4) NOT NULL,             -- 登陆纬度
    geom            GEOMETRY(POINT, 4326),             -- 空间点
    land_time       TIMESTAMP,                         -- 登陆时间
    land_position   VARCHAR(64),                       -- 登陆位置描述
    land_strength   VARCHAR(32),                       -- 登陆强度
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_land_tfbh ON public.typhoon_land_info(tfbh);
CREATE INDEX idx_land_geom ON public.typhoon_land_info USING GIST(geom);

COMMENT ON TABLE public.typhoon_land_info IS '台风登陆点信息表';

-- ============================================================
-- 5. 预报机构配置表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_forecast_org CASCADE;
CREATE TABLE public.typhoon_forecast_org (
    id              SERIAL PRIMARY KEY,
    code            VARCHAR(16) NOT NULL UNIQUE,       -- 机构代码 (CMA/JMA/JTWC等)
    name            VARCHAR(64) NOT NULL,              -- 机构全称
    short_name      VARCHAR(32),                       -- 简称
    color           VARCHAR(16) NOT NULL,              -- 展示颜色 (hex)
    line_style      VARCHAR(16) DEFAULT 'solid',       -- 线型 (solid/dashed)
    sort_order      INTEGER DEFAULT 0,                 -- 排序
    is_enabled      BOOLEAN DEFAULT TRUE               -- 是否启用
);

-- 初始化预报机构数据
INSERT INTO public.typhoon_forecast_org (code, name, short_name, color, line_style, sort_order) VALUES
('CMA',   '中国气象局',             '中国',     '#e5000e', 'solid',  1),
('JMA',   '日本气象厅',             '日本',     '#1a73e8', 'solid',  2),
('JTWC',  '美国联合台风警报中心',   'JTWC',     '#3187d6', 'dashed', 3),
('HK',    '香港天文台',             '中国香港', '#6533b5', 'solid',  4),
('TW',    '台湾气象部门',           '中国台湾', '#1f46b0', 'solid',  5),
('KMA',   '韩国气象厅',             '韩国',     '#41c1f6', 'dashed', 6),
('PAGASA','菲律宾大气地球物理和天文服务管理局', '菲律宾', '#000000', 'dashed', 7);

COMMENT ON TABLE public.typhoon_forecast_org IS '预报机构配置表';

-- ============================================================
-- 6. 台风强度图例表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_power_legend CASCADE;
CREATE TABLE public.typhoon_power_legend (
    id              SERIAL PRIMARY KEY,
    code            VARCHAR(16) NOT NULL UNIQUE,       -- 强度代码
    label           VARCHAR(32) NOT NULL,              -- 显示文本
    color           VARCHAR(16) NOT NULL,              -- 颜色
    wind_min        NUMERIC(5,1),                      -- 风速下限
    wind_max        NUMERIC(5,1),                      -- 风速上限
    sort_order      INTEGER DEFAULT 0
);

INSERT INTO public.typhoon_power_legend (code, label, color, wind_min, wind_max, sort_order) VALUES
('TD',    '热带低压',     '#00ff00', 10.8, 17.1,  1),
('TS',    '热带风暴',     '#00bfff', 17.2, 24.4,  2),
('STS',   '强热带风暴',   '#ffff00', 24.5, 32.6,  3),
('TY',    '台风',         '#ff9900', 32.7, 41.4,  4),
('STY',   '强台风',       '#ff3300', 41.5, 50.9,  5),
('SuperTY','超强台风',    '#cc00ff', 51.0, 999.0,  6);

COMMENT ON TABLE public.typhoon_power_legend IS '台风强度图例配置';

-- ============================================================
-- 7. 集合预报概率圆锥表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_forecast_ensemble CASCADE;
CREATE TABLE public.typhoon_forecast_ensemble (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL,
    base_time       TIMESTAMP NOT NULL,                -- 起报时间
    forecast_hour   INTEGER NOT NULL,                  -- 预报时效
    lon             NUMERIC(8,4) NOT NULL,             -- 圆心经度
    lat             NUMERIC(7,4) NOT NULL,             -- 圆心纬度
    radius_50       NUMERIC(7,1),                      -- 50%概率圆半径(km)
    radius_70       NUMERIC(7,1),                      -- 70%概率圆半径(km)
    radius_90       NUMERIC(7,1),                      -- 90%概率圆半径(km)
    geom            GEOMETRY(POLYGON, 4326),           -- 概率多边形
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ensemble_tfbh ON public.typhoon_forecast_ensemble(tfbh);
CREATE INDEX idx_ensemble_base ON public.typhoon_forecast_ensemble(base_time);

-- ============================================================
-- 8. 历史台风路径档案表（用于相似性分析）
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_history_archive CASCADE;
CREATE TABLE public.typhoon_history_archive (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL,
    name            VARCHAR(32),
    year            INTEGER NOT NULL,
    path_geom       GEOMETRY(LINESTRING, 4326),        -- 完整路径线
    start_lon       NUMERIC(8,4),                      -- 起始经度
    start_lat       NUMERIC(7,4),                      -- 起始纬度
    start_month     INTEGER,                           -- 生成月份
    max_wind        NUMERIC(5,1),                      -- 最大风速
    min_pressure    NUMERIC(7,1),                      -- 最低气压
    landfall_coast  VARCHAR(64),                       -- 登陆海岸区域
    month_start     INTEGER,                           -- 活跃起始月
    month_end       INTEGER,                           -- 活跃结束月
    path_vector     VECTOR(128),                       -- 路径特征向量 (pgvector)
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_history_year ON public.typhoon_history_archive(year);
CREATE INDEX idx_history_month ON public.typhoon_history_archive(start_month);
CREATE INDEX idx_history_path ON public.typhoon_history_archive USING GIST(path_geom);

COMMENT ON TABLE public.typhoon_history_archive IS '历史台风路径档案，用于相似性分析';

-- ============================================================
-- 9. 相似性分析结果表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_similarity_result CASCADE;
CREATE TABLE public.typhoon_similarity_result (
    id              SERIAL PRIMARY KEY,
    source_tfbh     VARCHAR(12) NOT NULL,              -- 源台风编号
    target_tfbh     VARCHAR(12) NOT NULL,              -- 匹配台风编号
    target_name     VARCHAR(32),                       -- 匹配台风名称
    target_year     INTEGER,                           -- 匹配台风年份
    dtw_score       NUMERIC(8,4),                      -- DTW距离
    hausdorff_score NUMERIC(8,4),                      -- Hausdorff距离
    frechet_score   NUMERIC(8,4),                      -- Fréchet距离
    combined_score  NUMERIC(8,4),                      -- 综合得分
    similarity      NUMERIC(5,2),                      -- 相似度百分比
    analysis_time   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_sim_source ON public.typhoon_similarity_result(source_tfbh);

-- ============================================================
-- 10. 登陆概率网格表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_landfall_probability CASCADE;
CREATE TABLE public.typhoon_landfall_probability (
    id              SERIAL PRIMARY KEY,
    grid_lon        NUMERIC(8,4) NOT NULL,             -- 网格经度
    grid_lat        NUMERIC(7,4) NOT NULL,             -- 网格纬度
    geom            GEOMETRY(POINT, 4326),             -- 网格中心点
    probability     NUMERIC(5,4),                      -- 登陆概率 0~1
    sample_count    INTEGER,                           -- 样本数
    month           INTEGER,                           -- 月份
    source_tfbh     VARCHAR(12),                       -- 关联台风（可选）
    computed_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_landfall_prob_geom ON public.typhoon_landfall_probability USING GIST(geom);
CREATE INDEX idx_landfall_prob_month ON public.typhoon_landfall_probability(month);

-- ============================================================
-- 11. 预报偏差统计表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_forecast_accuracy CASCADE;
CREATE TABLE public.typhoon_forecast_accuracy (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL,
    org             VARCHAR(32) NOT NULL,              -- 预报机构
    forecast_hour   INTEGER NOT NULL,                  -- 预报时效
    base_time       TIMESTAMP NOT NULL,
    forecast_lon    NUMERIC(8,4),                      -- 预报经度
    forecast_lat    NUMERIC(7,4),                      -- 预报纬度
    actual_lon      NUMERIC(8,4),                      -- 实况经度
    actual_lat      NUMERIC(7,4),                      -- 实况纬度
    distance_km     NUMERIC(8,2),                      -- 距离误差(km)
    wind_error      NUMERIC(5,1),                      -- 风速误差(m/s)
    pressure_error  NUMERIC(7,1),                      -- 气压误差(hPa)
    computed_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_accuracy_tfbh ON public.typhoon_forecast_accuracy(tfbh);
CREATE INDEX idx_accuracy_org ON public.typhoon_forecast_accuracy(org);

-- ============================================================
-- 12. AI 预测结果表
-- ============================================================
DROP TABLE IF EXISTS public.typhoon_ai_prediction CASCADE;
CREATE TABLE public.typhoon_ai_prediction (
    id              SERIAL PRIMARY KEY,
    tfbh            VARCHAR(12) NOT NULL,
    base_time       TIMESTAMP NOT NULL,
    model_name      VARCHAR(32) NOT NULL,              -- 模型名称
    forecast_hour   INTEGER NOT NULL,
    pred_lon        NUMERIC(8,4),                      -- 预测经度
    pred_lat        NUMERIC(7,4),                      -- 预测纬度
    pred_wind       NUMERIC(5,1),                      -- 预测风速
    pred_pressure   NUMERIC(7,1),                      -- 预测气压
    confidence      NUMERIC(5,2),                      -- 置信度
    features_json   JSONB,                             -- 输入特征
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ai_pred_tfbh ON public.typhoon_ai_prediction(tfbh);

-- ============================================================
-- 13. 数据采集日志表
-- ============================================================
DROP TABLE IF EXISTS public.data_collection_log CASCADE;
CREATE TABLE public.data_collection_log (
    id              SERIAL PRIMARY KEY,
    source          VARCHAR(32) NOT NULL,              -- 数据源 (CMA/JMA/JTWC)
    task_type       VARCHAR(32) NOT NULL,              -- 任务类型 (realtime/history/forecast)
    status          VARCHAR(16) NOT NULL,              -- success/failed/running
    records_count   INTEGER DEFAULT 0,                 -- 采集记录数
    error_msg       TEXT,                              -- 错误信息
    started_at      TIMESTAMP,
    finished_at     TIMESTAMP,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_collection_source ON public.data_collection_log(source);
CREATE INDEX idx_collection_status ON public.data_collection_log(status);

-- ============================================================
-- 14. 用户订阅表（预留扩展）
-- ============================================================
DROP TABLE IF EXISTS public.user_subscriptions CASCADE;
CREATE TABLE public.user_subscriptions (
    id              SERIAL PRIMARY KEY,
    user_name       VARCHAR(64) NOT NULL,
    tfbh            VARCHAR(12),                       -- 订阅的台风编号
    region          VARCHAR(64),                       -- 订阅区域
    intensity_min   VARCHAR(16),                       -- 最低强度
    notify_email    VARCHAR(128),
    notify_webhook  VARCHAR(256),
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 视图：活跃台风概览
-- ============================================================
CREATE OR REPLACE VIEW v_active_typhoon_overview AS
SELECT
    tl.id,
    tl.tfbh,
    tl.name,
    tl.name_en,
    tl.start_time,
    latest.lon AS latest_lon,
    latest.lat AS latest_lat,
    latest.wind_speed AS latest_wind,
    latest.pressure AS latest_pressure,
    latest.strong AS latest_strong,
    latest.pass_time AS latest_time,
    pl.color AS strength_color,
    pl.label AS strength_label
FROM public.typhoon_list tl
LEFT JOIN LATERAL (
    SELECT lon, lat, wind_speed, pressure, strong, pass_time
    FROM public.typhoon_live_info
    WHERE tfbh = tl.tfbh
    ORDER BY pass_time DESC
    LIMIT 1
) latest ON TRUE
LEFT JOIN public.typhoon_power_legend pl ON latest.strong = pl.code
WHERE tl.is_active = TRUE;

COMMENT ON VIEW v_active_typhoon_overview IS '活跃台风概览视图';

-- ============================================================
-- 触发器：自动更新空间字段
-- ============================================================
CREATE OR REPLACE FUNCTION update_geom_from_lonlat()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.lon IS NOT NULL AND NEW.lat IS NOT NULL THEN
        NEW.geom := ST_SetSRID(ST_MakePoint(NEW.lon, NEW.lat), 4326);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_live_geom
    BEFORE INSERT OR UPDATE OF lon, lat ON public.typhoon_live_info
    FOR EACH ROW EXECUTE FUNCTION update_geom_from_lonlat();

CREATE TRIGGER trg_forecast_geom
    BEFORE INSERT OR UPDATE OF lon, lat ON public.typhoon_forecast_info
    FOR EACH ROW EXECUTE FUNCTION update_geom_from_lonlat();

CREATE TRIGGER trg_land_geom
    BEFORE INSERT OR UPDATE OF lon, lat ON public.typhoon_land_info
    FOR EACH ROW EXECUTE FUNCTION update_geom_from_lonlat();

CREATE TRIGGER trg_landfall_prob_geom
    BEFORE INSERT OR UPDATE OF grid_lon, grid_lat ON public.typhoon_landfall_probability
    FOR EACH ROW EXECUTE FUNCTION update_geom_from_lonlat();

-- ============================================================
-- 触发器：自动更新 updated_at
-- ============================================================
CREATE OR REPLACE FUNCTION update_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_typhoon_list_updated
    BEFORE UPDATE ON public.typhoon_list
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

-- ============================================================
-- 初始化完成
-- ============================================================
