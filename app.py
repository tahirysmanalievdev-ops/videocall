import json
import logging
from typing import Dict, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConnectionManager:
    def __init__(self):
        # Store dict with { "websocket": WS, "pfp": base64_str }
        self.active_connections: Dict[str, Dict[str, Any]] = {}

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = {"websocket": websocket, "pfp": None}
        await self.broadcast_user_list()

    def disconnect(self, user_id: str):
        if user_id in self.active_connections:
            del self.active_connections[user_id]

    async def update_profile(self, user_id: str, pfp: str):
        if user_id in self.active_connections:
            self.active_connections[user_id]["pfp"] = pfp
            await self.broadcast_user_list()

    async def send_personal_message(self, message: Dict[str, Any], destination_id: str):
        if destination_id in self.active_connections:
            ws = self.active_connections[destination_id]["websocket"]
            await ws.send_text(json.dumps(message))

    async def broadcast_user_list(self):
        # Send a list of objects containing name and pfp
        users = [{"name": uid, "pfp": data["pfp"]} for uid, data in self.active_connections.items()]
        msg = {"type": "user_list", "users": users}
        for data in self.active_connections.values():
            try:
                await data["websocket"].send_text(json.dumps(msg))
            except:
                pass

manager = ConnectionManager()

@app.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    await manager.connect(user_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            payload["sender"] = user_id
            
            msg_type = payload.get("type")
            target = payload.get("target")

            if msg_type == "profile_update":
                await manager.update_profile(user_id, payload.get("pfp"))
            elif target:
                await manager.send_personal_message(payload, target)
            
    except WebSocketDisconnect:
        manager.disconnect(user_id)
        await manager.broadcast_user_list()