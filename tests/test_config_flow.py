"""OAuth2 配置流程测试。"""

from __future__ import annotations

import time
from urllib.parse import parse_qs, urlparse

from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vessel.const import (
    API_BASE_URL,
    CLIENT_ID,
    CLIENT_SECRET,
    DEFAULT_NAME,
    DOMAIN,
    OAUTH2_AUTHORIZE_URL,
    OAUTH2_TOKEN_URL,
    SNAPSHOT_PATH,
)

REDIRECT_URI = "https://my.home-assistant.io/redirect/oauth"


def _token(access_token: str = "access-1", refresh_token: str = "refresh-1") -> dict:
    """构造 Sa-Token 风格令牌响应。"""
    return {
        "token_type": "Bearer",
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_in": 3600,
        "client_id": CLIENT_ID,
        "scope": "basic_profile",
    }


def _mock_snapshot(aioclient_mock, devices: list[dict] | None = None) -> None:
    """Mock 快照接口，供条目创建后的首次刷新使用。"""
    aioclient_mock.get(
        f"{API_BASE_URL}{SNAPSHOT_PATH}", json={"devices": devices or []}
    )


async def _init_user_flow(hass: HomeAssistant) -> dict:
    """发起用户流程；预先标记 my 组件已加载，让回调地址取 my.home-assistant.io。"""
    hass.config.components.add("my")
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def _finish_oauth(hass: HomeAssistant, flow_id: str, code: str = "AUTH_CODE"):
    """完成外部授权步骤并推进到令牌交换。"""
    done = await hass.config_entries.flow.async_configure(
        flow_id, user_input={"code": code, "state": {"redirect_uri": REDIRECT_URI}}
    )
    assert done["type"] is FlowResultType.EXTERNAL_STEP_DONE
    return await hass.config_entries.flow.async_configure(flow_id)


async def test_user_flow_creates_entry(hass: HomeAssistant, aioclient_mock) -> None:
    """首次添加：跳转 Vessel 授权页，回调后换取令牌并创建条目。"""
    _mock_snapshot(aioclient_mock)
    result = await _init_user_flow(hass)

    assert result["type"] is FlowResultType.EXTERNAL_STEP
    query = parse_qs(urlparse(result["url"]).query)
    assert result["url"].startswith(OAUTH2_AUTHORIZE_URL)
    assert query["client_id"] == [CLIENT_ID]
    assert query["response_type"] == ["code"]
    assert query["redirect_uri"] == [REDIRECT_URI]

    aioclient_mock.post(OAUTH2_TOKEN_URL, json=_token())
    result = await _finish_oauth(hass, result["flow_id"])

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == DEFAULT_NAME
    assert result["data"]["auth_implementation"] == DOMAIN
    assert result["data"]["token"]["access_token"] == "access-1"
    assert result["data"]["token"]["refresh_token"] == "refresh-1"
    # 令牌交换请求使用 client_secret_post，与 Sa-Token 的 /oauth2/token 约定一致
    token_calls = [call for call in aioclient_mock.mock_calls if str(call[1]) == OAUTH2_TOKEN_URL]
    assert len(token_calls) == 1
    raw_body = token_calls[0][2]
    body = {key: [str(value)] for key, value in raw_body.items()}
    assert body["grant_type"] == ["authorization_code"]
    assert body["code"] == ["AUTH_CODE"]
    assert body["client_id"] == [CLIENT_ID]
    assert body["client_secret"] == [CLIENT_SECRET]
    assert body["redirect_uri"] == [REDIRECT_URI]


async def test_single_instance_abort(hass: HomeAssistant) -> None:
    """已关联账号时再次添加直接中止。"""
    MockConfigEntry(domain=DOMAIN, data={"auth_implementation": DOMAIN, "token": {}}).add_to_hass(
        hass
    )

    result = await _init_user_flow(hass)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_reauth_flow_updates_entry(hass: HomeAssistant, aioclient_mock) -> None:
    """重新授权：确认后重新走 OAuth，成功后原地更新令牌并重载条目。"""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=DEFAULT_NAME,
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "access-old",
                "refresh_token": "refresh-old",
                "token_type": "Bearer",
                "expires_in": 3600,
                "expires_at": time.time() + 3600,
            },
        },
    )
    entry.add_to_hass(hass)
    _mock_snapshot(aioclient_mock)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    hass.config.components.add("my")
    entry.async_start_reauth(hass)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    flow_id = flows[0]["flow_id"]
    assert flows[0]["context"]["source"] == SOURCE_REAUTH

    # 第一步：确认重新授权
    result = await hass.config_entries.flow.async_configure(flow_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    # 第二步：跳转授权页
    result = await hass.config_entries.flow.async_configure(flow_id, user_input={})
    assert result["type"] is FlowResultType.EXTERNAL_STEP

    # 第三步：回调换新令牌
    aioclient_mock.post(OAUTH2_TOKEN_URL, json=_token("access-new", "refresh-new"))
    result = await _finish_oauth(hass, flow_id)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["token"]["access_token"] == "access-new"
    assert entry.data["token"]["refresh_token"] == "refresh-new"
