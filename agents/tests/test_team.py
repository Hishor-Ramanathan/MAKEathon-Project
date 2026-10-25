"""Pythia-Team offline (issue #44): a fake model answers every task, the code around it is real."""
import re
import threading

import pytest

from schema import PythiaOutput
from team import ausgaben as a
from team.ablauf import PythiaTeam
from team.arbeitsstand import datenfluss
from team.rollen import rollen

GAW_QUICKCHECK = {"Strategie": [3, 1], "Daten": [3, 3], "Prozesse": [3, 1], "Technologie": [3, 3], "Skills": [1, 3],
                  "Governance": [1, 1]}
R = dict(ergebnis="Befund.", einwaende=[], offene_fragen=[])


def _dim(werte):
    return a.DimensionsWert(werte=werte, begruendung="weil.")


def _machbarkeit(n):
    return a.Machbarkeit(daten=n, ressourcen=n, aufwand=n, risiko=n)


ANTWORTEN = {
    a.Ausgangslage: a.Ausgangslage(**R, firmenprofil=a.Firmenprofil(
        branche="Kabelnetz", groesse="45 Mitarbeitende", produkte=[a.Produkt(name="Internet", bcg_quadrant="Cash Cow")],
        pain_points=["Viele gleiche Anfragen"], ziele_und_erwartungen=["Kundenservice entlasten"], ai_vision="offen",
        influencer=["Preisdruck (Bedrohung)"], faehigkeiten=[a.Faehigkeit(name="Kundenservice", einschaetzung="gut")],
        ki_erfahrung="kaum"), uebersprungen=[a.Uebersprungen(schritt_id="1.1.3", grund="keine AI Vision"),
                                             a.Uebersprungen(schritt_id="1.3.3.4", grund="nicht ihr Schritt")]),
    a.Problemverstaendnis: a.Problemverstaendnis(**R, wissensaufgaben=[], pain_points_belegt=[],
                                                 problemstellung="Wiederholte Anfragen binden das Team."),
    a.ITLandschaft: a.ITLandschaft(**R, systeme=["ERP"], datenquellen=["FAQ"], schnittstellen=[], datenschutz=[],
                                   technische_risiken=[]),
    a.Reifegradeinschaetzung: a.Reifegradeinschaetzung(**R, **{d: _dim([5]) for d in GAW_QUICKCHECK}),
    a.Optionen: a.Optionen(**R, optionen=[
        a.Option(name="KI-Richtlinie", beschreibung="", kriterien=[], machbarkeit=_machbarkeit(5), schritt_id="3.1",
                 umsetzungstyp="Massnahme", make_or_buy="offen", begruendung=""),
        a.Option(name="FAQ-Chatbot", beschreibung="", kriterien=[4, 6, 8], machbarkeit=_machbarkeit(4),
                 schritt_id="1.1.6", umsetzungstyp="Pilot", make_or_buy="Make", begruendung=""),
        a.Option(name="Audio-Auswertung", beschreibung="", kriterien=[4, 5], machbarkeit=_machbarkeit(2),
                 schritt_id="1.1.6", umsetzungstyp="PoC", make_or_buy="Make", begruendung="")]),
    a.Priorisierung: a.Priorisierung(**R, ziele_kpis=["Kunden: Antwortzeit -30 %"], auswirkungen=[
        a.Auswirkung(name="ki-richtlinie", auswirkung=5, begruendung=""),
        a.Auswirkung(name="FAQ-Chatbot ", auswirkung=4, begruendung=""),
        a.Auswirkung(name="Audio-Auswertung", auswirkung=4, begruendung="")]),
    a.Systemkontext: a.Systemkontext(**{**R, "einwaende": ["ERP-Anbindung offen"]}, anbindung=[],
                                     datenschutz_massnahmen=[], betrieb=[], integrierbar="mit Aufwand"),
    a.MenschKI: a.MenschKI(**R, persona="Kundenservice", aufgaben_mensch=["prüft"], aufgaben_ki=["entwirft"],
                           muster="KI schlägt vor, Mensch entscheidet", akzeptanzrisiken=[]),
    a.Umsetzung: a.Umsetzung(**R, umsetzungstyp="Pilot", zielprozess=[], komponenten=["Wissensbasis"], vorgehen=[],
                             testhypothese="Wenn ..., dann ..."),
    a.Praxischeck: a.Praxischeck(**{**R, "offene_fragen": ["Wie viele Anfragen pro Tag?"]}, passt_zum_alltag=True,
                                 belege=[], praxisrisiken=["Sonderfälle"], fragen_an_mitarbeitende=["Welche Fragen?"]),
    a.Synthese: a.Synthese(**{**R, "ergebnis": "Die Stra\u00dfe ist frei.", "offene_fragen": ["A?", "A?", "B?"]},
                           begruendung="Weil.", confidence=0.6, naechste_schritte=["1.3.5.1 testen"]),
}


