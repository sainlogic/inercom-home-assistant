"""集成加载、实体状态与诊断信息测试。"""

from __future__ import annotations

import time

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vessel.const import (
    API_BASE_URL,
    CLIENT_ID,
    DEFAULT_NAME,
    DOMAIN,
    OAUTH2_REVOKE_URL,
    SNAPSHOT_PATH,
)
from custom_components.vessel.diagnostics import (
    REDACTED,
    async_get_config_entry_diagnostics,
)

SNAPSHOT_URL = f"{API_BASE_URL}{SNAPSHOT_PATH}"

WEATHER_DEVICE = {
    "equCode": "WEQ-001",
    "equName": "Office",
    "model": "WS3800",
    "category": "WEATHER",
    "online": True,
    "lastDataTime": 1730000000000,
    "rfOnline": True,
    "metrics": {
        "temperatureIndoor": 22.5,
        "temperatureOutdoor": 12.3,
        "temperatureOutdoorDewPoint": 8.2,
        "temperatureOutdoorFeelsLike": 10.1,
        "humidityIndoor": 48,
        "humidityOutdoor": 76,
        "pressureAbsolute": 29.5,
        "pressureRelative": 29.92,
        "windAverage": 3.4,
        "windGust": 6.1,
        "windDirect": 180,
        "rainfallRate": 1.2,
        "rainfall24h": 4.5,
        "rainfallTotal": 120.3,
        "uvIndex": 3,
        "sunlight": 15000,
        "pm": 8.5,
        "vpd": 0.65,
        "indoorPower": 4100,
        # 以下两个字段：dew_point 应被忽略，mysteryMetric 应走兜底实体
        "dew_point": 7.7,
        "mysteryMetric": 42,
    },
    "channels": [],
}

FRIDGE_DEVICE = {
    "equCode": "FRG-001",
    "equName": "Kitchen Fridge",
    "model": "FR900",
    "category": "FRIDGE",
    "online": True,
    "lastDataTime": 1730000001000,
    "metrics": {},
    "channels": [
        {
            "id": "1",
            "channelIndex": 1,
            "state": 1,
            "sensorSwitch": 1,
            "temperature": -18.2,
            "power": 3050,
            "sensorAlarm": 1,
            "seq": 11,
        },
        {
            "id": "2",
            "channelIndex": 2,
            "state": 1,
            "sensorSwitch": 1,
            "temperature": 4.5,
            "power": 3100,
            "sensorAlarm": 0,
            "seq": 10,
        },
        {"id": "3", "channelIndex": 3, "state": 0},
    ],
}

OFFLINE_DEVICE = {
    "equCode": "WEQ-002",
    "equName": "Garden",
    "model": "WS3800",
    "category": "WEATHER",
    "online": False,
    "metrics": {},
    "channels": [],
}


def _mock_snapshot(aioclient_mock, devices: list[dict]) -> None:
    """Mock 快照接口。"""
    aioclient_mock.get(SNAPSHOT_URL, json={"devices": devices})


async def _setup_entry(hass: HomeAssistant, aioclient_mock, devices: list[dict]) -> MockConfigEntry:
    """创建并加载配置条目。"""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=DEFAULT_NAME,
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "access-1",
                "refresh_token": "refresh-1",
                "token_type": "Bearer",
                "expires_in": 3600,
                "expires_at": time.time() + 3600,
                "client_id": CLIENT_ID,
            },
        },
    )
    entry.add_to_hass(hass)
    _mock_snapshot(aioclient_mock, devices)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _state(hass: HomeAssistant, platform: str, unique_id: str) -> str | None:
    """按 unique_id 查实体并返回状态值。"""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id is not None, f"实体未创建: {platform} {unique_id}"
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


def _entity_id(hass: HomeAssistant, platform: str, unique_id: str) -> str | None:
    """按 unique_id 查实体 ID。"""
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)


def _to_hpa(value: float, unit: str | None) -> float:
    """把气压读数换算成 hPa，兼容不同 HA 版本公制气压显示单位（hPa / Pa）。"""
    factors = {"hPa": 1.0, "Pa": 0.01, "inHg": 33.8638866667, "psi": 68.9475729}
    assert unit in factors, f"意外的气压显示单位: {unit}"
    return value * factors[unit]


def _pressure_state(hass: HomeAssistant, unique_id: str) -> tuple[float, str | None]:
    """返回气压传感器状态值与显示单位。"""
    entity_id = _entity_id(hass, "sensor", unique_id)
    assert entity_id is not None, f"实体未创建: {unique_id}"
    state = hass.states.get(entity_id)
    assert state is not None
    return float(state.state), state.attributes.get("unit_of_measurement")


