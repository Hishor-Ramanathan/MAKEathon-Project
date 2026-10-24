from tools.prioritize import handler, prioritize


def option(name, impact, feasibility, criteria=(1,)):
    return {"name": name, "auswirkung": impact, "kriterien": list(criteria),
            "machbarkeit": dict(zip(("daten", "ressourcen", "aufwand", "risiko"), feasibility))}


def test_contract_example():
    result = prioritize([option("Auftragseingang", 4, (4, 3, 4, 4), (4, 5, 6, 8))])
    assert result["optionen"] == [
        {"name": "Auftragseingang", "auswirkung": 4, "machbarkeit": 3.8, "quadrant": "Quick Win", "rang": 1},
    ]


def test_quadrants():
    result = prioritize([
        option("quick", 3, (3, 3, 3, 3)), option("bet", 5, (2, 2, 2, 2)),
        option("maybe", 2, (5, 5, 5, 5)), option("sink", 1, (1, 1, 1, 1)),
    ])
    assert {o["name"]: o["quadrant"] for o in result["optionen"]} == {
        "quick": "Quick Win", "bet": "Big Bet", "maybe": "Maybe", "sink": "Time Sink",
    }


def test_rank_by_impact_times_feasibility():
    result = prioritize([option("low", 2, (2, 2, 2, 2)), option("high", 5, (4, 4, 4, 4))])
    assert [o["name"] for o in result["optionen"]] == ["high", "low"]


def test_tie_goes_to_more_criteria():
    result = prioritize([option("few", 4, (4, 4, 4, 4), (1,)), option("many", 4, (4, 4, 4, 4), (1, 2, 3))])
    assert result["optionen"][0]["name"] == "many"


def test_quadrant_uses_unrounded_feasibility():
    # mean 2.75 must stay below the threshold of 3 even though it is shown as 2.8
    assert prioritize([option("edge", 4, (3, 3, 3, 2))])["optionen"][0]["quadrant"] == "Big Bet"


def test_criterion_outside_1_to_8_is_rejected():
    assert "1–8" in handler({"optionen": [option("x", 3, (3, 3, 3, 3), (9,))]}, None)["error"]


def test_empty_options_are_rejected():
    assert "optionen" in handler({"optionen": []}, None)["error"]


def test_bool_criterion_is_rejected():
    assert "1–8" in handler({"optionen": [option("x", 3, (3, 3, 3, 3), (True,))]}, None)["error"]


def test_integer_impact_stays_integer():
    assert type(prioritize([option("x", 4, (3, 3, 3, 3))])["optionen"][0]["auswirkung"]) is int
