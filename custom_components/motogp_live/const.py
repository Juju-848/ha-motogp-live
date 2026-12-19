"""Constantes de l'intégration MotoGP Live."""

from datetime import timedelta

DOMAIN = "motogp_live"

API_BASE = "https://api.motogp.pulselive.com/motogp"

CONF_CATEGORY = "category"

# clé -> (legacy_id API résultats, acronyme API calendrier, libellé)
CATEGORIES: dict[str, tuple[int, str, str]] = {
    "motogp": (3, "MGP", "MotoGP"),
    "moto2": (2, "MT2", "Moto2"),
    "moto3": (1, "MT3", "Moto3"),
}

SESSION_LABELS: dict[str, str] = {
    "FP1": "Essais libres 1",
    "FP2": "Essais libres 2",
    "FP3": "Essais libres 3",
    "PR": "Practice",
    "Q1": "Qualifications 1",
    "Q2": "Qualifications 2",
    "SPR": "Sprint",
    "WUP": "Warm-up",
    "RAC": "Course",
}

UPDATE_INTERVAL = timedelta(hours=1)
# Rafraîchissement plus fréquent pendant un week-end de course
UPDATE_INTERVAL_RACE_WEEKEND = timedelta(minutes=10)
