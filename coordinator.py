"""DataUpdateCoordinator for CrowCloud."""
import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import CrowCloudAPI

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=30)


class CrowCloudCoordinator(DataUpdateCoordinator):
    """Coordinator to fetch all CrowCloud data periodically."""

    def __init__(self, hass: HomeAssistant, api: CrowCloudAPI) -> None:
        self.api = api
        super().__init__(
            hass,
            _LOGGER,
            name="CrowCloud",
            update_interval=SCAN_INTERVAL,
        )

    async def _async_update_data(self) -> dict:
        """Fetch data from CrowCloud API."""
        try:
            data = await self.api.fetch_all()
            if not data:
                raise UpdateFailed("Empty response from CrowCloud API")
            return data
        except Exception as err:
            raise UpdateFailed(f"Error fetching CrowCloud data: {err}") from err
