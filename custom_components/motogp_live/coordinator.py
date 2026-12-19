"""Coordinateur de mise à jour MotoGP Live."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    API_BASE,
    CATEGORIES,
    CONF_CATEGORY,
    DOMAIN,
    UPDATE_INTERVAL,
    UPDATE_INTERVAL_RACE_WEEKEND,
)
from .parse import (
    add_photos_to_standings,
    merge_standings_into_riders,
    parse_constructor_standings,
    parse_event,
    parse_rider_standings,
    parse_riders,
    parse_team_standings,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class MotoGPData:
    """Données consolidées."""

    saison: int
    saison_classement: int | None
    grands_prix: list[dict[str, Any]] = field(default_factory=list)
    pilotes: dict[str, dict[str, Any]] = field(default_factory=dict)
    classement_pilotes: list[dict[str, Any]] = field(default_factory=list)
    classement_equipes: list[dict[str, Any]] = field(default_factory=list)
    classement_constructeurs: list[dict[str, Any]] = field(default_factory=list)

    def next_gp(self, now: datetime) -> dict[str, Any] | None:
        return next((gp for gp in self.grands_prix if gp["fin"] > now), None)

    def all_sessions(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        return [(gp, s) for gp in self.grands_prix for s in gp["sessions"]]

    def next_session(
        self, now: datetime, code: str | None = None
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        for gp, s in self.all_sessions():
            if s["fin"] > now and (code is None or s["code"] == code):
                return gp, s
        return None


class MotoGPCoordinator(DataUpdateCoordinator[MotoGPData]):
    """Récupère calendrier, pilotes et classements depuis l'API officielle."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self._session = async_get_clientsession(hass)
        self.category_key: str = entry.data[CONF_CATEGORY]
        self.legacy_id, self.acronym, self.label = CATEGORIES[self.category_key]

    async def _get(
        self, path: str, params: dict[str, Any] | None = None, allow_404: bool = False
    ) -> Any:
        url = f"{API_BASE}{path}"
        try:
            async with self._session.get(
                url, params=params, timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                if allow_404 and resp.status == 404:
                    return None
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Erreur API MotoGP ({path}) : {err}") from err

    async def _category_id(self, season_id: str) -> str | None:
        cats = await self._get("/v1/results/categories", {"seasonUuid": season_id})
        cat = next((c for c in cats or [] if c.get("legacy_id") == self.legacy_id), None)
        return cat["id"] if cat else None

    async def _standings(self, season_id: str, category_id: str, kind: str) -> Any:
        return await self._get(
            "/v2/results/world-standings",
            {"season": season_id, "category": category_id, "type": kind},
            allow_404=True,
        )

    async def _async_update_data(self) -> MotoGPData:
        seasons = await self._get("/v1/results/seasons")
        if not seasons:
            raise UpdateFailed("Aucune saison renvoyée par l'API MotoGP")
        current = next((s for s in seasons if s.get("current")), None) or max(
            seasons, key=lambda s: s["year"]
        )
        year: int = current["year"]

        # Calendrier (+ horaires des sessions quand ils sont publiés)
        events_raw = await self._get("/v1/events", {"seasonYear": year})
        gps = [
            gp
            for e in events_raw or []
            if e.get("kind") == "GP" and (gp := parse_event(e, self.acronym))
        ]
        gps.sort(key=lambda g: g["debut"])

        # Pilotes titulaires de la saison
        riders = parse_riders(await self._get("/v1/riders", {"seasonYear": year}), self.legacy_id)

        # Classements : saison en cours, sinon (avant la 1re course) saison précédente
        standings_year: int | None = None
        rider_st: list[dict[str, Any]] = []
        team_st: list[dict[str, Any]] = []
        cons_st: list[dict[str, Any]] = []

        candidates = [current] + [s for s in seasons if s["year"] == year - 1]
        for season in candidates:
            cat_id = await self._category_id(season["id"])
            if not cat_id:
                continue
            raw_riders = await self._standings(season["id"], cat_id, "rider")
            rider_st = parse_rider_standings(raw_riders)
            if not rider_st:
                continue
            standings_year = season["year"]
            team_st = parse_team_standings(await self._standings(season["id"], cat_id, "team"))
            cons_st = parse_constructor_standings(
                await self._standings(season["id"], cat_id, "constructor")
            )
            break

        if standings_year == year:
            merge_standings_into_riders(riders, rider_st)
        add_photos_to_standings(riders, rider_st)

        data = MotoGPData(
            saison=year,
            saison_classement=standings_year,
            grands_prix=gps,
            pilotes=riders,
            classement_pilotes=rider_st,
            classement_equipes=team_st,
            classement_constructeurs=cons_st,
        )

        # Rafraîchissement accéléré pendant un week-end de course
        now = dt_util.utcnow()
        in_weekend = any(
            gp["debut"] - timedelta(hours=2) <= now <= gp["fin"] + timedelta(hours=4)
            for gp in gps
        )
        self.update_interval = UPDATE_INTERVAL_RACE_WEEKEND if in_weekend else UPDATE_INTERVAL
        return data
