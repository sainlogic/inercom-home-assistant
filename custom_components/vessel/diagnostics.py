"""诊断信息：导出集成运行状态，令牌一律打码。"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import VesselConfigEntry

REDACTED = "**REDACTED**"
_TOKEN_FIELDS = ("access_token", "refresh_token", "id_token")


def _redact_token(token: Any) -> Any:
    """复制令牌字典并遮蔽敏感字段。"""
    if not isinstance(token, dict):
        return token
    return {
        key: REDACTED if key in _TOKEN_FIELDS and value is not None else value
        for key, value in token.items()
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VesselConfigEntry
) -> dict[str, Any]:
    """返回配置条目诊断数据（可在 HA「下载诊断信息」中获取）。"""
    coordinator = entry.runtime_data
    return {
        "entry": {
            "title": entry.title,
            "auth_implementation": entry.data.get("auth_implementation"),
            "token": _redact_token(entry.data.get("token")),
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval_seconds": (
                coordinator.update_interval.total_seconds()
                if coordinator.update_interval
                else None
            ),
            "devices": coordinator.data,
        },
    }