class FakeLLM:
    def __init__(self, roi=(20, 0.4, 80, 15000, 3000), entscheid="Go"):
        self.roi, self.entscheid = roi, entscheid
        self.aufrufe, self.tasks, self.lock = [], {}, threading.Lock()

    def __call__(self, system, task, out, tools, fast, max_tokens):
        with self.lock:
            self.aufrufe.append((out.__name__, system, fast))
            self.tasks[out.__name__] = task
        if out is a.Entscheid:
            roi_tool = next(t for t in tools if getattr(t, "tool_name", "") == "roi_calc")
            roi_tool(**dict(zip(["stunden_pro_woche", "zeitersparnis", "stundensatz", "einmalkosten",
                                 "laufende_kosten"], self.roi)))
            return a.Entscheid(**R, annahmen=["20 h"], ersparnis_jahr=1, amortisation_monate=1, roi_3j=99,
                               kpis=["K"], risiken=["Ri"], mitigation=["Mi"], entscheid=self.entscheid), 100
        return ANTWORTEN[out], 100


@pytest.fixture
def lauf():
    def _lauf(**kwargs):
        llm = FakeLLM(**kwargs)
        return PythiaTeam(llm=llm).run("GA Weissenstein, Kundenservice.", GAW_QUICKCHECK), llm
    return _lauf


def test_every_role_once_in_fahrplan_order_with_its_catalogue_steps(lauf):
    out, _ = lauf()
    assert [t.rolle for t in out.team] == list(rollen())
    for t in out.team:
        assert t.schritt_ids == list(rollen()[t.rolle].schritt_ids) and t.ergebnis and t.tokens > 0
    assert PythiaOutput.model_validate(out.model_dump())


def test_twelve_tasks_and_every_prompt_names_its_role(lauf):
    _, llm = lauf()
    rollen_aufrufe = [x for x in llm.aufrufe if x[0] != "BlattGruppe"]
    assert len(rollen_aufrufe) == 12
    assert len(llm.aufrufe) - len(rollen_aufrufe) == 4  # four method-sheet groups (#61), like the pipeline
    for name, system, _ in rollen_aufrufe:
        assert "im Pythia-Team" in system and "Das machst du nicht" in system
    sonnet = [name for name, _, fast in rollen_aufrufe if not fast]
    assert sonnet == ["Optionen"]  # only the KI-Expert:in's options run on Sonnet 5


AUFGABE_VON = {"Ausgangslage": "moderator_ausgangslage", "Problemverstaendnis": "fachexpertin_problem",
               "ITLandschaft": "it_leiterin_landschaft", "Reifegradeinschaetzung": "ki_expertin_reifegrad",
               "Optionen": "ki_expertin_optionen", "Priorisierung": "managerin_prioritaet",
               "Systemkontext": "it_leiterin_systemkontext", "MenschKI": "hcd_expertin_mensch_ki",
               "Umsetzung": "softwareentwicklerin_umsetzung", "Praxischeck": "fachexpertin_praxis",
               "Entscheid": "managerin_entscheid", "Synthese": "moderator_synthese"}


def test_every_task_gets_exactly_the_artefacts_the_ontology_lists(lauf):
    _, llm = lauf()
    aufgaben = datenfluss()["aufgaben"]
    rollen_tasks = {name: task for name, task in llm.tasks.items() if name != "BlattGruppe"}  # sheets: no task
    assert set(rollen_tasks) == set(AUFGABE_VON)
    for out_name, task in rollen_tasks.items():
        bekommen = re.findall(r"^## (\w+) \(", task, flags=re.MULTILINE)
        assert bekommen == aufgaben[AUFGABE_VON[out_name]]["braucht"], out_name  # quick check given in this run


