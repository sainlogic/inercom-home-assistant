# Inercom for Home Assistant

Custom Home Assistant integration for **Inercom** (Vessel) weather stations and fridge temperature sensors. Devices are linked to Home Assistant through the Inercom OAuth2 cloud service — no local network configuration or MQTT broker required.

## Features

- **OAuth2 account linking** — sign in with your Vessel account in the Home Assistant UI; all devices bound to the account are discovered automatically.
- **Weather station** — a `weather` entity (outdoor temperature, feels-like, dew point, humidity, pressure, wind speed/gust/direction, UV index) plus individual sensor entities for every indoor/outdoor/probe metric and rain gauge reading.
- **Fridge sensors** — per-channel temperature and probe voltage sensors, channel alarm and connectivity binary sensors.
- **Forward compatible** — cloud fields that do not yet have a dedicated entity are exposed as raw numeric sensors (named after the cloud field), so new measurements appear without updating the integration.
- **Cloud polling** every 5 minutes.
- **Device name updates** — names changed in the Inercom app are synchronized on the next successful poll. Names customized in Home Assistant are preserved, and existing device/entity IDs stay unchanged.

## Installation

Requires Home Assistant **2026.10.0** or newer.

### Marketplace (recommended)

1. In Home Assistant open **Marketplace** from the sidebar.
2. Open the **Integrations** category, search for **Inercom** and install it.
3. Restart Home Assistant.

If **Inercom** does not appear in the Marketplace catalog yet, add this repository as a custom repository:

1. In Home Assistant open **Marketplace → Integrations**, then add a custom repository with the URL `https://github.com/sainlogic/inercom-home-assistant` and category **Integration** (connect your GitHub account if prompted).
2. Search for **Inercom**, install it and restart Home Assistant.

### Manual

Copy `custom_components/vessel` into your Home Assistant `config/custom_components/` directory and restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & Services → Add Integration** and search for **Inercom**.
2. You are redirected to the Inercom authorization page. Sign in and approve the request.
3. After the callback completes, the config entry is created and your devices appear.

Only one Inercom account can be linked per Home Assistant instance.

If the authorization expires or is revoked, Home Assistant shows a **Re-authenticate** notification; follow it to sign in again. Tokens are refreshed automatically before each request.

## Entities

Entity names are translated (English, Simplified Chinese) and prefixed by the device name configured in the Inercom app.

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

Run the tests with Python 3.14:

```bash
pip install -r requirements_test.txt
pytest
```

Cloud endpoints and the OAuth2 client credentials live in `custom_components/vessel/const.py`; the `homeassistant` OAuth2 client must be configured on the Inercom authorization server (`vessel-oauth2`) with `client_id` / `client_secret` matching those constants.
