"""Photos dans le classement, listes « Pilote suivi » et rendu des cartes du dossier dashboard/."""
import copy, pathlib, sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import samples
from test_integration import _setup

from homeassistant.core import HomeAssistant
from homeassistant.helpers.template import Template

DASH = pathlib.Path(__file__).parent.parent / "dashboard"


def _row(pos, name, iso, num, uuid, pts):
    return {"position": pos, "rider": {"full_name": name, "country": {"iso": iso}, "number": num,
            "riders_api_uuid": uuid}, "constructor": {"name": "X"}, "team_name": f"Team {num}",
            "points": pts, "pointsFromFirst": 459 - pts, "race_wins": 0, "podiums": 0,
            "sprint_wins": 0, "sprint_podiums": 0}


def _big_standings(monkeypatch):
    rows = copy.deepcopy(samples.st_rider["classification"]["rider"]) + [
        _row(3, "Alex Marquez", "ES", 73, "a73", 400),
        _row(4, "Pedro Acosta", "ES", 37, "a37", 300),
        # Zarco : uuid différent de la saison précédente, retrouvé par numéro + nom
        _row(5, "Johann Zarco", "FR", 5, "old-uuid", 250),
        _row(6, "Francesco Bagnaia", "IT", 63, "a63", 200),
        _row(9, "Fabio Quartararo", "FR", 20, "a20", 150),
    ]
    big = {"classification": {"rider": rows}}
    monkeypatch.setattr(samples, "st_rider", big)
    import test_integration
    monkeypatch.setattr(test_integration, "st_rider", big)


async def _render(hass, name):
    card = yaml.safe_load((DASH / name).read_text())
    md = next(c for c in card["cards"] if c["type"] == "markdown")
    return Template(md["content"], hass).async_render(parse_result=False)


async def test_cards(hass: HomeAssistant, aioclient_mock, freezer, monkeypatch):
    freezer.move_to("2026-12-19T12:00:00+01:00")
    await hass.config.async_set_time_zone("Europe/Paris")
    _big_standings(monkeypatch)
    await _setup(hass, aioclient_mock, standings27=False)

    rows = hass.states.get("sensor.motogp_classement_pilotes").attributes["classement"]
    zarco = next(r for r in rows if r["numero"] == 5)
    assert zarco["photo"] == "https://x/zarco.png"
    assert next(r for r in rows if r["numero"] == 93)["photo"] is None  # pas dans la grille de test

    sel = hass.states.get("select.motogp_pilote_suivi_1")
    assert sel.state == "Aucun" and "Pedro Acosta" in sel.attributes["options"]

    out = await _render(hass, "carte_classement.yaml")
    print(out)
    assert "Classement final 2026" in out and "🥇 <b>Marc Marquez</b>" in out
    assert "Johann Zarco" in out and "Fabio Quartararo" in out and "zarco.png" in out
    assert "Pedro Acosta" not in out and "Francesco Bagnaia" not in out

    await hass.services.async_call("select", "select_option",
        {"entity_id": "select.motogp_pilote_suivi_2", "option": "Pedro Acosta"}, blocking=True)
    out = await _render(hass, "carte_classement.yaml")
    assert "Pedro Acosta" in out and "Francesco Bagnaia" not in out
    # Ordre par position : Acosta (4) avant Zarco (5) avant Quartararo (9)
    assert out.index("Pedro Acosta") < out.index("Johann Zarco") < out.index("Fabio Quartararo")

    cal = await _render(hass, "carte_calendrier.yaml")
    print(cal)
    assert "GP Thailand" in cal and "flagcdn.com/w80/es.png" in cal
    assert "Dans 75 jours" in cal and "🏁 **Course** | 14:00" in cal  # horaires du sample
    assert "### À venir" in cal and "GP Netherlands" in cal and "25–27 juin" in cal


async def test_circuit_card(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to("2026-12-19T12:00:00+01:00")
    await hass.config.async_set_time_zone("Europe/Paris")
    await _setup(hass, aioclient_mock, standings27=False)

    gp = hass.states.get("sensor.motogp_prochain_gp")
    assert gp.attributes["trace"] == "https://photos.motogp.com/x/simple/val.png"
    assert gp.attributes["entity_picture"] == gp.attributes["trace"]
    assert gp.attributes["longueur_m"] == 4005 and gp.attributes["virages_gauche"] == 9
    assert gp.attributes["drapeau"].endswith("es1.svg")

    card = yaml.safe_load((DASH / "carte_circuit.yaml").read_text())
    out = Template(card["content"], hass).async_render(parse_result=False)
    print(out)
    assert "simple/val.png" in out and "es1.svg" in out
    assert "4,005 km" in out and "**14**" in out and "876 m" in out
    assert "Début dans 75 jours" in out and "🏁 **Course**" in out

    # Sans tracé ni caractéristiques (GP Pays-Bas du sample) : la carte reste valide
    hass.states.async_set("sensor.motogp_prochain_gp", "GP Netherlands", {
        **{k: v for k, v in gp.attributes.items() if k not in ("trace", "longueur_m", "drapeau")},
        "sessions": [], "pays_iso": "NL"})
    out = Template(card["content"], hass).async_render(parse_result=False)
    assert "flagcdn.com/w80/nl.png" in out and "Tracé" not in out and "pas encore publiés" in out


async def test_track_image_trimmed(hass: HomeAssistant, aioclient_mock, freezer, hass_client):
    """Le tracé est servi par image.motogp_trace_circuit, sans ses marges vides."""
    from io import BytesIO
    from PIL import Image, ImageDraw

    src = Image.new("RGBA", (600, 400), (0, 0, 0, 0))
    ImageDraw.Draw(src).rectangle((250, 150, 349, 199), fill=(255, 255, 255, 255))
    buf = BytesIO()
    src.save(buf, format="PNG")
    aioclient_mock.get("https://photos.motogp.com/x/simple/val.png", content=buf.getvalue())

    freezer.move_to("2026-12-19T12:00:00+01:00")
    await _setup(hass, aioclient_mock, standings27=False)
    st = hass.states.get("image.motogp_trace_circuit")
    assert st is not None and st.state != "unavailable", st
    assert st.attributes["source"] == "https://photos.motogp.com/x/simple/val.png"

    client = await hass_client()
    resp = await client.get(st.attributes["entity_picture"])
    assert resp.status == 200
    out = Image.open(BytesIO(await resp.read()))
    # 100x50 de tracé + 3 % de 600 (18 px) de marge de chaque côté
    assert out.size == (136, 86), out.size
