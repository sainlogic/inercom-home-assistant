"""二进制传感器平台：设备在线状态、室外机射频链路、冰箱通道报警。"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTR_CHANNELS, ATTR_RF_ONLINE, CATEGORY_FRIDGE
from .coordinator import VesselConfigEntry, VesselDataUpdateCoordinator
from .entity import VesselEntity

_LOGGER = logging.getLogger(__name__)

CONNECTIVITY_DESCRIPTION = BinarySensorEntityDescription(
    key="connectivity",
    translation_key="connectivity",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
)

RF_CONNECT_DESCRIPTION = BinarySensorEntityDescription(
    key="rf_connect",
    translation_key="rf_connect",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
)

CHANNEL_ALARM_DESCRIPTION = BinarySensorEntityDescription(
    key="channel_alarm",
    translation_key="channel_alarm",
    device_class=BinarySensorDeviceClass.PROBLEM,
)


class VesselConnectivitySensor(VesselEntity, BinarySensorEntity):
    """设备在线状态：设备离线时实体仍可用，状态为「断开」。"""

    entity_description = CONNECTIVITY_DESCRIPTION

    def __init__(self, coordinator: VesselDataUpdateCoordinator, device_code: str) -> None:
        """初始化在线状态实体。"""
        super().__init__(coordinator, device_code, "connectivity")

    def _is_available(self, device: dict[str, Any]) -> bool:
        """设备仍在账号绑定列表里就可用，否则无法表达离线状态。"""
        return True

    @property
    def is_on(self) -> bool | None:
        """快照 online=true 表示在线。"""
        device = self._device
        if device is None:
            return None
        return bool(device.get("online"))


class VesselRfConnectSensor(VesselEntity, BinarySensorEntity):
    """室外机与室内主机的射频链路状态（仅气象类设备提供 rfOnline 字段时创建）。"""

    entity_description = RF_CONNECT_DESCRIPTION

    def __init__(self, coordinator: VesselDataUpdateCoordinator, device_code: str) -> None:
        """初始化射频链路实体。"""
        super().__init__(coordinator, device_code, "rf_connect")

    @property
    def is_on(self) -> bool | None:
        """快照 rfOnline=true 表示链路正常。"""
        device = self._device
        if device is None:
            return None
        rf_online = device.get(ATTR_RF_ONLINE)
        return None if rf_online is None else bool(rf_online)


class VesselChannelAlarmSensor(VesselEntity, BinarySensorEntity):
    """冰箱通道报警：sensorAlarm 非 0 即报警；通道掉线或字段缺失时不可用。"""

    entity_description = CHANNEL_ALARM_DESCRIPTION

    def __init__(
        self, coordinator: VesselDataUpdateCoordinator, device_code: str, channel_id: str
    ) -> None:
        """初始化通道报警实体。"""
        super().__init__(coordinator, device_code, f"channel_{channel_id}_alarm")
        self._channel_id = channel_id
        self._attr_translation_placeholders = {"channel": channel_id}

    def _channel(self, device: dict[str, Any]) -> dict[str, Any] | None:
        """按通道 id 查找通道快照。"""
        for channel in device.get(ATTR_CHANNELS) or []:
            if str(channel.get("id")) == self._channel_id:
                return channel
        return None

    def _is_available(self, device: dict[str, Any]) -> bool:
        """通道被移除或掉线（state != 1）时不可用。"""
        channel = self._channel(device)
        return channel is not None and channel.get("state") == 1

    @property
    def is_on(self) -> bool | None:
        """sensorAlarm 非 0 表示报警。"""
        device = self._device
        if device is None:
            return None
        channel = self._channel(device)
        if channel is None:
            return None
        alarm = channel.get("sensorAlarm")
        if alarm is None:
            return None
        return alarm != 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VesselConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """按快照内容动态创建二进制传感器实体。"""
    coordinator = entry.runtime_data
    known_unique_ids: set[str] = set()

    @callback
    def _async_add_new_entities() -> None:
        new_entities: list[BinarySensorEntity] = []
        for device_code, device in (coordinator.data or {}).items():
            connectivity = VesselConnectivitySensor(coordinator, device_code)
            if connectivity.unique_id not in known_unique_ids:
                known_unique_ids.add(connectivity.unique_id)
                new_entities.append(connectivity)

            if device.get("category") == CATEGORY_FRIDGE:
                for channel in device.get(ATTR_CHANNELS) or []:
                    channel_id = channel.get("id")
                    if channel_id in (None, ""):
                        continue
                    alarm = VesselChannelAlarmSensor(coordinator, device_code, str(channel_id))
                    if alarm.unique_id not in known_unique_ids:
                        known_unique_ids.add(alarm.unique_id)
                        new_entities.append(alarm)
                continue

            # 离线设备的快照不含 rfOnline；等设备首次在线出现该字段后自动补建
            if device.get(ATTR_RF_ONLINE) is not None:
                rf_sensor = VesselRfConnectSensor(coordinator, device_code)
                if rf_sensor.unique_id not in known_unique_ids:
                    known_unique_ids.add(rf_sensor.unique_id)
                    new_entities.append(rf_sensor)

        if new_entities:
            _LOGGER.debug("新增 %d 个 Vessel 二进制传感器实体", len(new_entities))
            async_add_entities(new_entities)

    _async_add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_entities))
