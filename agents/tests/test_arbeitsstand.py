"""Arbeitsstand (issue #58): each task reads only its artefacts, from DynamoDB when a table is set."""
import pytest

from team.arbeitsstand import Arbeitsstand


class FakeDynamoDB:
    """put_item and query of the low-level client, kept in a dict; `kaputt` simulates an outage."""

    def __init__(self, kaputt: bool = False):
        self.items, self.kaputt, self.queries = {}, kaputt, 0

    def put_item(self, TableName, Item):
        if self.kaputt:
            raise ConnectionError("DynamoDB down")
        self.items[(Item["session_id"]["S"], Item["artefakt"]["S"])] = Item

    def query(self, TableName, ConsistentRead, KeyConditionExpression, ExpressionAttributeValues):
        self.queries += 1
        session = ExpressionAttributeValues[":s"]["S"]
        return {"Items": [i for (s, _), i in self.items.items() if s == session]}


def _stand_nach_stufe_1(client=None) -> Arbeitsstand:
    stand = Arbeitsstand("s1", "pythia-sessions" if client else None, client)
    stand.eingabe("Steckbrief", "Kabelnetz, 45 Mitarbeitende.")
    stand.ablegen("moderator_ausgangslage", {"Ausgangslage": {"branche": "Kabelnetz"}, "Portfolio": [],
                                             "BMM4AI": {"ai_vision": "offen"}, "CapabilityMap": [{"name": "Service"}]})
    return stand


def test_context_holds_only_what_the_task_needs():
    kontext = _stand_nach_stufe_1().kontext("it_leiterin_landschaft")  # braucht: Steckbrief, Ausgangslage
    assert "## Steckbrief" in kontext and "Kabelnetz, 45 Mitarbeitende." in kontext
    assert "## Ausgangslage" in kontext and "Schritt 1.1.1" in kontext
    assert "CapabilityMap" not in kontext and "BMM4AI" not in kontext


def test_a_task_must_deliver_exactly_its_artefacts():
    with pytest.raises(ValueError, match="liefert laut Ontologie"):
        Arbeitsstand("s").ablegen("it_leiterin_landschaft", {"ITLandschaft": {}, "Systemkontext": {}})
    with pytest.raises(ValueError, match="keine Eingabe"):
        Arbeitsstand("s").eingabe("Ausgangslage", {})


def test_missing_step_result_fails_but_missing_quick_check_is_skipped():
    stand = _stand_nach_stufe_1()
    assert "QuickCheck" not in stand.kontext("ki_expertin_reifegrad")
    with pytest.raises(RuntimeError, match="braucht Wissensaufgaben"):
        stand.kontext("ki_expertin_optionen")


def test_artefacts_are_written_to_and_read_from_dynamodb():
    db = FakeDynamoDB()
    stand = _stand_nach_stufe_1(db)
    assert db.items[("s1", "CapabilityMap")]["aufgabe"]["S"] == "moderator_ausgangslage"
    assert db.items[("s1", "CapabilityMap")]["schritt"]["S"] == "1.1.4"
    db.items[("s1", "Ausgangslage")]["inhalt"]["S"] = '{"branche": "aus DynamoDB"}'
    assert "aus DynamoDB" in stand.kontext("it_leiterin_landschaft")


def test_an_earlier_run_under_the_same_session_does_not_leak_in():
    db = FakeDynamoDB()
    Arbeitsstand("s1", "t", db).eingabe("QuickCheck", {"Daten": [5]})
    neu = _stand_nach_stufe_1(db)  # same session_id, no quick check this time
    assert "QuickCheck" not in neu.kontext("ki_expertin_reifegrad")


def test_dynamodb_outage_does_not_fail_the_run():
    stand = _stand_nach_stufe_1(FakeDynamoDB(kaputt=True))
    assert stand.tabelle is None
    assert "Kabelnetz" in stand.kontext("it_leiterin_landschaft")
