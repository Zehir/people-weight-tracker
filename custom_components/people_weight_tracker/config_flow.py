"""Config flow: choose the scales to follow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.core import callback

from .const import CONF_SCALES, DOMAIN
from .options_flow import WeightTrackerOptionsFlow, scales_selector
from .scales import terraillon_scales


class WeightTrackerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WeightTrackerOptionsFlow:
        return WeightTrackerOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="People Weight Tracker", data={}, options=user_input
            )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCALES, default=terraillon_scales(self.hass)
                    ): scales_selector(self.hass)
                }
            ),
        )
