"""Vessel 云端接口客户端。"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    OAuth2TokenRequestConnectionError,
    OAuth2TokenRequestError,
)
from homeassistant.helpers.config_entry_oauth2_flow import OAuth2Session

from .const import API_BASE_URL, SNAPSHOT_PATH

_LOGGER = logging.getLogger(__name__)

_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


class VesselApiError(Exception):
    """Vessel 接口调用失败（非鉴权类）。"""


class VesselAuthError(VesselApiError):
    """访问令牌被服务端拒绝（401），需要重新授权。"""


class VesselApiClient:
    """封装快照接口；令牌刷新交给 HA 的 OAuth2Session 处理。"""

    def __init__(self, websession: aiohttp.ClientSession, oauth_session: OAuth2Session) -> None:
        self._websession = websession
        self._oauth_session = oauth_session

    async def async_get_snapshot(self) -> list[dict[str, Any]]:
        """拉取当前账号绑定的全部设备快照，返回 devices 列表。"""
        try:
            await self._oauth_session.async_ensure_token_valid()
        except ConfigEntryAuthFailed:
            # 刷新令牌已失效：交给 HA 触发重新授权流程
            raise
        except (
            OAuth2TokenRequestError,
            OAuth2TokenRequestConnectionError,
            aiohttp.ClientError,
            TimeoutError,
        ) as err:
            raise VesselApiError(f"刷新访问令牌失败: {err}") from err

        token = self._oauth_session.token["access_token"]
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        try:
            async with self._websession.get(
                f"{API_BASE_URL}{SNAPSHOT_PATH}", headers=headers, timeout=_REQUEST_TIMEOUT
            ) as resp:
                if resp.status == 401:
                    raise VesselAuthError("快照接口拒绝了访问令牌")
                if resp.status != 200:
                    raise VesselApiError(f"快照接口返回 HTTP {resp.status}")
                payload = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise VesselApiError(f"快照接口请求失败: {err}") from err

        devices = payload.get("devices") if isinstance(payload, dict) else None
        if not isinstance(devices, list):
            raise VesselApiError("快照响应缺少 devices 列表")
        return [d for d in devices if isinstance(d, dict) and d.get("equCode")]