def test_it_gets_no_portfolio_and_synthesis_sees_the_objections(lauf):
    _, llm = lauf()
    assert "Internet" not in llm.tasks["ITLandschaft"]  # product of the Portfolio, not needed for the IT landscape
    assert "ERP-Anbindung offen" in llm.tasks["Synthese"]  # objection of the IT-Leiter:in via the Teamprotokoll


def test_quick_check_decides_the_maturity_not_the_model(lauf):
    out, _ = lauf()
    assert [out.reifegrad.model_dump()[d]["score"] for d in GAW_QUICKCHECK] == [2.0, 3.0, 2.0, 3.0, 2.0, 1.0]


def test_roadmap_from_prioritize_and_measure_never_first(lauf):
    out, _ = lauf()
    assert [e.name for e in out.roadmap] == ["FAQ-Chatbot", "Audio-Auswertung", "KI-Richtlinie"]
    assert out.roadmap[0].quadrant == "Quick Win" and out.roadmap[1].quadrant == "Big Bet"


def test_business_case_numbers_come_from_roi_calc_not_from_the_model(lauf):
    out, _ = lauf()
    bc = out.business_case
    assert (bc.ersparnis_jahr, bc.amortisation_monate, bc.roi_3j) == (29440, 6.8, 4.288)
    assert out.team[4].details["roi_calc"]["eingaben"]["stunden_pro_woche"] == 20


def test_go_with_negative_net_benefit_becomes_iterate(lauf):
    out, _ = lauf(roi=(1, 0.1, 50, 15000, 9000), entscheid="Go")
    assert out.business_case.entscheid == "Iterate"
    assert any("roi_calc" in e for e in out.team[4].einwaende)


def test_fahrplan_statuses(lauf):
    out, _ = lauf()
    status = {s.schritt_id: s for s in out.fahrplan.schritte}
    assert len(status) == 32
    assert status["1.1.3"].status == "uebersprungen" and status["1.1.3"].grund == "keine AI Vision"
    assert status["1.3.3.4"].status == "bearbeitet"  # the Moderator:in may only skip her own steps
    assert status["1.3.1.4"].status == "workshop" and status["1.3.1.4"].grund == "Nur in der vertieften Variante"
    assert status["1.3.1.2"].status == "workshop" and status["1.3.1.2"].rolle == ""
    assert status["3.1"].rolle == "IT-Leiter:in"


def test_objections_open_questions_and_swiss_spelling(lauf):
    out, _ = lauf()
    it = next(t for t in out.team if t.rolle == "IT-Leiter:in")
    assert it.einwaende == ["ERP-Anbindung offen"]
    assert out.offene_fragen == ["A?", "B?"]
    assert "ß" not in out.model_dump_json()


def test_missing_structured_output_is_retried_once():
    class Flaky(FakeLLM):
        def __call__(self, system, task, out, tools, fast, max_tokens):
            if out is a.Ausgangslage and max_tokens is None:
                return None, 10
            return super().__call__(system, task, out, tools, fast, max_tokens)
    out = PythiaTeam(llm=Flaky()).run("KMU", None)
    assert out.team[0].tokens == 10 + 100 + 100  # failed try, retry, synthesis


def test_no_blocker_when_every_dimension_is_high():
    hoch = {d: [5] for d in GAW_QUICKCHECK}
    out = PythiaTeam(llm=FakeLLM()).run("KMU", hoch)
    ki = next(t for t in out.team if t.rolle == "KI-Expert:in")
    assert "Blocker keiner" in ki.punkte[0]


def test_live_events_name_every_role_and_never_break_the_run():
    ereignisse = []
    PythiaTeam(llm=FakeLLM(), melden=ereignisse.append).run("GA Weissenstein, Kundenservice.", GAW_QUICKCHECK)
    laeuft = {e["rolle"] for e in ereignisse if e["status"] == "laeuft"}
    assert laeuft == set(rollen()) | {"Pythia"}
    assert all(e["titel"] for e in ereignisse)

    def kaputt(_):
        raise RuntimeError("Frontend weg")
    assert PythiaTeam(llm=FakeLLM(), melden=kaputt).run("GA Weissenstein, Kundenservice.", GAW_QUICKCHECK)
