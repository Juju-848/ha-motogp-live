"""Intégration MotoGP Live : calendrier, pilotes et classements depuis l'API officielle motogp.com."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .coordinator import MotoGPCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARDS_URL = f"/{DOMAIN}/motogp-live-cards.js"
CARDS_FILE = Path(__file__).parent / "frontend" / "motogp-live-cards.js"

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.CALENDAR, Platform.SELECT, Platform.IMAGE]

type MotoGPConfigEntry = ConfigEntry[MotoGPCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Sert les cartes du tableau de bord et les charge dans l'interface."""
    if hass.http is not None:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARDS_URL, str(CARDS_FILE), True)]
        )
        integration = await async_get_integration(hass, DOMAIN)
        # Le numéro de version force le navigateur à recharger le fichier après une mise à jour
        add_extra_js_url(hass, f"{CARDS_URL}?v={integration.version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MotoGPConfigEntry) -> bool:
    coordinator = MotoGPCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MotoGPConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
