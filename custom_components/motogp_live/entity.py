"""Entité de base MotoGP Live."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import MotoGPCoordinator


class MotoGPEntity(CoordinatorEntity[MotoGPCoordinator]):
    _attr_has_entity_name = True
    _attr_attribution = "Données : motogp.com"

    def __init__(self, coordinator: MotoGPCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.label,
            manufacturer="Dorna / motogp.com",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.motogp.com",
        )
