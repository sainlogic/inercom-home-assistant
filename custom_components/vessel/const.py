"""Vessel 集成常量。"""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "vessel"
DEFAULT_NAME = "Inercom"
MANUFACTURER = "Sainlogic/Infisync"

# 云端轮询间隔：HA 集成质量规范要求云端轮询不小于 5 分钟
DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)

# ===== 服务端地址 =====
OAUTH2_AUTHORIZE_URL = "https://oauth2-test.inercom.io/oauth2/authorize"
OAUTH2_TOKEN_URL = "https://oauth2-test.inercom.io/oauth2/token"
OAUTH2_REVOKE_URL = "https://oauth2-test.inercom.io/oauth2/revoke"
API_BASE_URL = "https://audio-test.inercom.io"
SNAPSHOT_PATH = "/audio/ha/snapshot"

# OAuth2 客户端凭据：须与 vessel-oauth2 中 homeassistant client 配置一致。
# 插件代码公开分发，client-secret 不构成机密，但两端必须同步修改。
CLIENT_ID = "homeassistant"
CLIENT_SECRET = "hA7fHc2pQvLm9XkR4tYbN6wZ3sJdE8uG"

# ===== 快照字段约定（与 vessel-audio HaSnapshotService 返回结构一致） =====
# 设备大类（device.category）
CATEGORY_WEATHER = "WEATHER"
CATEGORY_FRIDGE = "FRIDGE"

# 设备级字段（device 顶层）
ATTR_EQU_CODE = "equCode"
ATTR_EQU_NAME = "equName"
ATTR_MODEL = "model"
ATTR_CATEGORY = "category"
ATTR_ONLINE = "online"
ATTR_LAST_DATA_TIME = "lastDataTime"
ATTR_RF_ONLINE = "rfOnline"
ATTR_METRICS = "metrics"
ATTR_CHANNELS = "channels"

# 冰箱通道字段（device.channels[]）
ATTR_CHANNEL_ID = "id"
ATTR_CHANNEL_INDEX = "channelIndex"
ATTR_CHANNEL_STATE = "state"
ATTR_CHANNEL_SWITCH = "sensorSwitch"
ATTR_CHANNEL_TEMPERATURE = "temperature"
ATTR_CHANNEL_POWER = "power"
ATTR_CHANNEL_ALARM = "sensorAlarm"
ATTR_CHANNEL_SEQ = "seq"
