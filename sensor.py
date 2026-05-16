"""Temperature and humidity sensors for CrowCloud zones and keypads."""
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CrowCloudCoordinator

_LOGGER = logging.getLogger(__name__)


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

    # Temperature sensor per zone (all zones have temperature field)
    for zone in coordinator.data.get("zones", []):
        if zone.get("temperature") is not None:
            entities.append(CrowCloudZoneTemp(coordinator, zone))
        # Humidity for smoke/heat sensors (SMK_HEAT_S) — extra_info.humidity
        if zone.get("extra_info", {}).get("humidity") is not None:
            entities.append(CrowCloudZoneHumidity(coordinator, zone))

    # Temperature per keypad
    for kp in coordinator.data.get("keypads", []):
        if kp.get("temperature") is not None:
            entities.append(CrowCloudKeypadTemp(coordinator, kp))

    async_add_entities(entities, update_before_add=True)


class CrowCloudZoneTemp(CoordinatorEntity, SensorEntity):
    """Temperature sensor from a zone."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: CrowCloudCoordinator, zone: dict) -> None:
        super().__init__(coordinator)
        self._zone_id = zone["id"]
        zone_name = zone.get("name", f"Zone {zone['id']}")
        self._attr_unique_id = f"crowcloud_zone_temp_{coordinator.api._panel_id}_{self._zone_id}"
        self._attr_name = f"{zone_name} temperatur"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self):
        for z in self.coordinator.data.get("zones", []):
            if z["id"] == self._zone_id:
                return z.get("temperature")
        return None


class CrowCloudZoneHumidity(CoordinatorEntity, SensorEntity):
    """Humidity sensor from a smoke/heat detector zone (raw value, needs calibration)."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    # Crow reports humidity as a raw integer (e.g. 4078).
    # Divide by ~163 to get approximate %RH (empirical, may need tuning).
    _HUMIDITY_SCALE = 163.0

    def __init__(self, coordinator: CrowCloudCoordinator, zone: dict) -> None:
        super().__init__(coordinator)
        self._zone_id = zone["id"]
        zone_name = zone.get("name", f"Zone {zone['id']}")
        self._attr_unique_id = f"crowcloud_zone_humidity_{coordinator.api._panel_id}_{self._zone_id}"
        self._attr_name = f"{zone_name} luftfuktighet"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self):
        for z in self.coordinator.data.get("zones", []):
            if z["id"] == self._zone_id:
                raw = z.get("extra_info", {}).get("humidity")
                if raw is not None:
                    return round(raw / self._HUMIDITY_SCALE, 1)
        return None

    @property
    def extra_state_attributes(self):
        for z in self.coordinator.data.get("zones", []):
            if z["id"] == self._zone_id:
                return {"humidity_raw": z.get("extra_info", {}).get("humidity")}
        return {}


class CrowCloudKeypadTemp(CoordinatorEntity, SensorEntity):
    """Temperature sensor from a keypad."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: CrowCloudCoordinator, kp: dict) -> None:
        super().__init__(coordinator)
        self._kp_id = kp["id"]
        kp_name = kp.get("name", f"Keypad {kp['id']}")
        self._attr_unique_id = f"crowcloud_kp_temp_{coordinator.api._panel_id}_{self._kp_id}"
        self._attr_name = f"{kp_name} temperatur"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self):
        for kp in self.coordinator.data.get("keypads", []):
            if kp["id"] == self._kp_id:
                return kp.get("temperature")
        return None
