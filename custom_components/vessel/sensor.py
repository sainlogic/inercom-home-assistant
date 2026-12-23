"""传感器平台：天气站/气象站各项监测指标与冰箱通道温度。"""

from __future__ import annotations

import logging
import re
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    LIGHT_LUX,
    PERCENTAGE,
    EntityCategory,
    UnitOfDensity,
    UnitOfElectricPotential,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfVolumetricFlux,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from .const import ATTR_CHANNELS, ATTR_METRICS, CATEGORY_FRIDGE
from .coordinator import VesselConfigEntry, VesselDataUpdateCoordinator
from .entity import VesselEntity

_LOGGER = logging.getLogger(__name__)

# 快照 metrics 里这些字段不生成实体：
# 它们是设备状态/辅助字段（如外机 A/B 通道原始值、风速瞬时值、PM 传感器状态），
# 由专门的状态实体或组合指标表达，无需逐一暴露
IGNORED_METRIC_KEYS = frozenset(
    {
        "dew_point",
        "pm2_5_status",
        "pm25status",
        "secWindDirect",
        "secWindAverage",
        "tenWindDirect",
        "tenWindAverage",
        "temperatureA",
        "temperatureB",
        "stateA",
        "stateB",
        "powerA",
        "powerB",
    }
)


def _translation_key(metric_key: str) -> str:
    """把 camelCase 指标名转成翻译 key（HA 要求 [a-z0-9-_]+ 的小写形式）。"""
    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", metric_key).lower()
    return re.sub(r"(?<=[a-z])(?=\d)", "_", snake)


def _metric_sensor(
    key: str,
    *,
    device_class: SensorDeviceClass | None = None,
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT,
    native_unit_of_measurement: str | None = None,
    entity_category: EntityCategory | None = None,
    suggested_display_precision: int | None = None,
) -> SensorEntityDescription:
    """构造一条指标实体描述；key 保持云端字段名，translation_key 为其 snake_case 形式。"""
    return SensorEntityDescription(
        key=key,
        translation_key=_translation_key(key),
        device_class=device_class,
        state_class=state_class,
        native_unit_of_measurement=native_unit_of_measurement,
        entity_category=entity_category,
        suggested_display_precision=suggested_display_precision,
    )


# 气象类设备指标实体；单位与设备影子原始单位一致（℃/inHg/m/s/mm/h/mm/lux/%/µg/m³/kPa/mV），
# 用户界面单位由 HA 自动换算（如气压 inHg → hPa、温度 ℃ → ℉）
WEATHER_METRIC_SENSORS: tuple[SensorEntityDescription, ...] = (
    # ---- 温度 ℃ ----
    _metric_sensor(
        "temperatureIndoor",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "temperatureIndoorDewPoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "temperatureOutdoor",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "temperatureOutdoorAr",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "temperatureOutdoorDewPoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "temperatureOutdoorFeelsLike",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "temperatureDewPoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "weatherProbeTemperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    # ---- 湿度 % ----
    _metric_sensor(
        "humidityIndoor",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
    ),
    _metric_sensor(
        "humidityOutdoor",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
    ),
    _metric_sensor(
        "weatherProbeHumidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
    ),
    # ---- 气压 inHg ----
    _metric_sensor(
        "pressureAbsolute",
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        native_unit_of_measurement=UnitOfPressure.INHG,
        suggested_display_precision=2,
    ),
    _metric_sensor(
        "pressureRelative",
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        native_unit_of_measurement=UnitOfPressure.INHG,
        suggested_display_precision=2,
    ),
    # ---- 风 m/s、° ----
    _metric_sensor(
        "windAverage",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "windGust",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "windDirect",
        device_class=SensorDeviceClass.WIND_DIRECTION,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
        native_unit_of_measurement=DEGREE,
        suggested_display_precision=0,
    ),
    # ---- 雨量：雨强 mm/h，其余 mm ----
    _metric_sensor(
        "rainfallRate",
        device_class=SensorDeviceClass.PRECIPITATION_INTENSITY,
        native_unit_of_measurement=UnitOfVolumetricFlux.MILLIMETERS_PER_HOUR,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "rainfall24h",
        device_class=SensorDeviceClass.PRECIPITATION,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "rainfallWeek",
        device_class=SensorDeviceClass.PRECIPITATION,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "rainfallMonth",
        device_class=SensorDeviceClass.PRECIPITATION,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "rainfallYear",
        device_class=SensorDeviceClass.PRECIPITATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "rainfallTotal",
        device_class=SensorDeviceClass.PRECIPITATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        suggested_display_precision=1,
    ),
    # ---- 光照/紫外/颗粒物/饱和水汽压差 ----
    _metric_sensor(
        "uvIndex",
        native_unit_of_measurement=None,
        suggested_display_precision=0,
    ),
    _metric_sensor(
        "sunlight",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        suggested_display_precision=0,
    ),
    _metric_sensor(
        "pm",
        device_class=SensorDeviceClass.PM25,
        native_unit_of_measurement=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        suggested_display_precision=1,
    ),
    _metric_sensor(
        "vpd",
        native_unit_of_measurement=UnitOfPressure.KPA,
        suggested_display_precision=2,
    ),
    # ---- 各传感器电源电压 mV（诊断类） ----
    _metric_sensor(
        "indoorPower",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=0,
    ),
    _metric_sensor(
        "outdoorPower",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=0,
    ),
    _metric_sensor(
        "weatherProbePower",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=0,
    ),
)

METRIC_DESCRIPTIONS: dict[str, SensorEntityDescription] = {
    description.key: description for description in WEATHER_METRIC_SENSORS
}

# 冰箱通道传感器：每个在线/离线通道各一对实体，名称由 translation_placeholders 填入通道号
FRIDGE_CHANNEL_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="temperature",
        translation_key="channel_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    SensorEntityDescription(
        key="power",
        translation_key="channel_power",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=0,
    ),
)


