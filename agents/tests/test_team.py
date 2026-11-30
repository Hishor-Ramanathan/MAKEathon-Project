"""Pythia-Team offline (issue #44): a fake model answers every task, the code around it is real.

Branch feat/unternehmensebene: five tasks of three roles, the Unternehmensebene of the workshop canvas only.
"""
import re
import threading

import pytest

from schema import PythiaOutput
from team import ausgaben as a
from team.ablauf import PythiaTeam
from team.arbeitsstand import datenfluss
from team.belege import zitat_belegt
from team.rollen import rollen

GAW_QUICKCHECK = {"Strategie": [3, 1], "Daten": [3, 3], "Prozesse": [3, 1], "Technologie": [3, 3], "Skills": [1, 3],
                  "Governance": [1, 1]}
STECKBRIEF = "GA Weissenstein, Kundenservice. Viele Kunden stellen immer wieder die gleichen Fragen am Telefon."
R = dict(ergebnis="Befund.", einwaende=[], offene_fragen=[])


def _dim(werte):
    return a.DimensionsWert(werte=werte, begruendung="weil.")


def _machbarkeit(n):
    return a.Machbarkeit(daten=n, ressourcen=n, aufwand=n, risiko=n)


def _option(name, kriterien, machbarkeit, typ):
    return a.Option(name=name, beschreibung="", faehigkeit="Anfragen beantworten", kriterien=kriterien,
                    machbarkeit=_machbarkeit(machbarkeit), machbarkeit_begruendung="", schritt_id="1.1.5",
                    umsetzungstyp=typ, begruendung="")


ANTWORTEN = {
    a.Ausgangslage: a.Ausgangslage(**R, firmenprofil=a.Firmenprofil(
        branche="Kabelnetz", groesse="45 Mitarbeitende",
        produkte=[a.Produkt(name="Internet", bcg_quadrant="Cash Cow", soll_quadrant="Cash Cow",
                            ki_frage="Wie bedroht ist die Cash Cow?")],
        pain_points=["Viele gleiche Anfragen", "Lange Wartezeit"],
        pain_points_belegt=[a.Belegt(aussage="Viele gleiche Anfragen", zitat="immer wieder die gleichen Fragen"),
                            a.Belegt(aussage="Lange Wartezeit", zitat="Kunden warten zu lange")],  # not in the text
        ziele_und_erwartungen=["Kundenservice entlasten"],
        faehigkeiten=[a.Faehigkeit(name="Anfragen beantworten", einschaetzung="verbesserungsfähig",
                                   engpass="Wissen bei zwei Personen")],
        ki_erfahrung="kaum"), uebersprungen=[a.Uebersprungen(schritt_id="1.1.2", grund="nur ein Produkt"),
                                             a.Uebersprungen(schritt_id="1.1.5", grund="nicht ihr Schritt")]),
    a.Reifegradeinschaetzung: a.Reifegradeinschaetzung(**R, **{d: _dim([5]) for d in GAW_QUICKCHECK}),
    a.Optionen: a.Optionen(**R, optionen=[_option("KI-Richtlinie", [], 5, "Massnahme"),
                                          _option("FAQ-Chatbot", [1, 4, 6, 8], 4, "Pilot"),
                                          _option("Audio-Auswertung", [4, 5], 2, "PoC")]),
    a.Priorisierung: a.Priorisierung(**{**R, "einwaende": ["Mengen fehlen"]}, auswirkungen=[
        a.Auswirkung(name="ki-richtlinie", auswirkung=5, begruendung=""),
        a.Auswirkung(name="FAQ-Chatbot ", auswirkung=4, begruendung=""),
        a.Auswirkung(name="Audio-Auswertung", auswirkung=4, begruendung="")]),
    a.Synthese: a.Synthese(**{**R, "ergebnis": "Die Straße ist frei.", "offene_fragen": ["A?", "A?", "B?"]},
                           begruendung="Weil.", confidence=0.6,
                           naechste_schritte=["1.2.1: Prozess der Anfragen visualisieren"]),
}
AUFGABE_VON = {"Ausgangslage": "moderator_ausgangslage", "Reifegradeinschaetzung": "ki_expertin_reifegrad",
               "Optionen": "ki_expertin_optionen", "Priorisierung": "managerin_prioritaet",
               "Synthese": "moderator_synthese"}


