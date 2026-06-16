# -*- coding: utf-8 -*-
"""
api —— HTTP 接口层

提供轻量 REST API 供外部系统推送客户消息并获取 AI 回复。
同时暴露配置查询与健康检查接口。
"""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import logging
from contextlib import asynccontextmanager
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from common.core.config import get_settings

settings = get_settings()
_active_db_type = "mysql"  # 由 _init_database 更新

# ----------------------------------------------------------------------
# 自动检测：MySQL 不可用时回退到 SQLite
# ----------------------------------------------------------------------
def _init_database():
    """启动时检测数据库连通性，MySQL 不可用则切换 SQLite。"""
    import socket
    mysql_host = settings.mysql_host
    mysql_port = settings.mysql_port
    try:
        with socket.create_connection((mysql_host, mysql_port), timeout=2):
            pass  # MySQL 可达，保持 MySQL 模式
    except (OSError, ConnectionRefusedError, TimeoutError):
        from common.core.config import get_settings as _gs
        _gs.cache_clear()
        # 重新加载并标记为 SQLite 模式
        s = _gs()
        s.use_sqlite = True
        global _active_db_type
        _active_db_type = "sqlite"
        logging.getLogger("ai_reply.api").info(
            "MySQL (%s:%d) 不可达，回退到 SQLite 模式", mysql_host, mysql_port
        )

    # 自动建表
    from common.db.session import get_engine
    from common.models.base import Base
    # 导入子模块以确保模型被注册到 Base.metadata（create_all 仅对已注册的模型建表）
    import common.models.config_models
    import common.models.reply_models
    import common.models.knowledge_models
    Base.metadata.create_all(get_engine())

    # 建 pdd_cookies 表（简单 key-value 存储）
    from sqlalchemy import text
    with get_engine().connect() as conn:
        conn.execute(text(""""
            CREATE TABLE IF NOT EXISTS pdd_cookies (
                shop_id INTEGER PRIMARY KEY,
                cookies_json TEXT NOT NULL
            )
        """))  
        conn.commit()
    logging.getLogger("ai_reply.api").info("数据库表已就绪")


# ----------------------------------------------------------------------
# Pydantic 请求/响应模型
# ----------------------------------------------------------------------
class MessageRequest(BaseModel):
    shop_id: int = Field(..., description="店铺 ID")
    customer_uid: str = Field(..., description="客户唯一标识")
    content: str = Field(..., description="客户消息文本")
    goods_id: Optional[str] = Field(None, description="关联商品 ID")
    history: Optional[List[Dict[str, str]]] = Field(None, description="历史对话")


class MessageReply(BaseModel):
    success: bool
    content: Optional[str] = None
    result: str
    used_default: bool = False
    error: Optional[str] = None


# ----------------------------------------------------------------------
# 核心服务函数
# ----------------------------------------------------------------------
def _load_agent_config(session, shop_id: int):
    from agent.agent_config import AgentConfig
    from common.models.config_models import LlmConfig

    config = session.query(LlmConfig).filter_by(shop_pk=shop_id).first()
    if config is None:
        return AgentConfig()
    return AgentConfig.from_llm_config(config)


def _load_default_reply(session, shop_id: int) -> Optional[str]:
    from common.models.reply_models import DefaultReply

    dr = session.query(DefaultReply).filter_by(shop_pk=shop_id, enabled=True).first()
    return dr.content if dr else None


async def handle_message(req: MessageRequest) -> MessageReply:
    from agent.ai_reply_engine import AIReplyResult, generate_reply
    from common.db.session import session_scope

    with session_scope() as session:
        agent_config = _load_agent_config(session, req.shop_id)
        default_reply = _load_default_reply(session, req.shop_id)

    result: AIReplyResult = await generate_reply(
        query=req.content,
        config=agent_config,
        shop_id=req.shop_id,
        default_reply=default_reply,
        history=req.history,
    )

    return MessageReply(
        success=result.success,
        content=result.content,
        result=result.log_result,
        used_default=result.used_default,
        error=result.error,
    )


# ----------------------------------------------------------------------
# FastAPI 应用
# ----------------------------------------------------------------------
logger = logging.getLogger("ai_reply.api")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    _init_database()
    logger.info("AI 回复服务已启动 http://0.0.0.0:%s", 8000)
    yield
    logger.info("AI 回复服务关闭")


app = FastAPI(
    title="AI 自动回复服务（精简版）",
    version="1.0.0",
    lifespan=lifespan,
)


@app.post("/api/v1/reply", response_model=MessageReply)
async def reply(req: MessageRequest):
    try:
        return await handle_message(req)
    except Exception as exc:
        logger.exception("处理消息失败")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/v1/health")
