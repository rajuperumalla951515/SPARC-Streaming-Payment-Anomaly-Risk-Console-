import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select

from app.api import routes_alerts, routes_analytics, routes_ingest, routes_simulate
from app.config import settings
from app.db.database import SessionLocal, initialize_database, redis_client
from app.db.models import UserProfile
from app.pipeline.ml_scorer import ml_scorer
from app.stream.consumer import consume_forever
from app.stream.producer import producer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WebSocketManager:
    def __init__(self) -> None:
        self.connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.connections.discard(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        disconnected: list[WebSocket] = []
        for connection in tuple(self.connections):
            try:
                await connection.send_json(payload)
            except Exception:
                logger.debug("Removing disconnected WebSocket client", exc_info=True)
                disconnected.append(connection)
        for connection in disconnected:
            self.disconnect(connection)


manager = WebSocketManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await initialize_database()
    await redis_client.ping()
    async with SessionLocal() as session:
        frozen_hashes = (await session.scalars(
            select(UserProfile.vpa_hash).where(UserProfile.is_frozen.is_(True))
        )).all()
    if frozen_hashes:
        await redis_client.mset({f"sparc:frozen:{value}": "1" for value in frozen_hashes})
    await producer.start()
    ml_scorer.train()
    app.state.producer = producer
    app.state.raw_topic = settings.raw_topic
    app.state.traffic_task = None
    app.state.traffic_stop = None
    consumer_task = asyncio.create_task(consume_forever(manager.broadcast), name="sparc-stream-consumer")
    app.state.consumer_task = consumer_task
    try:
        yield
    finally:
        if app.state.traffic_stop:
            app.state.traffic_stop.set()
        if app.state.traffic_task:
            await app.state.traffic_task
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass
        await producer.stop()
        await redis_client.aclose()


app = FastAPI(title="SPARC Risk Console API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)
Instrumentator().instrument(app).expose(app, endpoint="/metrics")
app.include_router(routes_ingest.router, prefix="/api/v1")
app.include_router(routes_alerts.router, prefix="/api/v1")
app.include_router(routes_analytics.router, prefix="/api/v1")
app.include_router(routes_simulate.router, prefix="/api/v1")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws/alerts")
async def alert_socket(websocket: WebSocket) -> None:
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
