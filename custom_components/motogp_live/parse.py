"""Transformation des réponses de l'API MotoGP (sans dépendance à Home Assistant)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
import unicodedata

from .const import SESSION_LABELS

SESSION_DEFAULT_MINUTES = {"RAC": 50, "SPR": 25, "WUP": 10}


def parse_dt(value: str | None) -> datetime | None:
    """Parse une date ISO 8601 ('+01:00' ou '+0100')."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def parse_event(raw: dict[str, Any], acronym: str) -> dict[str, Any] | None:
    """Transforme un événement de /v1/events en Grand Prix."""
    start = parse_dt(raw.get("date_start"))
    end = parse_dt(raw.get("date_end"))
    if start is None:
        return None
    if end is None or end <= start:
        end = start + timedelta(days=3)

    circuit = raw.get("circuit") or {}
    place = (raw.get("additional_name") or "").strip()
    full_name = (raw.get("name") or "").strip()
    name = f"GP {place.title()}" if place else full_name.title()

    sessions: list[dict[str, Any]] = []
    for b in raw.get("broadcasts") or []:
        if b.get("type") != "SESSION":
            continue
        if (b.get("category") or {}).get("acronym") != acronym:
            continue
        s_start = parse_dt(b.get("date_start"))
        if s_start is None:
            continue
        code = (b.get("shortname") or "").upper()
        s_end = parse_dt(b.get("date_end"))
        if s_end is None or s_end <= s_start:
            # Les courses sont publiées avec fin == début : durée estimée
            s_end = s_start + timedelta(minutes=SESSION_DEFAULT_MINUTES.get(code, 45))
        sessions.append(
            {
                "code": code,
                "nom": SESSION_LABELS.get(code, (b.get("name") or code).strip()),
                "debut": s_start,
                "fin": s_end,
                "statut": b.get("status"),
            }
        )
    sessions.sort(key=lambda s: s["debut"])

    return {
        "id": raw.get("id"),
        "manche": raw.get("sequence"),
        "code": raw.get("shortname"),
        "nom": name,
        "nom_officiel": full_name.title(),
        "circuit": circuit.get("name"),
        "ville": circuit.get("city"),
        "pays": circuit.get("country"),
        "pays_iso": raw.get("country"),
        "fuseau": raw.get("time_zone"),
        "debut": start,
        "fin": end,
        "statut": raw.get("status"),
        "sessions": sessions,
    }


def parse_riders(raw: list[dict[str, Any]], legacy_id: int) -> dict[str, dict[str, Any]]:
    """Pilotes titulaires de la catégorie pour la saison."""
    riders: dict[str, dict[str, Any]] = {}
    for r in raw or []:
        step = r.get("current_career_step") or {}
        if (step.get("category") or {}).get("legacy_id") != legacy_id:
            continue
        # Titulaires uniquement (pas les pilotes d'essai / remplaçants)
        if step.get("type") != "Official":
            continue
        team = step.get("team") or {}
        pictures = (step.get("pictures") or {}).get("profile") or {}
        country = r.get("country") or {}
        riders[r["id"]] = {
            "id": r["id"],
            "nom": f"{(r.get('name') or '').strip()} {(r.get('surname') or '').strip()}".strip(),
            "numero": step.get("number"),
            "pays": country.get("name"),
            "pays_iso": country.get("iso"),
            "equipe": (step.get("sponsored_team") or team.get("name") or "").strip(),
            "constructeur": (team.get("constructor") or {}).get("name"),
            "couleur_equipe": team.get("color"),
            "photo": pictures.get("main"),
            "position": None,
            "points": 0,
            "ecart_leader": None,
            "victoires": 0,
            "podiums": 0,
            "victoires_sprint": 0,
            "podiums_sprint": 0,
        }
    return riders


def parse_rider_standings(raw: dict[str, Any] | None) -> list[dict[str, Any]]:
    rows = ((raw or {}).get("classification") or {}).get("rider") or []
    out = []
    for x in rows:
        rd = x.get("rider") or {}
        out.append(
            {
                "position": x.get("position"),
                "numero": rd.get("number"),
                "pilote": rd.get("full_name"),
                "pays": (rd.get("country") or {}).get("iso"),
                "equipe": x.get("team_name"),
                "constructeur": (x.get("constructor") or {}).get("name"),
                "points": x.get("points"),
                "ecart_leader": x.get("pointsFromFirst"),
                "victoires": x.get("race_wins"),
                "podiums": x.get("podiums"),
                "victoires_sprint": x.get("sprint_wins"),
                "podiums_sprint": x.get("sprint_podiums"),
                "rider_id": rd.get("riders_api_uuid") or rd.get("riders_id"),
            }
        )
    out.sort(key=lambda r: r["position"] or 999)
    return out


def parse_team_standings(raw: dict[str, Any] | None) -> list[dict[str, Any]]:
    rows = ((raw or {}).get("classification") or {}).get("team") or []
    out = [
        {"position": x.get("position"), "equipe": x.get("team"), "points": x.get("points")}
        for x in rows
    ]
    out.sort(key=lambda r: r["position"] or 999)
    return out


def parse_constructor_standings(raw: dict[str, Any] | None) -> list[dict[str, Any]]:
    rows = ((raw or {}).get("classification") or {}).get("constructor") or []
    out = [
        {
            "position": x.get("position"),
            "constructeur": (x.get("constructor") or {}).get("name"),
            "points": x.get("points"),
        }
        for x in rows
    ]
    out.sort(key=lambda r: r["position"] or 999)
    return out


def _surname(name: str | None) -> str:
    """Nom de famille sans accents ni casse (« Márquez » == « MARQUEZ »)."""
    words = (name or "").split()
    if not words:
        return ""
    plain = unicodedata.normalize("NFKD", words[-1])
    return "".join(c for c in plain if not unicodedata.combining(c)).lower()


def add_photos_to_standings(
    riders: dict[str, dict[str, Any]], standings: list[dict[str, Any]]
) -> None:
    """Ajoute photo et couleur d'équipe aux lignes du classement.

    Retrouve le pilote par son identifiant, sinon par son numéro (utile avant la
    1re course, quand le classement affiché est celui de la saison précédente).
    """
    by_number = {r["numero"]: r for r in riders.values() if r.get("numero") is not None}
    for row in standings:
        rider = riders.get(row.get("rider_id") or "")
        if rider is None:
            rider = by_number.get(row.get("numero"))
            # Même numéro mais autre pilote : on ne mélange pas les photos
            if rider is not None and _surname(rider.get("nom")) != _surname(row.get("pilote")):
                rider = None
        row["photo"] = rider.get("photo") if rider else None
        row["couleur_equipe"] = rider.get("couleur_equipe") if rider else None


def merge_standings_into_riders(
    riders: dict[str, dict[str, Any]], standings: list[dict[str, Any]]
) -> None:
    for row in standings:
        rider = riders.get(row.get("rider_id") or "")
        if rider is None:
            continue
        for key in (
            "position",
            "points",
            "ecart_leader",
            "victoires",
            "podiums",
            "victoires_sprint",
            "podiums_sprint",
        ):
            if row.get(key) is not None:
                rider[key] = row[key]
