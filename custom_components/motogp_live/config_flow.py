"""Assistant de configuration MotoGP Live."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CATEGORIES, CONF_CATEGORY, DOMAIN


class MotoGPConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            category = user_input[CONF_CATEGORY]
            await self.async_set_unique_id(category)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=CATEGORIES[category][2], data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CATEGORY, default="motogp"): vol.In(
                        {key: label for key, (_, _, label) in CATEGORIES.items()}
                    )
                }
            ),
        )
