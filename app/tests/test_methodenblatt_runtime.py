"""Strands-free runtime parts of the sheet agents: prompt body per group and acceptance of their sheets."""
import json
import sys
from pathlib import Path

import pytest

AGENTS_DIR = Path(__file__).resolve().parents[2] / "agents"

sys.path.insert(0, str(AGENTS_DIR))
try:
    from methodenblatt import GRUPPEN, Methodenblatt, Raster, accept_group, load_vorlagen, sheet_task
finally:
    sys.path.remove(str(AGENTS_DIR))


@pytest.fixture(scope="module")
def vorlagen() -> dict[str, dict]:
    return load_vorlagen()


@pytest.mark.parametrize("gruppe", GRUPPEN)
def test_sheet_task_contains_only_the_groups_templates(gruppe, vorlagen):
    task = sheet_task(gruppe, vorlagen, "Profil X", "Kontext Y")
    eigene = json.loads(task.split("\n\nFirmenprofil:")[0].split(":\n", 1)[1])
    assert {v["schritt_id"] for v in eigene} == {sid for sid, v in vorlagen.items() if v.get("gruppe") == gruppe}
    assert all("anweisung" in v and "gruppe" not in v for v in eigene)
    assert "Profil X" in task and task.endswith("Kontext Y")


def test_accept_group_drops_foreign_and_invalid_sheets(vorlagen):
    gut = Methodenblatt(schritt_id="3.1", inhalt=Raster(felder=[{"titel": "Recht", "eintraege": ["revDSG"]}]))
    unbekanntes_feld = Methodenblatt(schritt_id="3.1", inhalt=Raster(felder=[{"titel": "Marketing", "eintraege": []}]))
    fremd = Methodenblatt(schritt_id="1.1.1", inhalt=Raster(felder=[{"titel": "Kanäle", "eintraege": ["Shop"]}]))
    erfunden = Methodenblatt(schritt_id="9.9", inhalt=Raster(felder=[{"titel": "Recht", "eintraege": []}]))
    assert vorlagen["3.1"]["gruppe"] == "run" and vorlagen["1.1.1"]["gruppe"] == "unternehmen"

    assert list(accept_group("run", [fremd, erfunden, gut], vorlagen)) == ["3.1"]
    assert accept_group("run", [unbekanntes_feld], vorlagen) == {}
