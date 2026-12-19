"""Project a session's observations onto independent Human Lab state axes."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Observation:
    value: object
    source: str
    order: int | None
    utc: str


class SessionState:
    """Last reported values only. Radio loss marks device telemetry stale."""

    EVENTS = {
        "3025": ("audio_mode", "mode"),
        "3029": ("clasped", "clasped"),
        "302F": ("nfmi_reported", "nfmi"),
        "3007": ("on_head", "on_head"),
        "3001": ("classic_timer_s", "classic_seconds"),
        "301F": ("sleep_timer_app_s", "app_seconds"),
        "302C": ("human_battery", "battery"),
    }
    AXES = (
        "classic_local", "ble", "creator_advertising", "audio_mode", "clasped",
        "nfmi_reported", "on_head", "classic_timer_s", "sleep_timer_app_s",
        "standard_battery", "human_battery", "owner_action", "owner_audibility",
    )

    def __init__(self):
        self.axes = dict.fromkeys(self.AXES)
        self.ble_device_telemetry_stale = False

    def observe(self, axis, value, source, utc, order=None):
        if axis not in self.axes:
            raise ValueError("unknown state axis")
        previous = self.axes[axis]
        self.axes[axis] = Observation(value, source, order, utc)
        if axis == "ble" and (value == "lost" or (
                value in {"Disconnected", "disconnected"} and previous is not None
                and previous.value in {"Connected", "connected"})):
            self.ble_device_telemetry_stale = True

    def notification(self, item):
        if item["kind"] != "human_event" or item["wire_id"] not in self.EVENTS:
            return
        axis, field = self.EVENTS[item["wire_id"]]
        self.observe(axis, item["fields"][field], "gatt_event_apk_projection",
                     item["utc"], item["order"])

    def snapshot(self):
        return {"axes": {axis: None if entry is None else asdict(entry)
                         for axis, entry in self.axes.items()},
                "ble_device_telemetry_stale": self.ble_device_telemetry_stale}
