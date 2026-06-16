# -*- coding: utf-8 -*-
"""
pdd_client.api.get_conversations —— 拼多多会话列表拉取
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from pdd_client.core.base_request import PDDBaseRequest

logger = logging.getLogger("pdd_client.get_conversations")

LATEST_CONVERSATIONS_URL = "https://mms.pinduoduo.com/plateau/chat/latest_conversations"
DEFAULT_PAGE_SIZE = 100


class PDDGetConversations(PDDBaseRequest):
    """拼多多最近会话列表拉取（直接传入 Cookie，无需数据库）。"""

    def __init__(self, cookies: Dict[str, Any]) -> None:
        super().__init__(cookies=cookies)

    def _build_headers(self) -> dict:
        anti_content = self.cookies.get("anti_content") or self.cookies.get("anti-content", "")
        return {
            "accept": "application/json, text/plain, */*",
            "anti-content": anti_content,
            "content-type": "application/json;charset=UTF-8",
            "origin": "https://mms.pinduoduo.com",
            "referer": "https://mms.pinduoduo.com/chat-merchant/index.html",
        }

    def fetch(self, page: int = 1, size: int = DEFAULT_PAGE_SIZE) -> Dict[str, Any]:
        """拉取一页最近会话列表。"""
        anti_content = self.cookies.get("anti_content") or self.cookies.get("anti-content", "")
        data = {
            "data": {
                "cmd": "latest_conversations",
                "request_id": self.generate_request_id(),
                "version": 2,
                "need_unreply_time": True,
                "page": page,
                "size": size,
                "anti_content": anti_content,
            },
            "client": 1,
        }
        result = self.post(LATEST_CONVERSATIONS_URL, json_data=data, headers=self._build_headers())
        if result and result.get("success") is True:
            inner = result.get("result", {}) or {}
            raw_list = inner.get("conversations", []) or []
            return {"success": True, "conversations": raw_list, "has_more": bool(inner.get("has_more"))}
        error_msg = (result or {}).get("error_msg") if result else "获取会话列表失败"
        logger.error("获取会话列表失败: %s", error_msg)
        return {"success": False, "error_msg": error_msg, "conversations": [], "has_more": False}

    def fetch_all(self, size: int = DEFAULT_PAGE_SIZE) -> Dict[str, Any]:
        """拉取全部最近会话。"""
        first = self.fetch(page=1, size=size)
        if not first.get("success"):
            return first
        conversations: List[Dict[str, Any]] = list(first.get("conversations", []))
        page = 2
        while first.get("has_more") and page <= 50:
            nxt = self.fetch(page=page, size=size)
            if not nxt.get("success"):
                break
            batch = nxt.get("conversations", [])
            if not batch:
                break
            conversations.extend(batch)
            if not nxt.get("has_more"):
                break
            page += 1
        return {"success": True, "conversations": conversations}