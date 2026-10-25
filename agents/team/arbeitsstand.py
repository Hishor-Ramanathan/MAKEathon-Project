"""The Arbeitsstand: shared work state of one consultation (blackboard, issue #58).

Each task of the Pythia-Team gets only the artefacts its `braucht` lists in the ontology
(ontology/datenfluss.json, issue #57) and stores what its `liefert` lists. With a DynamoDB table every artefact
is one item (session_id, artefakt) and is read back from there; without one, or once DynamoDB fails, the work
state lives in memory, so a consultation never fails on storage.
"""
import json
import logging
import os
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import boto3
from pydantic import BaseModel

ONTOLOGIE = Path(__file__).resolve().parent.parent / "data" / "pythia.json"
ERGEBNIS = "ergebnis"  # the final PythiaOutput, stored next to the artefacts

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def datenfluss() -> dict:
    """Artefacts and tasks of the ontology by name."""
    daten = json.loads(ONTOLOGIE.read_text(encoding="utf-8"))
    return {"artefakte": {a["name"]: a for a in daten["artefakte"]},
            "aufgaben": {t["name"]: t for t in daten["aufgaben"]}}


def _plain(inhalt):
    """Pydantic models and lists of them as plain JSON data."""
    return json.loads(json.dumps(inhalt, ensure_ascii=False,
                                 default=lambda o: o.model_dump(mode="json") if isinstance(o, BaseModel) else str(o)))


class Arbeitsstand:
    def __init__(self, session_id: str, tabelle: str | None = None, client=None):
        self.session_id = session_id
        self.tabelle = tabelle
        self._client = client
        self._fluss = datenfluss()
        self._speicher: dict[str, object] = {}  # every artefact of this run, also when DynamoDB is used

    def eingabe(self, name: str, inhalt) -> None:
        """Stores an artefact no task delivers: Steckbrief, QuickCheck, Teamprotokoll."""
        if self._fluss["artefakte"][name]["schritt"]:
            raise ValueError(f"{name} liefert eine Aufgabe, keine Eingabe")
        self._speichern(name, "", inhalt)

    def ablegen(self, aufgabe: str, artefakte: dict) -> None:
        """Stores what one task delivered; the names must equal its `liefert` in the ontology."""
        erwartet = self._fluss["aufgaben"][aufgabe]["liefert"]
        if sorted(artefakte) != sorted(erwartet):
            raise ValueError(f"{aufgabe} liefert laut Ontologie {erwartet}, nicht {sorted(artefakte)}")
        for name, inhalt in artefakte.items():
            self._speichern(name, aufgabe, inhalt)

    def kontext(self, aufgabe: str) -> str:
        """The input of a task: only the artefacts in its `braucht`, each under its own heading."""
        stand = self._lesen()
        teile = []
        for name in self._fluss["aufgaben"][aufgabe]["braucht"]:
            a = self._fluss["artefakte"][name]
            if name not in stand:
                if a["schritt"]:  # an optional input (QuickCheck) may be missing, a step's result may not
                    raise RuntimeError(f"{aufgabe} braucht {name}, das noch keine Aufgabe geliefert hat")
                continue
            herkunft = f", Schritt {a['schritt']}" if a["schritt"] else ""
            inhalt = stand[name] if isinstance(stand[name], str) else json.dumps(stand[name], ensure_ascii=False)
            teile.append(f"## {name} ({a['beschreibung']}{herkunft})\n{inhalt}")
        return "\n\n".join(teile)

    def ergebnis(self, output: BaseModel) -> None:
        """Stores the final output, so the whole consultation sits under one session_id."""
        self._speichern(ERGEBNIS, "", output)

    # Storage ------------------------------------------------------------------------------------------------
    def _speichern(self, name: str, aufgabe: str, inhalt) -> None:
        inhalt = _plain(inhalt)
        self._speicher[name] = inhalt
        if not self.tabelle:
            return
        schritt = self._fluss["artefakte"].get(name, {}).get("schritt", "")
        try:
            self._dynamodb().put_item(TableName=self.tabelle, Item={
                "session_id": {"S": self.session_id}, "artefakt": {"S": name}, "aufgabe": {"S": aufgabe},
                "schritt": {"S": schritt}, "inhalt": {"S": json.dumps(inhalt, ensure_ascii=False)},
                "erstellt": {"S": datetime.now(timezone.utc).isoformat(timespec="seconds")}})
        except Exception:  # noqa: BLE001 - storage must not fail the consultation
            log.exception("DynamoDB %s nicht erreichbar, Arbeitsstand bleibt im Speicher", self.tabelle)
            self.tabelle = None  # ponytail: one failure switches DynamoDB off for this run, no retry later

    def _lesen(self) -> dict[str, object]:
        if not self.tabelle:
            return self._speicher
        try:
            items = self._dynamodb().query(
                TableName=self.tabelle, ConsistentRead=True, KeyConditionExpression="session_id = :s",
                ExpressionAttributeValues={":s": {"S": self.session_id}})["Items"]
        except Exception:  # noqa: BLE001
            log.exception("DynamoDB %s nicht lesbar, Arbeitsstand aus dem Speicher", self.tabelle)
            return self._speicher
        # Only artefacts of this run: an earlier run under the same session_id may have left others.
        return {i["artefakt"]["S"]: json.loads(i["inhalt"]["S"]) for i in items if i["artefakt"]["S"] in self._speicher}

    def _dynamodb(self):
        if self._client is None:
            self._client = boto3.client("dynamodb", region_name=os.getenv("AWS_REGION", "us-east-1"))
        return self._client