class FakeLLM:
    def __init__(self):
        self.aufrufe, self.tasks, self.lock = [], {}, threading.Lock()

    def __call__(self, system, task, out, tools, fast, max_tokens):
        with self.lock:
            self.aufrufe.append((out.__name__, system, fast))
            self.tasks[out.__name__] = task
        return ANTWORTEN[out].model_copy(deep=True), 100


@pytest.fixture
def lauf():
    def _lauf():
        llm = FakeLLM()
        return PythiaTeam(llm=llm).run(STECKBRIEF, GAW_QUICKCHECK), llm
    return _lauf


def test_three_roles_in_fahrplan_order_with_their_catalogue_steps(lauf):
    out, _ = lauf()
    assert [t.rolle for t in out.team] == ["Moderator:in", "KI-Expert:in", "Manager:in"]
    for t in out.team:
        assert t.schritt_ids == list(rollen()[t.rolle].schritt_ids) and t.ergebnis and t.tokens > 0
    assert out.business_case is None
    assert PythiaOutput.model_validate(out.model_dump())


def test_five_tasks_one_sheet_group_and_every_prompt_names_its_role(lauf):
    _, llm = lauf()
    rollen_aufrufe = [x for x in llm.aufrufe if x[0] != "BlattGruppe"]
    assert len(rollen_aufrufe) == 5
    assert len(llm.aufrufe) - len(rollen_aufrufe) == 1  # only the sheets of the Unternehmensebene
    for _, system, _ in rollen_aufrufe:
        assert "im Pythia-Team" in system and "Das machst du nicht" in system and "3 KI-Agenten" in system
    assert [name for name, _, fast in rollen_aufrufe if not fast] == ["Optionen"]  # only the options on Sonnet


def test_every_task_gets_exactly_the_artefacts_the_ontology_lists(lauf):
    _, llm = lauf()
    aufgaben = datenfluss()["aufgaben"]
    rollen_tasks = {name: task for name, task in llm.tasks.items() if name != "BlattGruppe"}
    assert set(rollen_tasks) == set(AUFGABE_VON)
    for out_name, task in rollen_tasks.items():
        bekommen = re.findall(r"^## (\w+) \(", task, flags=re.MULTILINE)
        assert bekommen == aufgaben[AUFGABE_VON[out_name]]["braucht"], out_name


def test_bmm4ai_sheet_is_not_requested(lauf):
    _, llm = lauf()
    assert "1.1.3" not in llm.tasks["BlattGruppe"] and "1.1.1" in llm.tasks["BlattGruppe"]


def test_quote_not_in_the_description_is_dropped_and_named(lauf):
    out, llm = lauf()
    assert "Kunden warten zu lange" not in llm.tasks["Optionen"]
    assert "immer wieder die gleichen Fragen" in llm.tasks["Optionen"]
    moderation = out.team[0]
    assert any("Lange Wartezeit" in e for e in moderation.einwaende)
    assert moderation.punkte == ["Kabelnetz, 45 Mitarbeitende", "Viele gleiche Anfragen"]


def test_quote_check_ignores_case_quotes_and_spacing_but_not_rewording():
    text = "Viele Kunden stellen  «immer wieder» die gleichen Fragen."
    assert zitat_belegt("Immer wieder die gleichen Fragen", text)
    assert not zitat_belegt("immer die gleichen Fragen", text)
    assert not zitat_belegt("Fragen", text)  # too short to prove anything


