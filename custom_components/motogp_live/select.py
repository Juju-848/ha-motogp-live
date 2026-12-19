"""Listes déroulantes « Pilote suivi » pour choisir les pilotes à afficher sur les cartes."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import MotoGPConfigEntry
from .coordinator import MotoGPCoordinator
from .entity import MotoGPEntity

NONE_OPTION = "Aucun"
FOLLOWED_SLOTS = 3


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MotoGPConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        FollowedRiderSelect(coordinator, slot) for slot in range(1, FOLLOWED_SLOTS + 1)
    )


class FollowedRiderSelect(MotoGPEntity, SelectEntity, RestoreEntity):
    """Pilote choisi par l'utilisateur, ajouté aux cartes du classement."""

    _attr_icon = "mdi:account-star"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: MotoGPCoordinator, slot: int) -> None:
        key = f"{coordinator.category_key}_pilote_suivi_{slot}"
        super().__init__(coordinator, key)
        self.entity_id = f"select.{key}"
        self._attr_name = f"Pilote suivi {slot}"
        self._current = NONE_OPTION

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) and last.state not in (
            "unknown",
            "unavailable",
        ):
            self._current = last.state

    @property
    def options(self) -> list[str]:
        data = self.coordinator.data
        names = {r["pilote"] for r in data.classement_pilotes if r.get("pilote")}
        names |= {r["nom"] for r in data.pilotes.values() if r.get("nom")}
        if self._current != NONE_OPTION:
            names.add(self._current)  # garde le choix même si le pilote a quitté la grille
        return [NONE_OPTION, *sorted(names)]

    @property
    def current_option(self) -> str:
        return self._current

    async def async_select_option(self, option: str) -> None:
        self._current = option
        self.async_write_ha_state()
