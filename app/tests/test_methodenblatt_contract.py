"""Contract of agents/methodenblatt.py and the Vorlagen config (content/vorlagen.json)."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
AGENTS_DIR = REPO / "agents"
TYPEN = {"matrix", "raster", "tabelle", "graph", "abfolge", "workshop", "roadmap"}
TYP_KEYS = {"matrix": {"achsen", "quadranten", "schwelle"}, "raster": {"felder"}, "tabelle": {"spalten"},
            "graph": {"gruppen"}, "abfolge": {"spalten"}}

sys.path.insert(0, str(AGENTS_DIR))
try:
    from methodenblatt import (
        Graph,
        Kante,
        Knoten,
        MatrixPunkt,
        Methodenblatt,
        Raster,
        Tabelle,
        load_vorlagen,
        matrix_quadrant,
        validate_blatt,
    )
    from schema import PythiaOutput
finally:
    sys.path.remove(str(AGENTS_DIR))


@pytest.fixture(scope="module")
def vorlagen() -> dict[str, dict]:
    return load_vorlagen()


def test_every_ontology_step_has_a_vorlage_with_its_keys(vorlagen):
    knoten = json.loads((REPO / "ontology" / "pythia.json").read_text(encoding="utf-8"))["knoten"]
    assert set(vorlagen) == {k["schritt_id"] for k in knoten}
    for k in knoten:
        vorlage = vorlagen[k["schritt_id"]]
        assert vorlage["typ"] in TYPEN, k["schritt_id"]
        assert (vorlage["titel"], vorlage["quelle"]) == (k["titel"], k["quelle"])
        if vorlage["typ"] in TYP_KEYS:
            assert {"gruppe", "anweisung"} | TYP_KEYS[vorlage["typ"]] <= set(vorlage), k["schritt_id"]
            assert vorlage["gruppe"] in {"unternehmen", "prozess", "aufgabe", "run"}


def test_bundled_vorlagen_equal_the_content_file():
    assert (AGENTS_DIR / "data" / "vorlagen.json").read_bytes() == (REPO / "content" / "vorlagen.json").read_bytes()


def test_validate_drops_unknown_raster_fields(vorlagen):
    blatt = Methodenblatt(schritt_id="3.1", inhalt=Raster(felder=[
        {"titel": "Recht", "eintraege": ["revDSG"]}, {"titel": "Marketing", "eintraege": ["x"]}]))
    assert [f.titel for f in validate_blatt(blatt, vorlagen["3.1"]).inhalt.felder] == ["Recht"]


def test_validate_pads_and_truncates_table_rows(vorlagen):
    blatt = Methodenblatt(schritt_id="1.2.3", inhalt=Tabelle(zeilen=[["Kunden"], list("abcdef")]))
    assert validate_blatt(blatt, vorlagen["1.2.3"]).inhalt.zeilen == [["Kunden", "", "", ""], list("abcd")]


def test_validate_drops_unknown_groups_and_their_edges(vorlagen):
    blatt = Methodenblatt(schritt_id="1.3.4.2", inhalt=Graph(
        knoten=[Knoten(id="p", label="Disponentin", gruppe="Person"),
                Knoten(id="k", label="Pythia", gruppe="KI-System"),
                Knoten(id="z", label="Wolke", gruppe="Sonstiges")],
        kanten=[Kante(von="p", nach="k"), Kante(von="k", nach="z"), Kante(von="p", nach="fehlt")]))
    inhalt = validate_blatt(blatt, vorlagen["1.3.4.2"]).inhalt
    assert [k.id for k in inhalt.knoten] == ["p", "k"]
    assert [(k.von, k.nach) for k in inhalt.kanten] == [("p", "k")]


def test_validate_drops_cards_outside_the_lanes(vorlagen):
    blatt = Methodenblatt.model_validate({"schritt_id": "1.3.4.3", "inhalt": {"typ": "abfolge", "karten": [
        {"titel": "a", "text": "", "spalte": "KI"}, {"titel": "b", "text": "", "spalte": "Roboter"}]}})
    assert [k.titel for k in validate_blatt(blatt, vorlagen["1.3.4.3"]).inhalt.karten] == ["a"]


def test_validate_keeps_free_lanes_when_the_vorlage_has_none(vorlagen):
    blatt = Methodenblatt.model_validate({"schritt_id": "1.3.2.1", "inhalt": {"typ": "abfolge", "karten": [
        {"titel": "Auftrag erfassen", "text": "", "spalte": "Disposition"}]}})
    assert len(validate_blatt(blatt, vorlagen["1.3.2.1"]).inhalt.karten) == 1


def test_validate_raises_when_nothing_is_left(vorlagen):
    blatt = Methodenblatt(schritt_id="3.1", inhalt=Raster(felder=[{"titel": "Marketing", "eintraege": ["x"]}]))
    with pytest.raises(ValueError):
        validate_blatt(blatt, vorlagen["3.1"])


def test_validate_raises_on_wrong_typ(vorlagen):
    blatt = Methodenblatt(schritt_id="1.1.2", inhalt=Raster(felder=[{"titel": "Recht", "eintraege": []}]))
    with pytest.raises(ValueError):
        validate_blatt(blatt, vorlagen["1.1.2"])


@pytest.mark.parametrize(("x", "y", "quadrant"), [
    (3, 3, "Star"), (2.9, 3, "Question Mark"), (3, 2.9, "Cash Cow"), (1, 1, "Poor Dog")])
def test_matrix_quadrant_at_the_threshold(vorlagen, x, y, quadrant):
    punkt = MatrixPunkt(name="Linienverkehr", x=x, y=y, begruendung="")
    assert matrix_quadrant(punkt, vorlagen["1.1.2"]) == quadrant


def test_old_mock_without_methodenblaetter_still_validates():
    answer = json.loads((REPO / "app" / "mock_output.json").read_text(encoding="utf-8"))
    answer.pop("methodenblaetter", None)
    answer["kosten"] = {"tokens": 1, "latenz_s": 1.0}
    assert PythiaOutput.model_validate(answer).methodenblaetter == {}
