"""Lock entity for CrowCloud door locks."""
import logging

from homeassistant.components.lock import LockEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CrowCloudCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: CrowCloudCoordinator = hass.data[DOMAIN][entry.entry_id]
    locks = coordinator.data.get("doorlocks", [])
    async_add_entities(
        [CrowCloudLock(coordinator, lock) for lock in locks],
        update_before_add=True,
    )


class CrowCloudLock(CoordinatorEntity, LockEntity):
    """Represents a CrowCloud door lock."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CrowCloudCoordinator, lock: dict) -> None:
        super().__init__(coordinator)
        self._lock_id = lock["id"]
        self._attr_unique_id = f"crowcloud_lock_{coordinator.api._panel_id}_{self._lock_id}"
        self._attr_name = f"Dörrlås {self._lock_id}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, coordinator.api._panel_id)},
            "name": "CrowCloud Alarm",
            "manufacturer": "Crow",
            "model": "Shepherd",
        }

    def _current_lock(self) -> dict:
        for lock in self.coordinator.data.get("doorlocks", []):
            if lock["id"] == self._lock_id:
                return lock
        return {}

    @property
    def is_locked(self) -> bool | None:
        lock = self._current_lock()
        return lock.get("locked")

    @property
    def extra_state_attributes(self) -> dict:
        lock = self._current_lock()
        return {
            "bolt_trouble": lock.get("bolt_trouble"),
            "battery": lock.get("battery"),
            "communication_alarm": lock.get("communication_alarm"),
        }

    async def async_lock(self, **kwargs) -> None:
        await self.coordinator.api.set_doorlock(self._lock_id, True)
        await self.coordinator.async_request_refresh()

    async def async_unlock(self, **kwargs) -> None:
        await self.coordinator.api.set_doorlock(self._lock_id, False)
        await self.coordinator.async_request_refresh()
