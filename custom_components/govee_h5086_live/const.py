"""Constants for Govee H5086 Live Power."""

DOMAIN = "govee_h5086_live"
NAME_PREFIX = "GVH5086"

CONF_INTERVAL = "poll_interval"
CONF_THRESHOLD = "running_watts"
DEFAULT_INTERVAL = 2  # seconds; the plug drops a link that is idle for ~10 s
DEFAULT_THRESHOLD = 3.0  # watts

HANDSHAKE_TIMEOUT = 6.0
STALE_AFTER = 15.0  # no reading for this long: drop the link and reconnect
UNAVAILABLE_AFTER = 45.0  # rides out a quick reconnect without flapping
BACKOFF_MIN = 5.0
BACKOFF_MAX = 60.0

STATUS_STARTING = "starting"
STATUS_NOT_SEEN = "not_seen"
STATUS_CONNECTING = "connecting"
STATUS_HANDSHAKE = "handshake"
STATUS_CONNECTED = "connected"
STATUS_NO_HANDSHAKE = "no_handshake"
STATUS_NO_DATA = "no_data"
STATUS_ERROR = "error"
STATUSES = [
    STATUS_STARTING,
    STATUS_NOT_SEEN,
    STATUS_CONNECTING,
    STATUS_HANDSHAKE,
    STATUS_CONNECTED,
    STATUS_NO_HANDSHAKE,
    STATUS_NO_DATA,
    STATUS_ERROR,
]
