"""Alarm control panel for CrowCloud areas."""
import logging

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    CodeFormat,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CrowCloudCoordinator

_LOGGER = logging.getLogger(__name__)

STATE_MAP = {
    "disarmed": "disarmed",
    "armed": "armed_away",
    "stay": "armed_home",
    "arming": "arming",
    "entry_delay": "pending",
    "alarm": "triggered",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: CrowCloudCoordinator = hass.data[DOMAIN][entry.entry_id]
    areas = coordinator.data.get("areas", [])
    async_add_entities(
        [CrowCloudArea(coordinator, area) for area in areas],
        update_before_add=True,
    )


class CrowCloudArea(CoordinatorEntity, AlarmControlPanelEntity):
    """Represents a CrowCloud alarm area (partition)."""

    _attr_has_entity_name = True
    _attr_code_format = None  # No code needed — cloud handles auth
    _attr_supported_features = (
        AlarmControlPanelEntityFeature.ARM_AWAY
        | AlarmControlPanelEntityFeature.ARM_HOME
    )

    def __init__(self, coordinator: CrowCloudCoordinator, area: dict) -> None:
        super().__init__(coordinator)
        self._area_id = area["id"]
        self._area_name = area.get("name", f"Area {area['id']}")
        self._attr_unique_id = f"crowcloud_area_{coordinator.api._panel_id}_{self._area_id}"
        self._attr_name = self._area_name
        self._attr_device_info = {
            "identifiers": {(DOMAIN, coordinator.api._panel_id)},
            "name": "CrowCloud Alarm",
            "manufacturer": "Crow",
            "model": "Shepherd",
        }

    def _current_area(self) -> dict:
        for area in self.coordinator.data.get("areas", []):
            if area["id"] == self._area_id:
                return area
        return {}

    @property
    def state(self) -> str | None:
        area = self._current_area()
        raw = area.get("state", "disarmed")
        # Check for alarm conditions
        if area.get("zone_alarm") or area.get("panic_alarm") or area.get("fire_alarm"):
            return "triggered"
        return STATE_MAP.get(raw, raw)

    @property
    def extra_state_attributes(self) -> dict:
        area = self._current_area()
        return {
            "ready_to_arm": area.get("ready_to_arm"),
            "ready_to_stay": area.get("ready_to_stay"),
            "exit_delay": area.get("exit_delay"),
            "zone_alarm": area.get("zone_alarm"),
            "fire_alarm": area.get("fire_alarm"),
            "panic_alarm": area.get("panic_alarm"),
        }

    async def async_alarm_arm_away(self, code=None) -> None:
        await self.coordinator.api.arm_area(self._area_id)
        await self.coordinator.async_request_refresh()

    async def async_alarm_disarm(self, code=None) -> None:
        await self.coordinator.api.disarm_area(self._area_id)
        await self.coordinator.async_request_refresh()

    async def async_alarm_arm_home(self, code=None) -> None:
        await self.coordinator.api.stay_arm_area(self._area_id)
        await self.coordinator.async_request_refresh()
