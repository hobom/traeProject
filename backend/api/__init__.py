from fastapi import APIRouter
from routes import (
    auth_router,
    model_router,
    stream_router,
    inference_router,
    alert_router,
    user_router,
    system_router,
    task_router,
    inference_results as inference_results_router
)

# 创建主API路由器
api_router = APIRouter()

# 注册各个模块的路由
api_router.include_router(auth_router, prefix="/auth", tags=["认证"])
api_router.include_router(model_router, prefix="/models", tags=["模型管理"])
api_router.include_router(stream_router, prefix="/streams", tags=["视频流管理"])
api_router.include_router(inference_router, prefix="/inference", tags=["推理任务"])
api_router.include_router(alert_router, prefix="/alerts", tags=["告警通知"])
api_router.include_router(user_router, prefix="/users", tags=["用户管理"])
api_router.include_router(system_router, prefix="/system", tags=["系统管理"])
api_router.include_router(task_router, prefix="/tasks", tags=["任务管理"])
api_router.include_router(inference_results_router.router, prefix="/inference-results", tags=["推理结果"])