def _to_ms(value: float, unit: str | None) -> float:
    """把风速读数换算成 m/s，兼容不同 HA 版本公制风速显示单位（m/s 或 km/h）。"""
    factors = {"m/s": 1.0, "km/h": 1 / 3.6, "mph": 0.44704, "ft/s": 0.3048}
    assert unit in factors, f"意外的风速显示单位: {unit}"
    return value * factors[unit]


async def test_setup_creates_entities(hass: HomeAssistant, aioclient_mock) -> None:
    """加载后仅创建传感器与二进制传感器，保留所有独立测量值。"""
    entry = await _setup_entry(
        hass, aioclient_mock, [WEATHER_DEVICE, FRIDGE_DEVICE, OFFLINE_DEVICE]
    )
    assert entry.runtime_data is not None

    # ---- 气象设备：已登记指标 ----
    assert _state(hass, "sensor", "WEQ-001_metric_temperatureOutdoor") == "12.3"
    assert _state(hass, "sensor", "WEQ-001_metric_temperatureIndoor") == "22.5"
    assert _state(hass, "sensor", "WEQ-001_metric_humidityOutdoor") == "76.0"
    # 气压原生单位 inHg，HA 公制系统下展示换算后的 hPa（或 Pa）
    pressure, pressure_unit = _pressure_state(hass, "WEQ-001_metric_pressureRelative")
    assert _to_hpa(pressure, pressure_unit) == pytest.approx(1013.2075, abs=0.05)
    wind_id = _entity_id(hass, "sensor", "WEQ-001_metric_windAverage")
    assert wind_id is not None
    wind_state = hass.states.get(wind_id)
    assert wind_state is not None
    # 风速原生单位 m/s，HA 公制系统下可能展示为 km/h
    assert _to_ms(
        float(wind_state.state), wind_state.attributes.get("unit_of_measurement")
    ) == pytest.approx(3.4, abs=0.01)
    assert _state(hass, "sensor", "WEQ-001_metric_rainfallTotal") == "120.3"
    assert _state(hass, "sensor", "WEQ-001_metric_pm") == "8.5"
    assert _state(hass, "sensor", "WEQ-001_metric_indoorPower") == "4100.0"

    # ---- 气象设备：忽略字段不建实体，未知字段走兜底实体 ----
    assert _entity_id(hass, "sensor", "WEQ-001_raw_dew_point") is None
    assert _state(hass, "sensor", "WEQ-001_raw_mysteryMetric") == "42.0"

    # ---- 二进制传感器 ----
    assert _state(hass, "binary_sensor", "WEQ-001_connectivity") == "on"
    assert _state(hass, "binary_sensor", "WEQ-001_rf_connect") == "on"

    # ---- 不创建缺少天气状况的汇总实体，各项读数仍有独立传感器 ----
    assert _entity_id(hass, "weather", "WEQ-001_weather") is None
    for metric, expected in {
        "temperatureOutdoorFeelsLike": 10.1,
        "temperatureOutdoorDewPoint": 8.2,
        "windDirect": 180,
        "uvIndex": 3,
        "sunlight": 15000,
    }.items():
        assert float(_state(hass, "sensor", f"WEQ-001_metric_{metric}")) == expected
    gust_id = _entity_id(hass, "sensor", "WEQ-001_metric_windGust")
    assert gust_id is not None
    gust = hass.states.get(gust_id)
    assert gust is not None
    assert _to_ms(
        float(gust.state), gust.attributes.get("unit_of_measurement")
    ) == pytest.approx(6.1, abs=0.01)

    # ---- 冰箱：通道传感器、告警、掉线通道不可用 ----
    assert _state(hass, "sensor", "FRG-001_channel_1_temperature") == "-18.2"
    assert _state(hass, "sensor", "FRG-001_channel_2_temperature") == "4.5"
    assert _state(hass, "sensor", "FRG-001_channel_1_power") == "3050.0"
    assert _state(hass, "binary_sensor", "FRG-001_channel_1_alarm") == "on"
    assert _state(hass, "binary_sensor", "FRG-001_channel_2_alarm") == "off"
    assert _state(hass, "binary_sensor", "FRG-001_connectivity") == "on"
    assert _state(hass, "sensor", "FRG-001_channel_3_temperature") == "unavailable"
    assert _state(hass, "binary_sensor", "FRG-001_channel_3_alarm") == "unavailable"
    # 冰箱类设备不创建天气实体与射频链路实体
    assert _entity_id(hass, "weather", "FRG-001_weather") is None
    assert _entity_id(hass, "binary_sensor", "FRG-001_rf_connect") is None

    # ---- 离线设备：仅在线状态实体可用且为「断开」，其余不可用 ----
    assert _state(hass, "binary_sensor", "WEQ-002_connectivity") == "off"
    assert _entity_id(hass, "weather", "WEQ-002_weather") is None
    assert _entity_id(hass, "sensor", "WEQ-002_metric_temperatureOutdoor") is None


