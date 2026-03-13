from __future__ import annotations

DOMAIN = "pv_hacs"
NAME = "Solar Forecast Optimizer"

PLATFORMS = ["sensor"]

CONF_NAME = "name"
CONF_USE_HOMEASSISTANT_LOCATION = "use_homeassistant_location"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_TIMEZONE = "timezone"
CONF_ALTITUDE = "altitude"
CONF_DC_KWP = "dc_kwp"
CONF_AC_KW = "ac_kw"
CONF_PERFORMANCE_RATIO = "performance_ratio"
CONF_LOSSES = "losses"
CONF_DEGRADATION = "degradation"
CONF_TEMPERATURE_COEFFICIENT = "temperature_coefficient_pct_per_c"
CONF_GEOMETRY_MODE = "geometry_mode"
CONF_AZIMUTH = "azimuth"
CONF_TILT = "tilt"
CONF_FORECAST_INTERVAL = "forecast_interval_minutes"
CONF_SCAN_INTERVAL = "scan_interval_minutes"
CONF_FORECAST_HOURS = "forecast_horizon_hours"
CONF_ALBEDO = "albedo"
CONF_TASK = "task"
CONF_WEATHER_PROVIDER = "weather_provider"
CONF_PRODUCTION_SENSOR_ENTITY_ID = "production_sensor_entity_id"
CONF_LEARNING_ENABLED = "learning_enabled"
CONF_LEARNING_DAYS = "learning_days"

DEFAULT_NAME = "Solar Forecast"
DEFAULT_GEOMETRY_MODE = "optimized"
DEFAULT_FORECAST_INTERVAL = 60
DEFAULT_SCAN_INTERVAL = 15
DEFAULT_FORECAST_HOURS = 48
DEFAULT_ALBEDO = 0.2
DEFAULT_TASK = "maximum_yield"
DEFAULT_TEMPERATURE_COEFFICIENT = -0.40
DEFAULT_WEATHER_PROVIDER = "clear_sky"
DEFAULT_LEARNING_ENABLED = False
DEFAULT_LEARNING_DAYS = 14

GEOMETRY_MODES = ["explicit", "inferred", "optimized"]
TASK_MODES = ["forecast", "maximum_yield"]
WEATHER_PROVIDERS = ["clear_sky"]

SERVICE_RUN_ESTIMATE = "run_estimate"
ATTR_CONFIG_JSON = "config_json"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"

COORDINATOR = "coordinator"
LAST_SERVICE_RESULT = "last_service_result"