def test_quick_check_decides_the_maturity_not_the_model(lauf):
    out, _ = lauf()
    assert [out.reifegrad.model_dump()[d]["score"] for d in GAW_QUICKCHECK] == [2.0, 3.0, 2.0, 3.0, 2.0, 1.0]


def test_roadmap_from_prioritize_and_measure_never_first(lauf):
    out, _ = lauf()
    assert [e.name for e in out.roadmap] == ["FAQ-Chatbot", "Audio-Auswertung", "KI-Richtlinie"]
    assert out.roadmap[0].quadrant == "Quick Win" and out.roadmap[1].quadrant == "Big Bet"


def test_synthesis_sees_the_objections_and_the_chosen_option(lauf):
    _, llm = lauf()
    assert "Mengen fehlen" in llm.tasks["Synthese"]
    assert "## GewaehlteOption" in llm.tasks["Synthese"] and "FAQ-Chatbot" in llm.tasks["Synthese"]


def test_fahrplan_only_the_unternehmensebene_is_done(lauf):
    out, _ = lauf()
    status = {s.schritt_id: s for s in out.fahrplan.schritte}
    assert len(status) == 32
    assert status["1.1.2"].status == "uebersprungen" and status["1.1.2"].grund == "nur ein Produkt"
    assert status["1.1.5"].status == "bearbeitet"  # the Moderator:in may only skip her own steps
    assert status["1.1.3"].status == "workshop" and "Canvas" in status["1.1.3"].grund
    assert status["1.2.1"].status == "workshop" and "Prozessebene" in status["1.2.1"].grund
    assert status["1.3.1.4"].grund == "Nur in der vertieften Variante"
    assert {s.status for sid, s in status.items() if not sid.startswith("1.1.")} == {"workshop"}


def test_open_questions_and_swiss_spelling(lauf):
    out, _ = lauf()
    assert out.offene_fragen == ["A?", "B?"]
    assert "ß" not in out.model_dump_json()


def test_missing_structured_output_is_retried_once():
    class Flaky(FakeLLM):
        def __call__(self, system, task, out, tools, fast, max_tokens):
            if out is a.Ausgangslage and max_tokens is None:
                return None, 10
            return super().__call__(system, task, out, tools, fast, max_tokens)
    out = PythiaTeam(llm=Flaky()).run(STECKBRIEF, None)
    assert out.team[0].tokens == 10 + 100 + 100  # failed try, retry, synthesis


def test_no_blocker_when_every_dimension_is_high():
    out = PythiaTeam(llm=FakeLLM()).run(STECKBRIEF, {d: [5] for d in GAW_QUICKCHECK})
    ki = next(t for t in out.team if t.rolle == "KI-Expert:in")
    assert "Blocker keiner" in ki.punkte[0]


def test_live_events_name_every_role_and_never_break_the_run():
    ereignisse = []
    PythiaTeam(llm=FakeLLM(), melden=ereignisse.append).run(STECKBRIEF, GAW_QUICKCHECK)
    assert {e["rolle"] for e in ereignisse if e["status"] == "laeuft"} == set(rollen()) | {"Pythia"}
    assert all(e["titel"] for e in ereignisse)

    def kaputt(_):
        raise RuntimeError("Frontend weg")
    assert PythiaTeam(llm=FakeLLM(), melden=kaputt).run(STECKBRIEF, GAW_QUICKCHECK)


def test_first_sentence_names_where_the_maturity_comes_from():
    ohne = PythiaTeam(llm=FakeLLM()).run(STECKBRIEF, None)  # the fake rates every dimension 5
    assert ohne.ergebnis.startswith("Nach Einschätzung der KI-Expert:in ist das KMU bereits auf hohem KI-Niveau")
    mit = PythiaTeam(llm=FakeLLM()).run(STECKBRIEF, {d: [5] for d in GAW_QUICKCHECK})
    assert mit.ergebnis.startswith("Laut Quick-Check")
