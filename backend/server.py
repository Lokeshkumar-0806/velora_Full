import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, APIRouter
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from lib.db import client, db, ensure_indexes  # noqa: E402
from firebase_auth import router as firebase_router  # noqa: E402
from routers import core, products, studio  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.index_task = asyncio.create_task(ensure_indexes())
    # campaigns interrupted by a restart must not stay "generating" forever
    if os.getenv("MONGO_URL") == "mongodb://127.0.0.1:27027":
        await db.campaigns.update_many({"status": "generating"}, {"$set": {"status": "draft", "error": "Generation was interrupted, please generate again"}})
    yield
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()


app = FastAPI(lifespan=lifespan, title="Piqpromo API")
api_router = APIRouter(prefix="/api")


@api_router.get("/")
async def root():
    return {"message": "Piqpromo API", "status": "ok"}


api_router.include_router(core.router)
api_router.include_router(products.router)
api_router.include_router(studio.router)

@api_router.get("/health")
async def health():
    await asyncio.wait_for(db.command("ping"), timeout=5)
    return {"status": "ok", "revision": os.getenv("RENDER_GIT_COMMIT", "")[:12]}


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["https://piqpromo.in"] + [url.strip().rstrip("/") for url in os.getenv("CORS_ORIGINS", "http://localhost:3001").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logging.getLogger("httpx").setLevel(logging.WARNING)  # never log provider request URLs/headers

api_router.include_router(firebase_router)
app.include_router(api_router)
app.mount("/api/scenes", StaticFiles(directory=ROOT_DIR / "scenes"), name="scenes")
