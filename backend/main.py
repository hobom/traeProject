from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn

from config.config import settings
from core.database import engine, Base
from api import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    print("Creating database tables...")
    # 创建数据库表
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")
    
    yield
    
    # 关闭时执行
    print("Application shutting down...")


# 创建FastAPI应用
app = FastAPI(
    title="计算机视觉模型推理平台 API",
    description="多格式模型兼容、多源视频流接入、低代码/无代码化的计算机视觉推理平台",
    version="1.0.0",
    lifespan=lifespan
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该设置具体的域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(api_router, prefix="/api")

# 根路径
@app.get("/")
async def root():
    return {
        "message": "计算机视觉模型推理平台 API",
        "version": "1.0.0",
        "docs": "/docs"
    }

# 健康检查端点
@app.get("/health")
async def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )