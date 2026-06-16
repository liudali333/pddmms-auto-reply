# -*- coding: utf-8 -*-
"""
pdd_client.core.base_request —— 拼多多基础请求层（Cookie 直连模式）
===============================================================
支持直接传入 Cookie 字典，无需数据库和店铺账号体系。
"""
from __future__ import annotations

import json
import logging
import random
import time
import uuid
from typing import Any, Dict, Optional, Union

import requests

logger = logging.getLogger("pdd_client.base_request")

DEFAULT_TIMEOUT = 30


class PDDBaseRequest:
    """拼多多 API 请求基类，直接接收 Cookie 字典，无需数据库。"""

    def __init__(
        self,
        cookies: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        retry_backoff: float = 2.0,
    ) -> None:
        self.cookies = cookies or {}
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.retry_backoff = retry_backoff
        self.default_headers: Dict[str, str] = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
            ),
            "Content-Type": "application/json",
            "accept-language": "zh-CN,zh;q=0.9,en;q=0.8",
            "priority": "u=1, i",
        }

    def generate_request_id(self) -> str:
        return f"req_{uuid.uuid4().hex[:16]}"

    def _merge_headers(self, headers: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        merged = self.default_headers.copy()
        if headers:
            merged.update(headers)
        return merged

    def _should_retry(
        self,
        response: Optional[requests.Response] = None,
        exception: Optional[Exception] = None,
    ) -> bool:
        if exception is not None:
            return isinstance(exception, (requests.ConnectionError, requests.Timeout, requests.HTTPError))
        if response is not None:
            return response.status_code >= 500 or response.status_code in {408, 429, 502, 503, 504}
        return False

    def _calculate_retry_delay(self, attempt: int) -> float:
        delay = self.retry_delay * (self.retry_backoff ** attempt)
        jitter = random.uniform(0.1, 0.3) * delay
        return delay + jitter

    def _handle_response(self, response: requests.Response) -> Optional[Dict[str, Any]]:
        if response.status_code != 200:
            logger.error("请求失败，状态码: %s", response.status_code)
            return None
        try:
            return response.json()
        except json.JSONDecodeError:
            logger.error("解析 JSON 响应失败")
            return None

    def _execute_with_retry(
        self,
        request_func,
    ) -> Optional[Dict[str, Any]]:
        for attempt in range(self.max_retries + 1):
            try:
                response = request_func()
                if response is not None and response.status_code == 200:
                    return self._handle_response(response)
                if attempt < self.max_retries and self._should_retry(response=response):
                    delay = self._calculate_retry_delay(attempt)
                    logger.warning("请求失败（第 %s 次重试），延迟 %.2f 秒", attempt + 1, delay)
                    time.sleep(delay)
                    continue
                return self._handle_response(response) if response else None
            except Exception as exc:
                if attempt < self.max_retries and self._should_retry(exception=exc):
                    delay = self._calculate_retry_delay(attempt)
                    logger.warning("请求异常（第 %s 次重试），延迟 %.2f 秒", attempt + 1, delay)
                    time.sleep(delay)
                    continue
                logger.error("请求最终失败: %s", exc)
                return None
        return None

    def get(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> Optional[Dict[str, Any]]:
        def _make_request() -> requests.Response:
            return requests.get(
                url,
                params=params,
                headers=self._merge_headers(headers),
                cookies=self.cookies,
                timeout=timeout,
            )
        return self._execute_with_retry(_make_request)

    def post(
        self,
        url: str,
        data: Optional[Union[Dict[str, Any], str]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> Optional[Dict[str, Any]]:
        def _make_request() -> requests.Response:
            return requests.post(
                url,
                data=data,
                json=json_data,
                headers=self._merge_headers(headers),
                cookies=self.cookies,
                timeout=timeout,
            )
        return self._execute_with_retry(_make_request)