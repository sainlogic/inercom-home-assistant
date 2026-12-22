# Vessel for Home Assistant

Custom Home Assistant integration for **Vessel** weather stations and fridge temperature sensors. Devices are linked to Home Assistant through Vessel's OAuth2 cloud service — no local network configuration or MQTT broker required.

## Features

- **OAuth2 account linking** — sign in with your Vessel account in the Home Assistant UI; all devices bound to the account are discovered automatically.
- **Weather station** — a `weather` entity (outdoor temperature, feels-like, dew point, humidity, pressure, wind speed/gust/direction, UV index) plus individual sensor entities for every indoor/outdoor/probe metric and rain gauge reading.
- **Fridge sensors** — per-channel temperature and probe voltage sensors, channel alarm and connectivity binary sensors.
- **Forward compatible** — cloud fields that do not yet have a dedicated entity are exposed as raw numeric sensors (named after the cloud field), so new measurements appear without updating the integration.
- **Cloud polling** every 5 minutes.

## Installation

### HACS (custom repository)

1. In Home Assistant open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://gitee.com/vessel/vessel-hacs` (or the GitHub repository once published) with category **Integration**.
3. Search for **Vessel**, install it and restart Home Assistant.

### Manual

Copy `custom_components/vessel` into your Home Assistant `config/custom_components/` directory and restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & Services → Add Integration** and search for **Vessel**.
2. You are redirected to the Vessel authorization page. Sign in and approve the request.
3. After the callback completes, the config entry is created and your devices appear.

Only one Vessel account can be linked per Home Assistant instance.

If the authorization expires or is revoked, Home Assistant shows a **Re-authenticate** notification; follow it to sign in again. Tokens are refreshed automatically before each request.

## Entities

Entity names are translated (English, Simplified Chinese) and prefixed by the device name configured in the Vessel app.

### Weather station

| Platform | Entity | Notes |
| --- | --- | --- |
| `weather` | Weather | Current conditions from the outdoor sensor group. Forecasts are not supported. |
| `sensor` | Indoor / outdoor / probe temperature, dew point, apparent temperature, feels-like | °C (converted automatically for display) |
| `sensor` | Indoor / outdoor / probe humidity | % |
| `sensor` | Absolute / relative pressure | inHg |
| `sensor` | Wind speed, wind gust | m/s |
| `sensor` | Wind direction | ° |
| `sensor` | Rainfall rate | mm/h |
| `sensor` | Rainfall 24 h / week / month | mm |
| `sensor` | Rainfall year / total | mm, total increasing |
| `sensor` | UV index, sunlight (lx), PM2.5 (µg/m³), vapor pressure deficit (kPa) | |
| `sensor` | Indoor / outdoor unit voltage, probe voltage | mV, diagnostic |
| `binary_sensor` | Connectivity | Device online state |
| `binary_sensor` | Outdoor sensor link | RF link between outdoor and indoor unit |

### Fridge sensor

| Platform | Entity | Notes |
| --- | --- | --- |
| `sensor` | Channel *N* temperature | °C, unavailable while the channel is offline |
| `sensor` | Channel *N* voltage | mV, diagnostic |
| `binary_sensor` | Channel *N* alarm | Problem sensor, unavailable while the channel is offline |
| `binary_sensor` | Connectivity | Device online state |

## Troubleshooting

- **Devices show as unavailable** — a device is marked unavailable when the cloud reports it offline. Offline devices are still listed; entities recover automatically when data arrives again.
- **Unknown metric entities** — sensors named after raw cloud fields (for example `mysteryMetric`) are placeholders for fields that do not have a dedicated entity yet.
- **Diagnostics** — download diagnostics from the integration page to inspect the latest device snapshot. Access and refresh tokens are always redacted.

## Development

The repository layout follows the standard Home Assistant custom integration structure:

```
custom_components/vessel/   integration source
tests/                      pytest suite (pytest-homeassistant-custom-component)
```

Run the tests with:

```bash
pip install -r requirements_test.txt
pytest
```

Cloud endpoints and the OAuth2 client credentials live in `custom_components/vessel/const.py`; the `homeassistant` OAuth2 client must be configured on the Vessel authorization server (`vessel-oauth2`) with `client_id` / `client_secret` matching those constants.
