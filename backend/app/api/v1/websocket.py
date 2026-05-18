"""台风预报系统 - WebSocket 实时推送模块"""
import asyncio
import json
from datetime import datetime
from typing import Dict, Set
from fastapi import WebSocket, WebSocketDisconnect


class TyphoonConnectionManager:
    """WebSocket 连接管理器

    管理：
    - 全局广播连接（活跃台风更新）
    - 台风专属频道订阅（指定台风详情更新）
    """

    def __init__(self):
        # 全局广播连接
        self.global_connections: Set[WebSocket] = set()
        # 按台风编号订阅的连接
        self.typhoon_subscribers: Dict[str, Set[WebSocket]] = {}
        # 分析任务进度订阅
        self.analysis_subscribers: Set[WebSocket] = set()

    async def connect_global(self, websocket: WebSocket):
        """连接全局频道"""
        await websocket.accept()
        self.global_connections.add(websocket)
        # 发送初始活跃台风列表
        await self._send_active_typhoons(websocket)

    async def connect_typhoon(self, websocket: WebSocket, tfbh: str):
        """连接指定台风频道"""
        await websocket.accept()
        if tfbh not in self.typhoon_subscribers:
            self.typhoon_subscribers[tfbh] = set()
        self.typhoon_subscribers[tfbh].add(websocket)
        # 发送该台风当前状态
        await self._send_typhoon_status(websocket, tfbh)

    async def connect_analysis(self, websocket: WebSocket):
        """连接分析进度频道"""
        await websocket.accept()
        self.analysis_subscribers.add(websocket)

    async def disconnect_global(self, websocket: WebSocket):
        self.global_connections.discard(websocket)

    async def disconnect_typhoon(self, websocket: WebSocket, tfbh: str):
        if tfbh in self.typhoon_subscribers:
            self.typhoon_subscribers[tfbh].discard(websocket)
            if not self.typhoon_subscribers[tfbh]:
                del self.typhoon_subscribers[tfbh]

    async def disconnect_analysis(self, websocket: WebSocket):
        self.analysis_subscribers.discard(websocket)

    async def broadcast_active_update(self, message: dict):
        """广播活跃台风更新"""
        data = json.dumps({
            "type": "active_update",
            "timestamp": datetime.utcnow().isoformat(),
            "data": message
        })
        for ws in self.global_connections:
            try:
                await ws.send_text(data)
            except Exception:
                await self.disconnect_global(ws)

    async def broadcast_typhoon_update(self, tfbh: str, message: dict):
        """广播指定台风更新（新路径点、预报更新）"""
        data = json.dumps({
            "type": "typhoon_update",
            "tfbh": tfbh,
            "timestamp": datetime.utcnow().isoformat(),
            "data": message
        })
        if tfbh in self.typhoon_subscribers:
            for ws in self.typhoon_subscribers[tfbh]:
                try:
                    await ws.send_text(data)
                except Exception:
                    await self.disconnect_typhoon(ws, tfbh)

    async def broadcast_analysis_progress(self, task_id: str, progress: int, status: str):
        """广播分析任务进度"""
        data = json.dumps({
            "type": "analysis_progress",
            "task_id": task_id,
            "progress": progress,
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        })
        for ws in self.analysis_subscribers:
            try:
                await ws.send_text(data)
            except Exception:
                await self.disconnect_analysis(ws)

    async def _send_active_typhoons(self, websocket: WebSocket):
        """发送活跃台风列表"""
        # 实际应从数据库获取
        message = {
            "type": "active_list",
            "timestamp": datetime.utcnow().isoformat(),
            "data": {"typhoons": [], "count": 0, "message": "活跃台风数据待加载"}
        }
        await websocket.send_text(json.dumps(message))

    async def _send_typhoon_status(self, websocket: WebSocket, tfbh: str):
        """发送指定台风状态"""
        message = {
            "type": "typhoon_status",
            "tfbh": tfbh,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {"tfbh": tfbh, "message": "台风详情待加载"}
        }
        await websocket.send_text(json.dumps(message))


# 全局连接管理器实例
manager = TyphoonConnectionManager()


# WebSocket 路由处理
async def websocket_global_handler(websocket: WebSocket):
    """全局频道 WebSocket 处理"""
    await manager.connect_global(websocket)
    try:
        while True:
            # 接收客户端消息（可用于请求特定数据）
            data = await websocket.receive_text()
            # 解析并处理请求
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong", "timestamp": datetime.utcnow().isoformat()}))
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        await manager.disconnect_global(websocket)


async def websocket_typhoon_handler(websocket: WebSocket, tfbh: str):
    """指定台风频道 WebSocket 处理"""
    await manager.connect_typhoon(websocket, tfbh)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong", "tfbh": tfbh, "timestamp": datetime.utcnow().isoformat()}))
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        await manager.disconnect_typhoon(websocket, tfbh)


async def websocket_analysis_handler(websocket: WebSocket):
    """分析进度频道 WebSocket 处理"""
    await manager.connect_analysis(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong", "timestamp": datetime.utcnow().isoformat()}))
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        await manager.disconnect_analysis(websocket)