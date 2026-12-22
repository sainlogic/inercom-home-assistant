"""配置流程：通过 Vessel OAuth2 完成账号关联。"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlowResult
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.config_entry_oauth2_flow import AbstractOAuth2FlowHandler

from .const import (
    CLIENT_ID,
    CLIENT_SECRET,
    DEFAULT_NAME,
    DOMAIN,
    OAUTH2_AUTHORIZE_URL,
    OAUTH2_TOKEN_URL,
)


class VesselConfigFlow(AbstractOAuth2FlowHandler, domain=DOMAIN):
    """单实例账号关联流程：用户点击添加即跳转 Vessel 授权页，无需手动选择实现。"""

    DOMAIN = DOMAIN
    VERSION = 1

    @property
    def logger(self) -> logging.Logger:
        """日志器。"""
        return logging.getLogger(__name__)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """入口：仅允许关联一个 Vessel 账号，登录会话本身即代表用户身份。"""
        if self.source != SOURCE_REAUTH and self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        # 只有一个固定实现，跳过 AbstractOAuth2FlowHandler 的实现选择步骤
        self.flow_impl = config_entry_oauth2_flow.LocalOAuth2Implementation(
            self.hass,
            DOMAIN,
            CLIENT_ID,
            CLIENT_SECRET,
            OAUTH2_AUTHORIZE_URL,
            OAUTH2_TOKEN_URL,
        )
        return await self.async_step_auth(user_input)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """令牌失效后由 HA 触发：先让用户确认再重新授权。"""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """重新授权确认页。"""
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        return await self.async_step_user()

    async def async_oauth_create_entry(self, data: dict[str, Any]) -> ConfigFlowResult:
        """拿到令牌后：重新授权则原地更新并重载，首次关联则创建条目。"""
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data_updates=data
            )
        return self.async_create_entry(title=DEFAULT_NAME, data=data)
