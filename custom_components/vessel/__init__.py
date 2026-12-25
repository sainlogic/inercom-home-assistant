"""Vessel 集成入口。"""

from __future__ import annotations

import base64
import logging

import aiohttp
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import (
    LocalOAuth2Implementation,
    OAuth2Session,
)

from .api import VesselApiClient
from .const import (
    CLIENT_ID,
    CLIENT_SECRET,
    DOMAIN,
    OAUTH2_AUTHORIZE_URL,
    OAUTH2_REVOKE_URL,
    OAUTH2_TOKEN_URL,
)
from .coordinator import VesselConfigEntry, VesselDataUpdateCoordinator

# 云端提供传感器读数，没有晴雨等天气状况，不加载天气汇总实体。
PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

_LOGGER = logging.getLogger(__name__)

_REVOKE_TIMEOUT = aiohttp.ClientTimeout(total=10)

# RFC 6749 §2.3.1 HTTP Basic 认证头（等价于 aiohttp.BasicAuth，后者在 aiohttp 3.14 起已废弃）
_BASIC_AUTH_HEADERS = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
}


async def async_setup_entry(hass: HomeAssistant, entry: VesselConfigEntry) -> bool:
    """创建 OAuth2 会话、数据协调器并加载各平台。"""
    implementation = LocalOAuth2Implementation(
        hass,
        DOMAIN,
        CLIENT_ID,
        CLIENT_SECRET,
        OAUTH2_AUTHORIZE_URL,
        OAUTH2_TOKEN_URL,
    )
    # 每次加载都注册：重启后内存中的 implementation 会丢失，
    # 而 OAuth2Session 刷新令牌、以及未来重新授权都依赖它存在
    config_entry_oauth2_flow.async_register_implementation(hass, DOMAIN, implementation)

    oauth_session = OAuth2Session(hass, entry, implementation)
    client = VesselApiClient(async_get_clientsession(hass), oauth_session)
    coordinator = VesselDataUpdateCoordinator(hass, entry, client)

    # 首次拉取失败会抛出 ConfigEntryNotReady / ConfigEntryAuthFailed，由 HA 自动重试或转重新授权
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VesselConfigEntry) -> bool:
    """卸载集成。"""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: VesselConfigEntry) -> None:
    """删除集成（取消账号绑定）时调用 vessel-oauth2 的 RFC 7009 吊销端点，服务端立即失效令牌。"""
    token = entry.data.get("token") or {}
    if refresh_token := token.get("refresh_token"):
        token_value, token_type_hint = refresh_token, "refresh_token"
    elif access_token := token.get("access_token"):
        token_value, token_type_hint = access_token, "access_token"
    else:
        return
    try:
        async with async_get_clientsession(hass).post(
            OAUTH2_REVOKE_URL,
            data={"token": token_value, "token_type_hint": token_type_hint},
            headers=_BASIC_AUTH_HEADERS,
            timeout=_REVOKE_TIMEOUT,
        ) as response:
            if response.status >= 400:
                _LOGGER.warning("吊销 Vessel 令牌失败: HTTP %s", response.status)
    except (aiohttp.ClientError, TimeoutError) as err:
        # 服务端不可达不阻断本地删除条目；令牌会随时间自然过期
        _LOGGER.warning("吊销 Vessel 令牌失败: %s", err)