async def test_new_metric_added_dynamically(hass: HomeAssistant, aioclient_mock) -> None:
    """云端新增指标字段后，下次轮询自动补建实体。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])
    assert _entity_id(hass, "sensor", "WEQ-001_metric_rainfallMonth") is None

    updated = {**WEATHER_DEVICE, "metrics": {**WEATHER_DEVICE["metrics"], "rainfallMonth": 66.6}}
    aioclient_mock.clear_requests()
    _mock_snapshot(aioclient_mock, [updated])

    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, "sensor", "WEQ-001_metric_rainfallMonth") == "66.6"


async def test_new_device_creates_only_sensor_entities(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """后续轮询发现新气象设备时，创建其传感器而不创建天气实体。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])
    original_id = _entity_id(hass, "sensor", "WEQ-001_metric_temperatureOutdoor")
    new_device = {**WEATHER_DEVICE, "equCode": "WEQ-003", "equName": "Balcony"}
    aioclient_mock.clear_requests()
    _mock_snapshot(aioclient_mock, [WEATHER_DEVICE, new_device])

    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, "sensor", "WEQ-003_metric_temperatureOutdoor") == "12.3"
    assert _state(hass, "binary_sensor", "WEQ-003_connectivity") == "on"
    assert _state(hass, "binary_sensor", "WEQ-003_rf_connect") == "on"
    assert _entity_id(hass, "weather", "WEQ-003_weather") is None
    assert _entity_id(hass, "sensor", "WEQ-001_metric_temperatureOutdoor") == original_id


async def test_reload_preserves_sensor_ids(hass: HomeAssistant, aioclient_mock) -> None:
    """重载后独立传感器 ID 稳定，且不恢复天气实体。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])
    registry = er.async_get(hass)
    original_ids = {
        entity.unique_id: entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert original_ids

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert {
        entity.unique_id: entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
    } == original_ids
    assert _state(hass, "sensor", "WEQ-001_metric_temperatureOutdoor") == "12.3"
    assert _entity_id(hass, "weather", "WEQ-001_weather") is None


async def test_unload_entry(hass: HomeAssistant, aioclient_mock) -> None:
    """卸载集成成功。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_diagnostics_redacts_tokens(hass: HomeAssistant, aioclient_mock) -> None:
    """诊断信息导出设备快照，但令牌必须打码。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["entry"]["title"] == DEFAULT_NAME
    token = diagnostics["entry"]["token"]
    assert token["access_token"] == REDACTED
    assert token["refresh_token"] == REDACTED
    assert "access-1" not in str(diagnostics)
    assert diagnostics["coordinator"]["last_update_success"] is True
    assert "WEQ-001" in diagnostics["coordinator"]["devices"]


async def test_remove_entry_revokes_refresh_token(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """删除集成（取消账号绑定）时调用 RFC 7009 吊销端点提交 refresh_token。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])
    aioclient_mock.clear_requests()
    aioclient_mock.post(OAUTH2_REVOKE_URL, status=200)

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert len(aioclient_mock.mock_calls) == 1
    method, url, data, _ = aioclient_mock.mock_calls[0]
    assert method.lower() == "post"
    assert str(url) == OAUTH2_REVOKE_URL
    assert data == {"token": "refresh-1", "token_type_hint": "refresh_token"}


async def test_remove_entry_falls_back_to_access_token(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """条目中无 refresh_token 时退回吊销 access_token。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])
    hass.config_entries.async_update_entry(
        entry,
        data={
            **entry.data,
            "token": {
                "access_token": "access-only",
                "token_type": "Bearer",
                "expires_at": time.time() + 3600,
            },
        },
    )
    aioclient_mock.clear_requests()
    aioclient_mock.post(OAUTH2_REVOKE_URL, status=200)

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert len(aioclient_mock.mock_calls) == 1
    assert aioclient_mock.mock_calls[0][2] == {
        "token": "access-only",
        "token_type_hint": "access_token",
    }


async def test_remove_entry_succeeds_when_revoke_unreachable(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """吊销接口不可达时只记日志，不阻断本地删除条目。"""
    entry = await _setup_entry(hass, aioclient_mock, [WEATHER_DEVICE])
    aioclient_mock.clear_requests()
    aioclient_mock.post(OAUTH2_REVOKE_URL, exc=aiohttp.ClientConnectionError("boom"))

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    assert len(aioclient_mock.mock_calls) == 1
