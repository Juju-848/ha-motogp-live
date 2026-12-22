"""Capteurs MotoGP Live."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import MotoGPConfigEntry
from .coordinator import MotoGPCoordinator
from .entity import MotoGPEntity


def _iso(value: datetime | None) -> str | None:
    return dt_util.as_local(value).isoformat() if value else None


def _sessions_attr(gp: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"code": s["code"], "nom": s["nom"], "debut": _iso(s["debut"]), "fin": _iso(s["fin"])}
        for s in gp["sessions"]
    ]


CIRCUIT_KEYS = (
    "trace",
    "trace_detaille",
    "drapeau",
    "image_fond",
    "longueur_m",
    "largeur_m",
    "ligne_droite_m",
    "virages_gauche",
    "virages_droite",
    "construit_en",
    "capacite",
)


def _session_start(gp: dict[str, Any], code: str) -> datetime | None:
    return next((s["debut"] for s in gp["sessions"] if s["code"] == code), None)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MotoGPConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    p = coordinator.category_key  # préfixe des entity_id : motogp, moto2, moto3

    entities: list[SensorEntity] = [
        NextGPSensor(coordinator, f"{p}_prochain_gp"),
        NextSessionSensor(coordinator, f"{p}_prochaine_session", None, "Prochaine session"),
        NextSessionSensor(coordinator, f"{p}_prochaine_course", "RAC", "Prochaine course"),
        RemainingRoundsSensor(coordinator, f"{p}_manches_restantes"),
        RiderStandingsSensor(coordinator, f"{p}_classement_pilotes"),
        TeamStandingsSensor(coordinator, f"{p}_classement_equipes"),
        ConstructorStandingsSensor(coordinator, f"{p}_classement_constructeurs"),
    ]
    if coordinator.category_key == "motogp":
        entities.append(
            NextSessionSensor(coordinator, f"{p}_prochain_sprint", "SPR", "Prochain sprint")
        )

    known: set[str] = set()

    def _rider_entities() -> list[SensorEntity]:
        new = []
        for rider_id in coordinator.data.pilotes:
            if rider_id not in known:
                known.add(rider_id)
                new.append(RiderSensor(coordinator, rider_id))
        return new

    entities.extend(_rider_entities())
    async_add_entities(entities)

    @callback
    def _add_new_riders() -> None:
        if new := _rider_entities():
            async_add_entities(new)

    entry.async_on_unload(coordinator.async_add_listener(_add_new_riders))


class NextGPSensor(MotoGPEntity, SensorEntity):
    _attr_icon = "mdi:flag-checkered"
    _attr_name = "Prochain GP"
    _unrecorded_attributes = frozenset({"sessions"})

    def __init__(self, coordinator: MotoGPCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self.entity_id = f"sensor.{key}"

    @property
    def _gp(self) -> dict[str, Any] | None:
        return self.coordinator.data.next_gp(dt_util.utcnow())

    @property
    def native_value(self) -> str | None:
        gp = self._gp
        return gp["nom"] if gp else None

    @property
    def entity_picture(self) -> str | None:
        gp = self._gp
        return gp.get("trace") if gp else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        gp = self._gp
        if not gp:
            return {"saison": self.coordinator.data.saison}
        now = dt_util.utcnow()
        return {
            "saison": self.coordinator.data.saison,
            "manche": gp["manche"],
            "nom_officiel": gp["nom_officiel"],
            "circuit": gp["circuit"],
            "ville": gp["ville"],
            "pays": gp["pays"],
            "pays_iso": gp["pays_iso"],
            "debut": _iso(gp["debut"]),
            "fin": _iso(gp["fin"]),
            "jours_restants": max((gp["debut"] - now).days, 0),
            "en_cours": gp["debut"] <= now <= gp["fin"],
            "horaires_publies": bool(gp["sessions"]),
            **{k: gp.get(k) for k in CIRCUIT_KEYS},
            "sessions": _sessions_attr(gp),
        }


class NextSessionSensor(MotoGPEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:timer-outline"

    def __init__(
        self, coordinator: MotoGPCoordinator, key: str, code: str | None, name: str
    ) -> None:
        super().__init__(coordinator, key)
        self.entity_id = f"sensor.{key}"
        self._code = code
        self._attr_name = name

    @property
    def native_value(self) -> datetime | None:
        found = self.coordinator.data.next_session(dt_util.utcnow(), self._code)
        return found[1]["debut"] if found else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        found = self.coordinator.data.next_session(dt_util.utcnow(), self._code)
        if not found:
            return None
        gp, s = found
        return {
            "session": s["nom"],
            "code": s["code"],
            "fin": _iso(s["fin"]),
            "grand_prix": gp["nom"],
            "circuit": gp["circuit"],
            "manche": gp["manche"],
        }


class RemainingRoundsSensor(MotoGPEntity, SensorEntity):
    _attr_icon = "mdi:calendar-range"
    _attr_name = "Manches restantes"
    _unrecorded_attributes = frozenset({"calendrier"})

    def __init__(self, coordinator: MotoGPCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self.entity_id = f"sensor.{key}"

    @property
    def native_value(self) -> int:
        now = dt_util.utcnow()
        return sum(1 for gp in self.coordinator.data.grands_prix if gp["fin"] > now)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "saison": self.coordinator.data.saison,
            "total_manches": len(self.coordinator.data.grands_prix),
            "calendrier": [
                {
                    "manche": gp["manche"],
                    "nom": gp["nom"],
                    "circuit": gp["circuit"],
                    "ville": gp["ville"],
                    "pays": gp["pays"],
                    "pays_iso": gp["pays_iso"],
                    "debut": _iso(gp["debut"]),
                    "fin": _iso(gp["fin"]),
                    "course": _iso(_session_start(gp, "RAC")),
                    "sprint": _iso(_session_start(gp, "SPR")),
                    "statut": gp["statut"],
                }
                for gp in self.coordinator.data.grands_prix
            ],
        }


class _StandingsSensor(MotoGPEntity, SensorEntity):
    _attr_icon = "mdi:podium"
    _unrecorded_attributes = frozenset({"classement"})
    _label_key = "pilote"

    def __init__(self, coordinator: MotoGPCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self.entity_id = f"sensor.{key}"

    def _rows(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    @property
    def native_value(self) -> str | None:
        rows = self._rows()
        return rows[0][self._label_key] if rows else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        return {
            "saison": data.saison_classement,
            "saison_precedente": data.saison_classement is not None
            and data.saison_classement != data.saison,
            "classement": [
                {k: v for k, v in r.items() if k != "rider_id"} for r in self._rows()
            ],
        }


class RiderStandingsSensor(_StandingsSensor):
    _attr_name = "Classement pilotes"

    def _rows(self) -> list[dict[str, Any]]:
        return self.coordinator.data.classement_pilotes


class TeamStandingsSensor(_StandingsSensor):
    _attr_name = "Classement équipes"
    _label_key = "equipe"

    def _rows(self) -> list[dict[str, Any]]:
        return self.coordinator.data.classement_equipes


class ConstructorStandingsSensor(_StandingsSensor):
    _attr_name = "Classement constructeurs"
    _label_key = "constructeur"

    def _rows(self) -> list[dict[str, Any]]:
        return self.coordinator.data.classement_constructeurs


class RiderSensor(MotoGPEntity, SensorEntity):
    """Un capteur par pilote : état = position au championnat de la saison en cours."""

    _attr_icon = "mdi:racing-helmet"

    def __init__(self, coordinator: MotoGPCoordinator, rider_id: str) -> None:
        super().__init__(coordinator, f"rider_{rider_id}")
        self._rider_id = rider_id
        rider = coordinator.data.pilotes[rider_id]
        self._attr_name = f"#{rider['numero']} {rider['nom']}"
        self.entity_id = f"sensor.{coordinator.category_key}_pilote_{rider['numero']}"

    @property
    def _rider(self) -> dict[str, Any] | None:
        return self.coordinator.data.pilotes.get(self._rider_id)

    @property
    def available(self) -> bool:
        return super().available and self._rider is not None

    @property
    def native_value(self) -> int | None:
        rider = self._rider
        return rider["position"] if rider else None

    @property
    def entity_picture(self) -> str | None:
        rider = self._rider
        return rider["photo"] if rider else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        rider = self._rider
        if not rider:
            return None
        return {k: v for k, v in rider.items() if k not in ("id", "photo", "position")}
