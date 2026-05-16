"""Binary sensors for CrowCloud zones and trouble states."""
import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CrowCloudCoordinator

_LOGGER = logging.getLogger(__name__)

# Maps type_friendly to HA device class
TYPE_DEVICE_CLASS = {
    "MAG": BinarySensorDeviceClass.DOOR,
    "VIB": BinarySensorDeviceClass.VIBRATION,
    "CAM2": BinarySensorDeviceClass.MOTION,
    "SMK_HEAT_S": BinarySensorDeviceClass.SMOKE,
    "FLD": BinarySensorDeviceClass.MOISTURE,
    "PIR": BinarySensorDeviceClass.MOTION,
}

TROUBLE_SENSORS = {
    "mains_fail": ("Nätspänning saknas", BinarySensorDeviceClass.PROBLEM),
    "low_battery": ("Lågt batteri", BinarySensorDeviceClass.BATTERY),
    "ethernet_fail": ("Ethernet-fel", BinarySensorDeviceClass.CONNECTIVITY),
    "gsm_line_fail": ("GSM-fel", BinarySensorDeviceClass.CONNECTIVITY),
    "rf_jamming_alarm": ("RF-störning", BinarySensorDeviceClass.TAMPER),
    "panel_tamper": ("Panel sabotage", BinarySensorDeviceClass.TAMPER),
    "fire_alarm": ("Brandlarm", BinarySensorDeviceClass.SMOKE),
    "panic_alarm": ("Paniklarm", BinarySensorDeviceClass.SAFETY),
}

DEVICE_INFO = {
    "identifiers": None,  # set per coordinator
    "name": "CrowCloud Alarm",
    "manufacturer": "Crow",
    "model": "Shepherd",
}


def _device_info(coordinator):
    return {
        "identifiers": {(DOMAIN, coordinator.api._panel_id)},
        "name": "CrowCloud Alarm",
        "manufacturer": "Crow",
        "model": "Shepherd",
    }


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: CrowCloudCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities = []
    for zone in coordinator.data.get("zones", []):
        entities.append(CrowCloudZone(coordinator, zone))

    for key, (name, device_class) in TROUBLE_SENSORS.items():
        entities.append(CrowCloudTrouble(coordinator, key, name, device_class))

    async_add_entities(entities, update_before_add=True)


class CrowCloudZone(CoordinatorEntity, BinarySensorEntity):
    """A zone (detector) from the CrowCloud panel."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CrowCloudCoordinator, zone: dict) -> None:
        super().__init__(coordinator)
        self._zone_id = zone["id"]
        self._attr_unique_id = f"crowcloud_zone_{coordinator.api._panel_id}_{self._zone_id}"
        self._attr_name = zone.get("name", f"Zone {zone['id']}")
        self._attr_device_class = TYPE_DEVICE_CLASS.get(
            zone.get("type_friendly"), BinarySensorDeviceClass.MOTION
        )
        self._attr_device_info = _device_info(coordinator)

    def _zone(self) -> dict:
        for z in self.coordinator.data.get("zones", []):
            if z["id"] == self._zone_id:
                return z
        return {}

    @property
    def is_on(self) -> bool:
        """True when zone is triggered/open/active."""
        z = self._zone()
        # 'state' is the primary field: True = sensor triggered/open
        return bool(
            z.get("state")
            or z.get("open_alarm")
            or z.get("confirmed_alarm")
            or z.get("tamper_alarm")
        )

    @property
    def extra_state_attributes(self) -> dict:
        z = self._zone()
        attrs = {
            "type": z.get("type_friendly"),
            "bypass": z.get("bypass"),
            "tamper_alarm": z.get("tamper_alarm"),
            "open_alarm": z.get("open_alarm"),
            "supervision_alarm": z.get("supervision_alarm"),
            "rssi_bars": z.get("rssi_bars"),
            "battery_mv": z.get("battery"),
            "battery_low": z.get("battery_low"),
            "active": z.get("active"),
        }
        if z.get("temperature") is not None:
            attrs["temperature"] = z.get("temperature")
        if z.get("extra_info", {}).get("humidity") is not None:
            attrs["humidity_raw"] = z["extra_info"]["humidity"]
        return attrs


class CrowCloudTrouble(CoordinatorEntity, BinarySensorEntity):
    """A trouble/fault indicator from the CrowCloud panel."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, key, name, device_class) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"crowcloud_trouble_{coordinator.api._panel_id}_{key}"
        self._attr_name = name
        self._attr_device_class = device_class
        self._attr_device_info = _device_info(coordinator)

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.get("troubles", {}).get(self._key, False))
