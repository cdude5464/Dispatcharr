DEFAULT_SCHEDULES_DIRECT_FETCH_DAYS = 2
MAX_SCHEDULES_DIRECT_FETCH_DAYS = 21

SCHEDULES_DIRECT_CHANNEL_ID_FORMATS = {"default", "zap2it", "mythtv"}
SCHEDULES_DIRECT_PREVIOUSLY_SHOWN_FORMATS = {"date", "datetime"}


def _clean_string(value):
    return value.strip() if isinstance(value, str) else ""


def normalize_schedules_direct_lineups(value):
    if isinstance(value, str):
        candidates = value.split(",")
    elif isinstance(value, list):
        candidates = value
    else:
        candidates = []

    lineups = []
    seen = set()
    for item in candidates:
        lineup = _clean_string(item)
        if lineup and lineup not in seen:
            seen.add(lineup)
            lineups.append(lineup)
    return lineups


def normalize_schedules_direct_fetch_days(value):
    try:
        fetch_days = int(value)
    except (TypeError, ValueError):
        return DEFAULT_SCHEDULES_DIRECT_FETCH_DAYS
    return max(1, min(fetch_days, MAX_SCHEDULES_DIRECT_FETCH_DAYS))


def normalize_schedules_direct_custom_properties(custom_properties):
    normalized = dict(custom_properties) if isinstance(custom_properties, dict) else {}

    normalized["username"] = _clean_string(normalized.get("username"))
    normalized["password"] = _clean_string(normalized.get("password"))
    normalized["lineups"] = normalize_schedules_direct_lineups(
        normalized.get("lineups")
    )
    normalized["fetch_days"] = normalize_schedules_direct_fetch_days(
        normalized.get("fetch_days")
    )

    channel_id_format = _clean_string(normalized.get("channel_id_format")).lower()
    if channel_id_format not in SCHEDULES_DIRECT_CHANNEL_ID_FORMATS:
        channel_id_format = "default"
    normalized["channel_id_format"] = channel_id_format

    previously_shown_format = _clean_string(
        normalized.get("previously_shown_format")
    ).lower()
    if previously_shown_format not in SCHEDULES_DIRECT_PREVIOUSLY_SHOWN_FORMATS:
        previously_shown_format = "date"
    normalized["previously_shown_format"] = previously_shown_format

    return normalized


def validate_schedules_direct_custom_properties(custom_properties):
    normalized = normalize_schedules_direct_custom_properties(custom_properties)
    errors = {}

    if not normalized["username"]:
        errors["username"] = "Schedules Direct username is required."
    if not normalized["password"]:
        errors["password"] = "Schedules Direct password is required."
    if not normalized["lineups"]:
        errors["lineups"] = "At least one Schedules Direct lineup is required."

    return normalized, errors


def redact_schedules_direct_custom_properties(custom_properties):
    normalized = normalize_schedules_direct_custom_properties(custom_properties)
    normalized["password"] = ""
    return normalized


def build_schedules_direct_config(custom_properties, cache_path):
    normalized = normalize_schedules_direct_custom_properties(custom_properties)
    lines = [
        f"cache={cache_path}",
        f"channel-id-format={normalized['channel_id_format']}",
        f"previously-shown-format={normalized['previously_shown_format']}",
        f"username={normalized['username']}",
        f"password={normalized['password']}",
        "mode=lineup",
    ]
    for lineup in normalized["lineups"]:
        lines.append(f"lineup={lineup}")
    return "\n".join(lines) + "\n"