async def health():
    from sqlalchemy import text
    from common.db.session import session_scope

    try:
        with session_scope() as session:
            session.execute(text("SELECT 1"))
        return {"status": "ok", "db": _active_db_type}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@app.get("/api/v1/config/{shop_id}")
async def get_config(shop_id: int):
    from common.db.session import session_scope
    from common.models.config_models import LlmConfig

    with session_scope() as session:
        config = session.query(LlmConfig).filter_by(shop_pk=shop_id).first()
        if config is None:
            raise HTTPException(status_code=404, detail="未找到 AI 配置")
        return {
            "model_name": config.model_name,
            "api_base": config.api_base,
            "provider_type": config.provider_type,
            "ai_enabled": config.ai_enabled,
            "instructions": config.instructions,
        }


# ----------------------------------------------------------------------
# 管理接口（简易 JWT 鉴权）
# ----------------------------------------------------------------------
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"
_jwt_secret = "simple-jwt-secret-key-2024"


def _create_token(username: str) -> str:
    """简单 JWT 签名（无外部依赖，生产环境请换 PyJWT）。"""
    import json, time, base64, hmac, hashlib
    payload = json.dumps({"sub": username, "exp": int(time.time()) + 86400})
    b64 = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")
    sig = base64.urlsafe_b64encode(
        hmac.new(_jwt_secret.encode(), b64.encode(), hashlib.sha256).digest()
    ).decode().rstrip("=")
    return f"{b64}.{sig}"


def _verify_token(token: str) -> bool:
    import json, time, base64, hmac, hashlib
    try:
        b64, sig = token.split(".")
        expected = base64.urlsafe_b64encode(
            hmac.new(_jwt_secret.encode(), b64.encode(), hashlib.sha256).digest()
        ).decode().rstrip("=")
        if sig != expected:
            return False
        payload = json.loads(base64.urlsafe_b64decode(b64 + "==").decode())
        if payload["exp"] < time.time():
            return False
        return True
    except Exception:
        return False


from fastapi import Header


def _require_auth(x_token: str = Header(...)) -> str:
    if not _verify_token(x_token):
        raise HTTPException(status_code=401, detail="未授权，请先登录")
    return x_token


class LoginRequest(BaseModel):
    username: str
    password: str


class LLMConfigSave(BaseModel):
    shop_id: int = Field(..., description="店铺 ID")
    model_name: str = Field(..., description="模型名称，如 qwen-plus")
    api_base: str = Field(..., description="API 地址")
    api_key: str = Field(..., description="API 密钥")
    provider_type: str = Field(default="dashscope", description="服务商类型")
    ai_enabled: bool = Field(default=True, description="是否启用 AI")
    instructions: str = Field(default="你是一个热情的电商客服，回复专业且友好", description="AI 指令")


@app.post("/api/v1/admin/login")
async def admin_login(req: LoginRequest):
    if req.username == ADMIN_USERNAME and req.password == ADMIN_PASSWORD:
        token = _create_token(req.username)
        return {"token": token, "username": req.username}
    raise HTTPException(status_code=401, detail="用户名或密码错误")


@app.get("/api/v1/admin/config/{shop_id}")
async def admin_get_config(shop_id: int, x_token: str = Header(...)):
    _require_auth(x_token)
    from common.db.session import session_scope
    from common.models.config_models import LlmConfig
    from common.utils.crypto import try_decrypt_text


    with session_scope() as session:
        config = session.query(LlmConfig).filter_by(shop_pk=shop_id).first()
        if config is None:
            raise HTTPException(status_code=404, detail="未找到 AI 配置")
        return {
            "shop_id": config.shop_pk,
            "model_name": config.model_name,
            "api_base": config.api_base,
            "api_key": try_decrypt_text(config.api_key_enc) or "",
            "provider_type": config.provider_type,
            "ai_enabled": config.ai_enabled,
            "instructions": config.instructions,
        }


@app.put("/api/v1/admin/config")
async def admin_save_config(req: LLMConfigSave, x_token: str = Header(...)):
    _require_auth(x_token)
    from common.db.session import session_scope
    from common.models.config_models import LlmConfig
    from common.utils.crypto import encrypt_text

    with session_scope() as session:
        config = session.query(LlmConfig).filter_by(shop_pk=req.shop_id).first()
        if config is None:
            config = LlmConfig(shop_pk=req.shop_id)
            session.add(config)
        config.model_name = req.model_name
        config.api_base = req.api_base
        config.api_key_enc = encrypt_text(req.api_key)
        config.provider_type = req.provider_type
        config.ai_enabled = req.ai_enabled
        config.instructions = req.instructions
        return {"message": "配置保存成功", "shop_id": req.shop_id}


