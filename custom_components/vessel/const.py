"""Vessel 集成常量。"""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "vessel"
DEFAULT_NAME = "Inercom"
MANUFACTURER = "Sainlogic/Infisync"

# 云端轮询间隔：HA 集成质量规范要求云端轮询不小于 5 分钟
DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)

# ===== 服务端地址 =====
# 本地联调：指向本机启动的 vessel-oauth2（19098）与 vessel-audio（19099），
# 端口取自两者 application-local.yml；正式发版前请替换为生产域名。
#   - OAUTH2_AUTHORIZE_URL 由用户浏览器打开，写 localhost 即可；
#   - OAUTH2_TOKEN_URL / API_BASE_URL 由 HA 服务端（Python 进程）请求：
#     HA 跑在 Docker（compose）里时，容器内的 localhost 是容器自己，必须用 host.docker.internal
#     访问宿主机（Docker Desktop 自带解析；Linux 引擎需给容器加 extra_hosts: host.docker.internal:host-gateway）；
#     HA 直接跑在宿主机时，这三项统一写 localhost 即可。
OAUTH2_AUTHORIZE_URL = "http://localhost:19098/oauth2/authorize"
OAUTH2_TOKEN_URL = "http://host.docker.internal:19098/oauth2/token"
OAUTH2_REVOKE_URL = "http://host.docker.internal:19098/oauth2/revoke"
API_BASE_URL = "http://host.docker.internal:19099"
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
