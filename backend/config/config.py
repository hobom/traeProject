from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """应用配置管理"""
    # 数据库配置
    DATABASE_URL: str = "postgresql://admin:password@localhost:5432/example_db"
    
    # Redis配置
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Celery配置
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    
    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True
    
    # 安全配置
    SECRET_KEY: str = "your-secret-key-here"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # 文件存储配置
    STORAGE_TYPE: str = "local"  # local, minio, s3
    LOCAL_STORAGE_PATH: str = "/app/storage"
    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "cv-models"
    
    # 模型配置
    MODEL_STORAGE_PATH: str = "models"
    TENSORRT_CACHE_PATH: str = "/app/tensorrt_cache"
    
    # FFmpeg配置
    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"
    MAX_CONCURRENT_STREAMS: int = 10
    
    # 告警配置
    ALERT_ENABLED: bool = True
    MQTT_BROKER: str = "mqtt://localhost:1883"
    EMAIL_SMTP_SERVER: str = "smtp.example.com"
    EMAIL_PORT: int = 587
    EMAIL_USERNAME: str = "alerts@example.com"
    EMAIL_PASSWORD: str = "your-email-password"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# 创建设置实例
settings = Settings()

# 确保必要的目录存在
os.makedirs(os.path.join(settings.LOCAL_STORAGE_PATH, settings.MODEL_STORAGE_PATH), exist_ok=True)
os.makedirs(settings.TENSORRT_CACHE_PATH, exist_ok=True)