"""Test du parsing sur des extraits réels de l'API MotoGP (capturés le 19/12/2026)."""
import importlib.util, sys, types
from pathlib import Path

base = Path(__file__).resolve().parents[1] / "custom_components" / "motogp_live"
pkg = types.ModuleType("mgl"); pkg.__path__ = [str(base)]; sys.modules["mgl"] = pkg
for name in ("const", "parse"):
    spec = importlib.util.spec_from_file_location(f"mgl.{name}", base / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); sys.modules[f"mgl.{name}"] = mod; spec.loader.exec_module(mod)
P = sys.modules["mgl.parse"]

ev_val = {"kind":"GP","id":"6ad2859f","sequence":22,"shortname":"VAL","name":"MOTUL GRAND PRIX OF VALENCIA","additional_name":"VALENCIA","country":"ES","time_zone":"EUROPE/MADRID","date_start":"2026-11-27T08:00:00+01:00","date_end":"2026-11-29T20:15:00+01:00","status":"FINISHED","circuit":{"name":"Circuit Ricardo Tormo","city":"Cheste","country":"Spain"},
 "broadcasts":[
  {"type":"MEDIA","shortname":"PRESS","name":"Pre-Event Press Conference","date_start":"2026-11-26T16:15:00+0100","date_end":"2026-11-26T16:40:00+0100","status":"FINISHED","category":{"acronym":"MGP"}},
  {"type":"SESSION","shortname":"FP1","name":"Free Practice Nr. 1","date_start":"2026-11-27T09:50:00+0100","date_end":"2026-11-27T10:30:00+0100","status":"FINISHED","category":{"acronym":"MT2"}},
  {"type":"SESSION","shortname":"FP1","name":"Free Practice Nr. 1","date_start":"2026-11-27T10:45:00+0100","date_end":"2026-11-27T11:30:00+0100","status":"FINISHED","category":{"acronym":"MGP"}},
  {"type":"SESSION","shortname":"Q2","name":"Qualifying Nr. 2 ","date_start":"2026-11-28T11:15:00+0100","date_end":"2026-11-28T11:30:00+0100","status":"FINISHED","category":{"acronym":"MGP"}},
  {"type":"SESSION","shortname":"SPR","name":"Tissot Sprint","date_start":"2026-11-28T15:00:00+0100","date_end":"2026-11-28T15:00:00+0100","status":"FINISHED","category":{"acronym":"MGP"}},
  {"type":"SESSION","shortname":"RAC","name":"Grand Prix","date_start":"2026-11-29T14:00:00+0100","date_end":"2026-11-29T14:00:00+0100","status":"FINISHED","category":{"acronym":"MGP"}}]}
ev_ned = {"kind":"GP","id":"42712efa","sequence":10,"shortname":"NED","name":"GRAND PRIX OF THE NETHERLANDS ","additional_name":"NETHERLANDS ","country":"NL","time_zone":"EUROPE/AMSTERDAM","date_start":"2027-06-25T08:00:00+02:00","date_end":"2027-06-27T18:00:00+02:00","status":"NOT-STARTED","circuit":{"name":"TT Circuit Assen","city":"Assen","country":"Netherlands"},"broadcasts":[]}

gp = P.parse_event(ev_val, "MGP")
assert gp["nom"] == "GP Valencia", gp["nom"]
assert [s["code"] for s in gp["sessions"]] == ["FP1", "Q2", "SPR", "RAC"]
rac = gp["sessions"][-1]
assert rac["nom"] == "Course" and (rac["fin"] - rac["debut"]).seconds == 50*60
assert rac["debut"].utcoffset().total_seconds() == 3600
gp2 = P.parse_event(ev_ned, "MGP")
assert gp2["nom"] == "GP Netherlands" and gp2["sessions"] == [] and gp2["manche"] == 10
assert len(P.parse_event(ev_val, "MT2")["sessions"]) == 1

riders_raw = [
 {"id":"4a439bde","name":"Johann","surname":"Zarco","country":{"iso":"FR","name":"France"},"current_career_step":{"number":5,"in_grid":True,"type":"Official","sponsored_team":"God55 Castrol Honda LCR","category":{"legacy_id":3},"team":{"name":"Honda LCR","color":"#fafafa","constructor":{"name":"Honda"}},"pictures":{"profile":{"main":"https://x/zarco.png"}}}},
 {"id":"e622ec5b-5ccf-457c-a67f-ec028f0ddf6e","name":"Marco","surname":"Bezzecchi","country":{"iso":"IT","name":"Italy"},"current_career_step":{"number":72,"in_grid":True,"type":"Official","sponsored_team":"Aprilia Racing","category":{"legacy_id":3},"team":{"name":"Aprilia Racing","constructor":{"name":"Aprilia"}},"pictures":{"profile":{"main":None}}}},
 {"id":"b8b255af","name":"Pol","surname":"Espargaro","country":{"iso":"ES","name":"Spain"},"current_career_step":{"number":44,"in_grid":False,"type":"Test","category":{"legacy_id":3},"team":{}}},
 {"id":"6251aee5","name":"Sergio","surname":"Garcia","country":{"iso":"ES","name":"Spain"},"current_career_step":{"number":3,"in_grid":False,"type":"Official","category":{"legacy_id":2},"team":{"constructor":{"name":"Kalex"}}}},
]
r = P.parse_riders(riders_raw, 3)
assert set(r) == {"4a439bde", "e622ec5b-5ccf-457c-a67f-ec028f0ddf6e"}
assert r["4a439bde"]["nom"] == "Johann Zarco" and r["4a439bde"]["constructeur"] == "Honda"
assert list(P.parse_riders(riders_raw, 2)) == ["6251aee5"]

st_rider = {"classification":{"rider":[
 {"position":2,"rider":{"full_name":"Marco Bezzecchi","country":{"iso":"IT"},"number":72,"riders_api_uuid":"e622ec5b-5ccf-457c-a67f-ec028f0ddf6e"},"constructor":{"name":"Aprilia"},"team_name":"Aprilia Racing","points":419,"pointsFromFirst":40,"race_wins":7,"podiums":13,"sprint_wins":2,"sprint_podiums":9},
 {"position":1,"rider":{"full_name":"Marc Marquez","country":{"iso":"ES"},"number":93,"riders_api_uuid":"23e50438"},"constructor":{"name":"Ducati"},"team_name":"Ducati Lenovo Team","points":459,"pointsFromFirst":0,"race_wins":7,"podiums":9,"sprint_wins":10,"sprint_podiums":14}]}}
rows = P.parse_rider_standings(st_rider)
assert rows[0]["pilote"] == "Marc Marquez" and rows[1]["points"] == 419
P.merge_standings_into_riders(r, rows)
assert r["e622ec5b-5ccf-457c-a67f-ec028f0ddf6e"]["position"] == 2 and r["4a439bde"]["position"] is None

st_team = {"classification":{"rider":None,"constructor":None,"team":[{"position":1,"team":"Aprilia Racing","points":835}]}}
st_cons = {"classification":{"rider":None,"constructor":[{"position":1,"constructor":{"name":"Aprilia"},"points":635}]}}
assert P.parse_team_standings(st_team) == [{"position":1,"equipe":"Aprilia Racing","points":835}]
assert P.parse_constructor_standings(st_cons)[0]["constructeur"] == "Aprilia"
assert P.parse_rider_standings(None) == [] and P.parse_team_standings(None) == []
print("OK – tous les tests de parsing passent")
