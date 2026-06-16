# -*- coding: utf-8 -*-
"""pdd_client —— 拼多多渠道接入客户端（Cookie 直连模式）"""
from pdd_client.core.base_request import PDDBaseRequest
from pdd_client.api.send_message import PDDSendMessage
from pdd_client.api.get_conversations import PDDGetConversations

__all__ = ["PDDBaseRequest", "PDDSendMessage", "PDDGetConversations"]