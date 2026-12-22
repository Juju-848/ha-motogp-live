import json, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from samples import ev_val, ev_ned, riders_raw, st_rider, st_team, st_cons
from pytest_homeassistant_custom_component.common import MockConfigEntry
from homeassistant.core import HomeAssistant
import homeassistant.util.dt as dt_util

API = "https://api.motogp.pulselive.com/motogp"
S26, S27, CAT = "s26", "s27", "catmgp"

def register(aioclient_mock, standings27: bool):
    aioclient_mock.get(f"{API}/v1/results/seasons", json=[{"id":S27,"year":2027,"current":True},{"id":S26,"year":2026,"current":False}])
    for s in (S26, S27):
        aioclient_mock.get(f"{API}/v1/results/categories", params={"seasonUuid": s}, json=[{"id":CAT,"name":"MotoGP™","legacy_id":3},{"id":"m2","name":"Moto2™","legacy_id":2}])
    ev_tha = dict(ev_val, id="tha", sequence=1, additional_name="THAILAND", name="GRAND PRIX OF THAILAND",
                  date_start="2027-03-05T08:00:00+07:00", date_end="2027-03-07T18:00:00+07:00",
                  broadcasts=[dict(b, date_start=b["date_start"].replace("2026-11-2","2027-03-0"), date_end=b["date_end"].replace("2026-11-2","2027-03-0")) for b in ev_val["broadcasts"]])
    aioclient_mock.get(f"{API}/v1/events", params={"seasonYear": 2027}, json=[{"kind":"TEST","date_start":"2027-02-01T08:00:00+07:00"}, ev_tha, ev_ned])
    aioclient_mock.get(f"{API}/v1/riders", params={"seasonYear": 2027}, json=riders_raw)
    for t, data in (("rider", st_rider), ("team", st_team), ("constructor", st_cons)):
        aioclient_mock.get(f"{API}/v2/results/world-standings", params={"season":S26,"category":CAT,"type":t}, json=data)
        if standings27:
            aioclient_mock.get(f"{API}/v2/results/world-standings", params={"season":S27,"category":CAT,"type":t}, json=data)
        else:
            aioclient_mock.get(f"{API}/v2/results/world-standings", params={"season":S27,"category":CAT,"type":t}, status=404, json={"error_type":"session_not_found"})

async def _setup(hass, aioclient_mock, standings27):
    register(aioclient_mock, standings27)
    entry = MockConfigEntry(domain="motogp_live", data={"category":"motogp"}, unique_id="motogp", title="MotoGP")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry

async def test_preseason(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to("2026-12-19T12:00:00+01:00")
    await hass.config.async_set_time_zone("Europe/Paris")
    await _setup(hass, aioclient_mock, standings27=False)
    gp = hass.states.get("sensor.motogp_prochain_gp")
    assert gp.state == "GP Thailand", gp
    assert gp.attributes["manche"] == 1 and len(gp.attributes["sessions"]) == 4
    course = hass.states.get("sensor.motogp_prochaine_course")
    assert course.state == "2027-03-09T13:00:00+00:00", course.state  # 14:00+01:00 du sample décalé
    assert hass.states.get("sensor.motogp_prochain_sprint").state != "unknown"
    st = hass.states.get("sensor.motogp_classement_pilotes")
    assert st.state == "Marc Marquez" and st.attributes["saison"] == 2026 and st.attributes["saison_precedente"] is True
    assert "rider_id" not in st.attributes["classement"][0]
    assert hass.states.get("sensor.motogp_classement_equipes").state == "Aprilia Racing"
    assert hass.states.get("sensor.motogp_classement_constructeurs").state == "Aprilia"
    assert hass.states.get("sensor.motogp_manches_restantes").state == "2"
    z = hass.states.get("sensor.motogp_pilote_5")
    assert z.attributes["friendly_name"] == "MotoGP #5 Johann Zarco", z.attributes
    assert z.state == "unknown" and z.attributes["entity_picture"] == "https://x/zarco.png"
    assert hass.states.get("sensor.motogp_pilote_44") is None  # pilote d'essai exclu
    cal = hass.states.get("calendar.motogp_grands_prix")
    assert cal.attributes["message"] == "MotoGP – GP Thailand", cal.attributes
    cs = hass.states.get("calendar.motogp_sessions")
    assert cs.attributes["message"].startswith("MotoGP Essais libres 1"), cs.attributes
    resp = await hass.services.async_call("calendar", "get_events",
        {"entity_id": "calendar.motogp_grands_prix", "start_date_time": "2027-01-01T00:00:00", "end_date_time": "2027-12-31T00:00:00"},
        blocking=True, return_response=True)
    assert len(resp["calendar.motogp_grands_prix"]["events"]) == 2

async def test_in_season(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to("2027-03-07T10:00:00+01:00")
    await _setup(hass, aioclient_mock, standings27=True)
    st = hass.states.get("sensor.motogp_classement_pilotes")
    assert st.attributes["saison"] == 2027 and st.attributes["saison_precedente"] is False
    b = hass.states.get("sensor.motogp_pilote_72")
    assert b.state == "2" and b.attributes["points"] == 419
    assert hass.states.get("sensor.motogp_prochain_gp").attributes["en_cours"] is True
    assert hass.states.get("sensor.motogp_prochaine_session").attributes["code"] == "FP1"


async def test_cards_frontend(hass: HomeAssistant, aioclient_mock, freezer, hass_client):
    """Les cartes JS sont servies et ajoutées automatiquement à l'interface."""
    freezer.move_to("2026-12-19T12:00:00+01:00")
    await _setup(hass, aioclient_mock, standings27=False)
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
    urls = list(hass.data[DATA_EXTRA_MODULE_URL].urls)
    assert any(u.startswith("/motogp_live/motogp-live-cards.js?v=") for u in urls), urls
    client = await hass_client()
    resp = await client.get("/motogp_live/motogp-live-cards.js")
    assert resp.status == 200
    assert "motogp-circuit-card" in await resp.text()
