from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api.routes import academics, attendance, auth, processing
from backend.app.core.config import settings
from backend.app.db.database import init_db
@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    yield
app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/health")
def health_check():
    return {"status": "ok", "service": "octovizn-mpgi-backend"}
app.include_router(auth.router, prefix=f"{settings.API_V1_PREFIX}/auth", tags=["Auth"])
app.include_router(academics.router, prefix=f"{settings.API_V1_PREFIX}/academics", tags=["Academics"])
app.include_router(attendance.router, prefix=f"{settings.API_V1_PREFIX}/attendance", tags=["Attendance"])
app.include_router(processing.router, prefix="/api/v1/processing", tags=["Processing"])
