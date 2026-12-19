"""Calendriers MotoGP Live : Grands Prix et sessions."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import MotoGPConfigEntry
from .coordinator import MotoGPCoordinator
from .entity import MotoGPEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MotoGPConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    p = coordinator.category_key
    async_add_entities(
        [
            MotoGPCalendar(coordinator, f"{p}_grands_prix", "Grands Prix", sessions=False),
            MotoGPCalendar(coordinator, f"{p}_sessions", "Sessions", sessions=True),
        ]
    )


class MotoGPCalendar(MotoGPEntity, CalendarEntity):
    def __init__(
        self, coordinator: MotoGPCoordinator, key: str, name: str, sessions: bool
    ) -> None:
        super().__init__(coordinator, key)
        self.entity_id = f"calendar.{key}"
        self._attr_name = name
        self._sessions = sessions
        self._attr_icon = "mdi:timer-outline" if sessions else "mdi:flag-checkered"

    def _events(self) -> list[CalendarEvent]:
        label = self.coordinator.label
        events: list[CalendarEvent] = []
        for gp in self.coordinator.data.grands_prix:
            location = ", ".join(x for x in (gp["circuit"], gp["pays"]) if x)
            if not self._sessions:
                events.append(
                    CalendarEvent(
                        start=gp["debut"],
                        end=gp["fin"],
                        summary=f"{label} – {gp['nom']}",
                        location=location,
                        description=f"Manche {gp['manche']} – {gp['nom_officiel']}",
                        uid=f"{gp['id']}",
                    )
                )
                continue
            for s in gp["sessions"]:
                events.append(
                    CalendarEvent(
                        start=s["debut"],
                        end=s["fin"],
                        summary=f"{label} {s['nom']} – {gp['nom']}",
                        location=location,
                        description=f"Manche {gp['manche']} – {s['code']}",
                        uid=f"{gp['id']}_{s['code']}_{s['debut'].isoformat()}",
                    )
                )
        events.sort(key=lambda e: e.start)
        return events

    @property
    def event(self) -> CalendarEvent | None:
        now = dt_util.utcnow()
        return next((e for e in self._events() if e.end > now), None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        return [e for e in self._events() if e.end > start_date and e.start < end_date]
