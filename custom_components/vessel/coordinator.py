"""数据更新协调器：统一轮询设备快照。"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import VesselApiClient, VesselApiError, VesselAuthError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

type VesselConfigEntry = ConfigEntry[VesselDataUpdateCoordinator]


class VesselDataUpdateCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """轮询 /audio/ha/snapshot；data 结构：{equCode: 设备快照字典}。"""

    def __init__(
        self, hass: HomeAssistant, entry: VesselConfigEntry, client: VesselApiClient
    ) -> None:
        """初始化协调器。"""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """拉取快照并按 equCode 建索引。"""
        try:
            devices = await self.client.async_get_snapshot()
        except VesselAuthError as err:
            raise ConfigEntryAuthFailed("Vessel 授权已失效，请重新授权") from err
        except VesselApiError as err:
            raise UpdateFailed(f"拉取 Vessel 设备快照失败: {err}") from err

        result: dict[str, dict[str, Any]] = {}
        for device in devices:
            code = device.get("equCode")
            if isinstance(code, str) and code:
                result[code] = device
        return result
