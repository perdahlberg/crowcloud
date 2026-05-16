"""Config flow for CrowCloud integration."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_USERNAME, CONF_PASSWORD

from .api import CrowCloudAPI
from .const import DOMAIN, CONF_PANEL_ID

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(CONF_PANEL_ID): str,
    }
)


class CrowCloudConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the CrowCloud config flow."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            api = CrowCloudAPI(
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
                panel_id=user_input[CONF_PANEL_ID],
            )
            success = await api.login()
            await api.close()

            if success:
                await self.async_set_unique_id(user_input[CONF_PANEL_ID])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"CrowCloud ({user_input[CONF_PANEL_ID]})",
                    data=user_input,
                )
            else:
                errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
            errors=errors,
        )
