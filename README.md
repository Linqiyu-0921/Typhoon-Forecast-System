# WebGIS 台风预报系统

基于 **Vue 3 + 高德地图 JS API + FastAPI + PostgreSQL/PostGIS** 的全栈台风预报系统，支持实时监控、历史查询、深度分析。

## 功能概览

| 模块 | 功能 |
|------|------|
| 🗺️ 实时监控 | 地图展示台风实况路径、风圈、登陆点、警戒线 |
| 📋 台风列表 | 按年份/关键词筛选，活跃台风实时标注 |
| 🔮 预报对比 | 多机构（CMA/JMA/JTWC）预报路径颜色区分 |
| 📊 深度分析 | DTW/Hausdorff/Fréchet 相似性分析、登陆概率热力图 |
| 🎬 路径动画 | 台风路径时间轴回放，支持速度控制 |
| 📈 风速气压 | ECharts 时序图展示台风强度变化 |

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 + TypeScript + Vite + Element Plus + ECharts |
| 地图 | 高德地图 JS API 2.0 |
| 后端 | Python FastAPI |
| 数据库 | PostgreSQL 15 + PostGIS 3.4 (生产) / SQLite (开发) |
| 缓存 | Redis 7 |
| 部署 | Docker Compose |

## 快速开始

### 1. 开发模式（无需 Docker）

```bash
# 初始化开发数据库（SQLite）
python3 scripts/generate_mock_data.py
python3 scripts/init_dev_db.py

# 启动后端 API
python3 dev_server.py
# → http://localhost:8000

# 启动前端（新终端）
cd frontend
pnpm install
pnpm run dev
# → http://localhost:5173
```

### 2. 生产模式（Docker Compose）

```bash
# 配置环境变量
cp .env.example .env
# 编辑 .env，设置 AMAP_API_KEY 和数据库密码

# 启动所有服务
docker-compose up -d

# 构建前端
cd frontend && pnpm run build
```

### 3. 导入历史数据

```bash
# 下载 IBTrACS 数据并导入 PostgreSQL
python3 -m app.data_collector.scheduler
```

## 项目结构

```
typhoon-forecast-system/
├── frontend/                # Vue3 前端
│   ├── src/
│   │   ├── api/            # Axios 接口封装
│   │   ├── components/     # 公共组件
│   │   ├── composables/    # useMap, useAnimation
│   │   ├── stores/         # Pinia 状态管理
│   │   ├── views/          # 页面（Home/History/Analysis/Compare）
│   │   └── router/         # 路由配置
│   └── dist/               # 构建输出
├── backend/                 # FastAPI 后端
│   └── app/
│       ├── api/v1/         # REST API 路由
│       ├── core/           # 配置、依赖
│       ├── db/             # 数据库连接
│       ├── models/         # SQLAlchemy 模型
│       ├── schemas/        # Pydantic 模式
│       ├── services/       # 业务逻辑
│       ├── data_collector/ # 数据采集（CMA/JMA/IBTrACS）
│       └── analysis/       # 深度分析算法
├── database/               # SQL 初始化脚本 + 开发数据库
├── scripts/                # 工具脚本
├── nginx/                  # Nginx 配置
├── dev_server.py           # 轻量开发服务器（SQLite）
└── docker-compose.yml      # 容器编排
```

## API 文档

启动后端后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

核心接口：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/v1/typhoons/list | 台风列表（分页+筛选） |
| GET | /api/v1/typhoons/active | 活跃台风 |
| GET | /api/v1/typhoons/{tfbh}/path | 实况路径（含GeoJSON） |
| GET | /api/v1/forecast/{tfbh}/agencies | 多机构预报 |
| POST | /api/v1/analysis/similarity | 相似性分析 |
| GET | /api/v1/legends/power | 强度图例 |

## 高德地图 Key 配置

1. 前往 [高德开放平台](https://lbs.amap.com/) 注册账号
2. 创建 Web 端(JS API) 应用，获取 Key 和安全密钥
3. 在 `.env` 中配置 `AMAP_API_KEY` 和 `AMAP_SECURITY_CODE`
4. 前端 `useMap.ts` 中会自动加载

## License

MIT