def _numeric_or_none(value: Any) -> float | None:
    """只接受 JSON 数值（排除 bool/字符串），其余视为无效读数。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


class VesselMetricSensor(VesselEntity, SensorEntity):
    """已登记的气象指标实体（描述驱动）。"""

    entity_description: SensorEntityDescription

    def __init__(
        self,
        coordinator: VesselDataUpdateCoordinator,
        device_code: str,
        description: SensorEntityDescription,
    ) -> None:
        """初始化指标实体。"""
        super().__init__(coordinator, device_code, f"metric_{description.key}")
        self.entity_description = description

    @property
    def native_value(self) -> StateType:
        """取快照 metrics 中的原始读数。"""
        device = self._device
        if device is None:
            return None
        metrics = device.get(ATTR_METRICS) or {}
        return _numeric_or_none(metrics.get(self.entity_description.key))


class VesselRawMetricSensor(VesselEntity, SensorEntity):
    """未登记指标兜底实体：云端新增字段后无需改代码即可先以原始数值展示。"""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: VesselDataUpdateCoordinator,
        device_code: str,
        metric_key: str,
    ) -> None:
        """初始化兜底实体；名称直接使用云端字段名。"""
        super().__init__(coordinator, device_code, f"raw_{metric_key}")
        self._metric_key = metric_key
        self._attr_name = metric_key

    @property
    def native_value(self) -> StateType:
        """取快照 metrics 中的原始读数（仅数值）。"""
        device = self._device
        if device is None:
            return None
        metrics = device.get(ATTR_METRICS) or {}
        return _numeric_or_none(metrics.get(self._metric_key))


class VesselFridgeChannelSensor(VesselEntity, SensorEntity):
    """冰箱通道传感器：只有通道在线（state=1）时才可用。"""

    entity_description: SensorEntityDescription

    def __init__(
        self,
        coordinator: VesselDataUpdateCoordinator,
        device_code: str,
        channel_id: str,
        description: SensorEntityDescription,
    ) -> None:
        """初始化通道实体。"""
        super().__init__(coordinator, device_code, f"channel_{channel_id}_{description.key}")
        self._channel_id = channel_id
        self.entity_description = description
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
    def native_value(self) -> StateType:
        """取通道字段读数。"""
        device = self._device
        if device is None:
            return None
        channel = self._channel(device)
        if channel is None:
            return None
        return _numeric_or_none(channel.get(self.entity_description.key))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VesselConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """按快照内容动态创建实体：首次加载即可用，后续云端新增设备/指标时增量补充。"""
    coordinator = entry.runtime_data
    known_unique_ids: set[str] = set()

    @callback
    def _async_add_new_entities() -> None:
        new_entities: list[SensorEntity] = []
        for device_code, device in (coordinator.data or {}).items():
            if device.get("category") == CATEGORY_FRIDGE:
                for channel in device.get(ATTR_CHANNELS) or []:
                    channel_id = channel.get("id")
                    if channel_id in (None, ""):
                        continue
                    for description in FRIDGE_CHANNEL_SENSORS:
                        entity = VesselFridgeChannelSensor(
                            coordinator, device_code, str(channel_id), description
                        )
                        if entity.unique_id not in known_unique_ids:
                            known_unique_ids.add(entity.unique_id)
                            new_entities.append(entity)
                continue

            metrics = device.get(ATTR_METRICS) or {}
            for metric_key in metrics:
                if metric_key in IGNORED_METRIC_KEYS:
                    continue
                description = METRIC_DESCRIPTIONS.get(metric_key)
                entity: SensorEntity = (
                    VesselMetricSensor(coordinator, device_code, description)
                    if description is not None
                    else VesselRawMetricSensor(coordinator, device_code, metric_key)
                )
                if entity.unique_id not in known_unique_ids:
                    known_unique_ids.add(entity.unique_id)
                    new_entities.append(entity)

        if new_entities:
            _LOGGER.debug("新增 %d 个 Vessel 传感器实体", len(new_entities))
            async_add_entities(new_entities)

    _async_add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_entities))
