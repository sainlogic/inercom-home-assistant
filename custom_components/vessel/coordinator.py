"""数据更新协调器：统一轮询设备快照。"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import VesselApiClient, VesselApiError, VesselAuthError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN, MANUFACTURER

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
        self._entry_id = entry.entry_id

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
        self._async_sync_device_names(result)
        return result

    @callback
    def _async_sync_device_names(self, devices: dict[str, dict[str, Any]]) -> None:
        """更新已注册设备的云端名称，保留 HA 自定义名称和既有设备、实体标识。"""
        registry = dr.async_get(self.hass)
        for code, device in devices.items():
            registered = registry.async_get_device_by_identifier(
                (DOMAIN, code), self._entry_id
            )
            if registered is None:
                continue
            # 与实体首次注册时的回退规则一致；离线设备也允许改名。
            name = device.get("equName") or device.get("model") or MANUFACTURER
            if isinstance(name, str) and name != registered.name:
                # 只修改集成提供的 name，不覆盖用户设置的 name_by_user。
                registry.async_update_device(registered.id, name=name)