# ----------------------------------------------------------------------
# 拼多多渠道接口
# ----------------------------------------------------------------------
class CookieRequest(BaseModel):
    cookies: Dict[str, Any] = Field(..., description="Cookie 字典（JSON 格式）")
    shop_id: int = Field(default=1, description="店铺 ID")


@app.post("/api/v1/pdd/cookie")
async def pdd_save_cookie(req: CookieRequest, x_token: str = Header(...)):
    """保存拼多多 Cookie（登录后从浏览器开发者工具复制）"""
    _require_auth(x_token)
    import json
    from common.db.session import session_scope

    # 简单存储到 SQLite 的 key-value 表
    with session_scope() as session:
        from sqlalchemy import text
        session.execute(
            text("INSERT OR REPLACE INTO pdd_cookies (shop_id, cookies_json) VALUES (:shop_id, :cookies_json)"),
            {"shop_id": req.shop_id, "cookies_json": json.dumps(req.cookies)}
        )
    return {"message": "Cookie 保存成功", "shop_id": req.shop_id}



@app.get("/api/v1/pdd/cookie")
async def pdd_get_cookie(shop_id: int = 1, x_token: str = Header(...)):
    """获取已保存的 Cookie"""
    _require_auth(x_token)
    import json
    from common.db.session import session_scope
    from sqlalchemy import text

    with session_scope() as session:
        row = session.execute(
            text("SELECT cookies_json FROM pdd_cookies WHERE shop_id = :shop_id"),
            {"shop_id": shop_id}
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="未找到 Cookie，请先保存")
    return {"shop_id": shop_id, "cookies": json.loads(row[0])}



@app.post("/api/v1/pdd/fetch_and_reply")
async def pdd_fetch_and_reply(shop_id: int = 1, x_token: str = Header(...)):
    """拉取拼多多新消息并自动 AI 回复（手动触发）"""
    _require_auth(x_token)
    import json
    from common.db.session import session_scope
    from sqlalchemy import text
    from pdd_client import PDDGetConversations, PDDSendMessage
    from agent.ai_reply_engine import AIReplyResult, generate_reply
    from agent.agent_config import AgentConfig
    from common.models.config_models import LlmConfig

    # 加载 Cookie
    with session_scope() as session:
        row = session.execute(
            text("SELECT cookies_json FROM pdd_cookies WHERE shop_id = :shop_id"),
            {"shop_id": shop_id}
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="未找到 Cookie，请先保存")
    cookies = json.loads(row[0])

    # 加载 AI 配置
    with session_scope() as session:
        config = session.query(LlmConfig).filter_by(shop_pk=shop_id).first()
        if config is None:
            raise HTTPException(status_code=404, detail="未找到 AI 配置，请先配置")
        agent_config = AgentConfig.from_llm_config(config)

    # 拉取会话
    conv_client = PDDGetConversations(cookies)
    result = conv_client.fetch_all()
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=f"拉取会话失败: {result.get('error_msg')}")

    conversations = result.get("conversations", [])
    if not conversations:
        return {"message": "暂无新消息", "count": 0}


    # 对每个会话发消息的客户生成 AI 回复
    send_client = PDDSendMessage(cookies)
    replied = []
    for conv in conversations:
        # 从 from/to 结构中找客户(role=user)发的消息
        customer_uid = None
        customer_msg = None
        for key in ["from", "to"]:
            party = conv.get(key, {})
            if isinstance(party, dict) and party.get("role") == "user":
                customer_uid = party.get("uid")
                customer_msg = conv.get("content") or conv.get("text")
                break
        if not customer_uid:
            # 备选：从 user_info 拿 uid
            user_info = conv.get("user_info", {})
            if isinstance(user_info, dict):
                customer_uid = user_info.get("uid")
                customer_msg = conv.get("content") or user_info.get("last_msg")
        if not customer_msg:
            continue

        # 生成 AI 回复
        ai_result: AIReplyResult = await generate_reply(
            query=customer_msg,
            config=agent_config,
            shop_id=shop_id,
            default_reply="您好，感谢您的咨询！",
            history=None,
        )
        reply_content = ai_result.content or "您好，感谢您的咨询！"

        # 发送回复
        ok = send_client.send_text(customer_uid, reply_content)
        replied.append({
            "customer_uid": customer_uid,
            "message": customer_msg,
            "reply": reply_content,
            "sent": ok,
        })

    return {"message": f"处理了 {len(replied)} 条消息", "results": replied}


# ----------------------------------------------------------------------
# 直接运行入口
# ----------------------------------------------------------------------
def main():
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
