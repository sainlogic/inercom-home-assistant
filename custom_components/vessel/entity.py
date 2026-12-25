"""实体公共基类。"""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import VesselDataUpdateCoordinator


class VesselEntity(CoordinatorEntity[VesselDataUpdateCoordinator]):
    """绑定单台设备的实体基类：统一 unique_id、设备信息与在线可用性。"""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: VesselDataUpdateCoordinator, device_code: str, unique_suffix: str
    ) -> None:
        """初始化实体。"""
        super().__init__(coordinator)
        self._device_code = device_code
        self._attr_unique_id = f"{device_code}_{unique_suffix}"

    @property
    def _device(self) -> dict[str, Any] | None:
        """当前设备在最近一次快照中的数据；设备被解绑后为 None。"""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._device_code)

    def _is_available(self, device: dict[str, Any]) -> bool:
        """默认要求设备在线；在线状态类实体可覆写。"""
        return bool(device.get("online"))

    @property
    def available(self) -> bool:
        """协调器可用且设备满足可用条件。"""
        if not super().available:
            return False
        device = self._device
        return device is not None and self._is_available(device)

    @property
    def device_info(self) -> DeviceInfo:
        """实体首次注册所需信息；后续设备名称由协调器显式同步到注册表。"""
        device = self._device or {}
        model = device.get("model") or MANUFACTURER
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_code)},
            name=device.get("equName") or model,
            manufacturer=MANUFACTURER,
            model=model,
        )
