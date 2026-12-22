"""天气平台：把气象类设备映射为一个 HA 天气实体。"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.weather import (
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_EXCEPTIONAL,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_HAIL,
    ATTR_CONDITION_LIGHTNING,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_SUNNY,
    ATTR_CONDITION_WINDY,
    ATTR_CONDITION_WINDY_VARIANT,
    WeatherEntity,
)
from homeassistant.const import (
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTR_METRICS, CATEGORY_FRIDGE
from .coordinator import VesselConfigEntry, VesselDataUpdateCoordinator
from .entity import VesselEntity

_LOGGER = logging.getLogger(__name__)

# HA 认可的全部天气状况取值；云端快照暂未提供 condition 字段，先透传校验，后续服务端补齐即可生效
VALID_CONDITIONS = frozenset(
    {
        ATTR_CONDITION_CLEAR_NIGHT,
        ATTR_CONDITION_CLOUDY,
        ATTR_CONDITION_EXCEPTIONAL,
        ATTR_CONDITION_FOG,
        ATTR_CONDITION_HAIL,
        ATTR_CONDITION_LIGHTNING,
        ATTR_CONDITION_LIGHTNING_RAINY,
        ATTR_CONDITION_PARTLYCLOUDY,
        ATTR_CONDITION_POURING,
        ATTR_CONDITION_RAINY,
        ATTR_CONDITION_SNOWY,
        ATTR_CONDITION_SNOWY_RAINY,
        ATTR_CONDITION_SUNNY,
        ATTR_CONDITION_WINDY,
        ATTR_CONDITION_WINDY_VARIANT,
    }
)


def _metric(device: dict[str, Any], key: str) -> float | None:
    """读取数值指标，缺失/非数值返回 None。"""
    value = (device.get(ATTR_METRICS) or {}).get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


class VesselWeatherEntity(VesselEntity, WeatherEntity):
    """气象站天气实体：当前实况取自室外传感器组，不提供天气预报。"""

    _attr_translation_key = "weather"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.INHG
    _attr_native_wind_speed_unit = UnitOfSpeed.METERS_PER_SECOND

    def __init__(self, coordinator: VesselDataUpdateCoordinator, device_code: str) -> None:
        """初始化天气实体。"""
        super().__init__(coordinator, device_code, "weather")

    @property
    def condition(self) -> str | None:
        """天气状况：仅当云端返回合法取值时透传。"""
        device = self._device
        if device is None:
            return None
        condition = device.get("condition")
        return condition if condition in VALID_CONDITIONS else None

    @property
    def native_temperature(self) -> float | None:
        """室外温度 ℃。"""
        return _metric(self._device, "temperatureOutdoor") if self._device else None

    @property
    def native_apparent_temperature(self) -> float | None:
        """室外体感温度 ℃。"""
        return _metric(self._device, "temperatureOutdoorFeelsLike") if self._device else None

    @property
    def native_dew_point(self) -> float | None:
        """室外露点温度 ℃；缺失时退回通用露点。"""
        device = self._device
        if device is None:
            return None
        value = _metric(device, "temperatureOutdoorDewPoint")
        return value if value is not None else _metric(device, "temperatureDewPoint")

    @property
    def humidity(self) -> float | None:
        """室外相对湿度 %。"""
        return _metric(self._device, "humidityOutdoor") if self._device else None

    @property
    def native_pressure(self) -> float | None:
        """气压 inHg：优先相对气压（海平面气压），缺失时用绝对气压。"""
        device = self._device
        if device is None:
            return None
        value = _metric(device, "pressureRelative")
        return value if value is not None else _metric(device, "pressureAbsolute")

    @property
    def native_wind_speed(self) -> float | None:
        """平均风速 m/s。"""
        return _metric(self._device, "windAverage") if self._device else None

    @property
    def native_wind_gust_speed(self) -> float | None:
        """阵风风速 m/s。"""
        return _metric(self._device, "windGust") if self._device else None

    @property
    def wind_bearing(self) -> float | None:
        """风向（度）。"""
        return _metric(self._device, "windDirect") if self._device else None

    @property
    def uv_index(self) -> float | None:
        """紫外线指数。"""
        return _metric(self._device, "uvIndex") if self._device else None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VesselConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """为每台非冰箱类设备创建一个天气实体。"""
    coordinator = entry.runtime_data
    known_unique_ids: set[str] = set()

    @callback
    def _async_add_new_entities() -> None:
        new_entities: list[WeatherEntity] = []
        for device_code, device in (coordinator.data or {}).items():
            if device.get("category") == CATEGORY_FRIDGE:
                continue
            entity = VesselWeatherEntity(coordinator, device_code)
            if entity.unique_id not in known_unique_ids:
                known_unique_ids.add(entity.unique_id)
                new_entities.append(entity)

        if new_entities:
            _LOGGER.debug("新增 %d 个 Vessel 天气实体", len(new_entities))
            async_add_entities(new_entities)

    _async_add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_entities))
