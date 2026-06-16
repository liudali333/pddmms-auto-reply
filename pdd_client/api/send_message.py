# -*- coding: utf-8 -*-
"""
pdd_client.api.send_message —— 拼多多消息发送
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from pdd_client.core.base_request import PDDBaseRequest

logger = logging.getLogger("pdd_client.send_message")

SEND_MESSAGE_URL = "https://mms.pinduoduo.com/plateau/chat/send_message"


class PDDSendMessage(PDDBaseRequest):
    """拼多多消息发送（直接传入 Cookie，无需数据库）。"""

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

    def send_text(self, recipient_uid: Any, message_content: str) -> bool:
        """发送文本消息。"""
        data = {
            "data": {
                "cmd": "send_message",
                "request_id": self.generate_request_id(),
                "message": {
                    "to": {"role": "user", "uid": recipient_uid},
                    "from": {"role": "mall_cs"},
                    "content": message_content,
                    "msg_id": None,
                    "type": 0,
                    "is_aut": 0,
                    "manual_reply": 1,
                },
            },
            "client": "WEB",
        }
        result = self.post(SEND_MESSAGE_URL, json_data=data, headers=self._build_headers())
        if result and result.get("success") is True:
            logger.info("消息发送成功: to=%s", recipient_uid)
            return True
        logger.error("消息发送失败: %s", result)
        return False