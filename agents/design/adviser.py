"""Design-Phase-Adviser: from a Steckbrief to the prepared design phase of KI-4-KMU (Praxisleitfaden S. 24–44).

Order of the guide, one LLM call per step, the code decides everything that is a rule:
  1 Unternehmensebene      situation, BCG portfolio, capability map       stops here if no concrete goal (S. 28)
  2 Prozessebene           process, Wissensaufgaben WIA/DIA with quotes  stops here if no quote holds
  3 Priorisierung          options, Wirkung × Machbarkeit               quadrant and rank in code
  4 in parallel on rank 1  Ziele (BSC, KPIs) · Nutzer (persona, storyboard) · Problemstellung (6 W, POV)
  5 Lösung                 Crazy 8, 2×2, existing solutions, prototype, test plan
Every result goes through pruefung.py; the findings travel with the result.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, Field

from design.llm import Antwort
from design.pruefung import Befund, pruefe, zitat_belegt
from design.schritte import (
    Anwendungsoption,
    Loesung,
    Nutzer,
    Priorisierung,
    Problemstellung,
    Prozessebene,
    Unternehmensebene,
    Ziele,
)

PROMPTS = Path(__file__).resolve().parent / "prompts"
SCHWELLE = 3  # Wirkung and Machbarkeit at or above 3 count as high (same threshold as tools/prioritize.py)


class LLM(Protocol):
    def strukturiert(self, system: str, aufgabe: str, schema: type[BaseModel]) -> Antwort: ...


class RangOption(BaseModel):
    name: str
    quadrant: str
    wirkung: int
    machbarkeit: float


class DesignErgebnis(BaseModel):
    steckbrief: str
    status: str = Field(description="vollstaendig | nur_unternehmensebene | keine_wissensaufgaben")
    fazit: str
    unternehmen: Unternehmensebene
    prozess: Prozessebene | None = None
    priorisierung: Priorisierung | None = None
    rangliste: list[RangOption] = Field(default_factory=list)
    gewaehlte_option: Anwendungsoption | None = None
    ziele: Ziele | None = None
    nutzer: Nutzer | None = None
    problem: Problemstellung | None = None
    loesung: Loesung | None = None
    befunde: list[Befund] = Field(default_factory=list)
    tokens: int = 0
    dauer_s: float = 0.0


def quadrant(wirkung: float, machbarkeit: float) -> str:
    hoch_wirkung, machbar = wirkung >= SCHWELLE, machbarkeit >= SCHWELLE
    if hoch_wirkung:
        return "Quick Win" if machbar else "Big Bet"
    return "Maybe" if machbar else "Time Sink"


def rangliste(p: Priorisierung) -> list[RangOption]:
    """Quick Wins first, then by Wirkung × Machbarkeit (S. 32: the matrix decides what goes on)."""
    reihenfolge = {"Quick Win": 0, "Big Bet": 1, "Maybe": 2, "Time Sink": 3}
    rang = [RangOption(name=o.name, quadrant=quadrant(o.wirkung, o.machbarkeit.mittel), wirkung=o.wirkung,
                       machbarkeit=o.machbarkeit.mittel) for o in p.optionen]
    return sorted(rang, key=lambda r: (reihenfolge[r.quadrant], -r.wirkung * r.machbarkeit))


def _json(*teile: tuple[str, object]) -> str:
    def text(inhalt):
        if isinstance(inhalt, str):
            return inhalt
        return json.dumps(inhalt, ensure_ascii=False, indent=1,
                          default=lambda o: o.model_dump() if isinstance(o, BaseModel) else str(o))
    return "\n\n".join(f"## {titel}\n{text(inhalt)}" for titel, inhalt in teile)


class DesignAdviser:
    def __init__(self, llm: LLM):
        self.llm = llm
        self.basis = (PROMPTS / "basis.md").read_text(encoding="utf-8").strip()
        self.tokens = 0
        self.verworfen = []  # Wissensaufgaben whose quote is not in the Steckbrief: dropped, reported as Befund

    def schritt(self, name: str, schema: type[BaseModel], *kontext: tuple[str, object]) -> BaseModel:
        system = self.basis + "\n\n" + (PROMPTS / f"{name}.md").read_text(encoding="utf-8").strip()
        antwort = self.llm.strukturiert(system, _json(*kontext), schema)
        self.tokens += antwort.tokens
        return antwort.daten

    def beraten(self, steckbrief: str) -> DesignErgebnis:
        start = time.perf_counter()
        sb = ("Steckbrief des KMU", steckbrief)

        unternehmen: Unternehmensebene = self.schritt("unternehmen", Unternehmensebene, sb)
        if not unternehmen.ziel_klar:
            return self._fertig(start, steckbrief, "nur_unternehmensebene", unternehmen,
                                fazit="Der Steckbrief nennt kein konkretes Problem oder Ziel. Nach dem Leitfaden "
                                      "beginnt die Arbeit darum auf Unternehmensebene: zuerst die Fragen unten im "
                                      "Einstiegs-Workshop mit der Geschäftsleitung klären, dann weiter.")

        prozess = self._prozess_mit_belegen(steckbrief, unternehmen)
        self.verworfen = [w for w in prozess.wissensaufgaben if not zitat_belegt(w.zitat, steckbrief)]
        prozess.wissensaufgaben = [w for w in prozess.wissensaufgaben if w not in self.verworfen]
        if not prozess.wissensaufgaben:
            return self._fertig(start, steckbrief, "keine_wissensaufgaben", unternehmen, prozess=prozess,
                                fazit="Im Steckbrief ist keine Wissens- oder Datenaufgabe belegt. Bitte den Prozess "
                                      "genauer beschreiben: wer macht was, womit, wo hakt es.")

        prio: Priorisierung = self.schritt("priorisierung", Priorisierung, ("Unternehmensebene", unternehmen),
                                           ("Prozessebene", prozess))
        rang = rangliste(prio)
        beste = next(o for o in prio.optionen if o.name == rang[0].name)
        auftrag = (("Steckbrief des KMU", steckbrief), ("Gewählte Anwendungsoption", beste),
                   ("Prozessebene", prozess))

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_ziele = pool.submit(self.schritt, "ziele", Ziele, *auftrag,
                                  ("Fähigkeiten", unternehmen.faehigkeiten))
            f_nutzer = pool.submit(self.schritt, "nutzer", Nutzer, *auftrag)
            f_problem = pool.submit(self.schritt, "problem", Problemstellung, *auftrag)
        ziele, nutzer, problem = f_ziele.result(), f_nutzer.result(), f_problem.result()

        loesung: Loesung = self.schritt("loesung", Loesung, ("Gewählte Anwendungsoption", beste),
                                        ("Problemstellung", problem), ("Persona", nutzer.persona))
        fazit = (f"Start mit «{beste.name}» ({rang[0].quadrant}: Wirkung {beste.wirkung}/5, Machbarkeit "
                 f"{beste.machbarkeit.mittel}/5). Point of View: {problem.point_of_view} Nächster Schritt: "
                 f"{loesung.prototyp_typ} ({loesung.fidelity}) zu «{loesung.gewaehlte_idee}» bauen und mit der "
                 "Demo-Methode testen. Persona und Storyboard sind Hypothesen für die Fokusgruppe.")
        return self._fertig(start, steckbrief, "vollstaendig", unternehmen, prozess=prozess, priorisierung=prio,
                            rangliste=rang, gewaehlte_option=beste, ziele=ziele, nutzer=nutzer, problem=problem,
                            loesung=loesung, fazit=fazit)

    def _prozess_mit_belegen(self, steckbrief: str, unternehmen: Unternehmensebene) -> Prozessebene:
        """The model tends to quote its own summary instead of the Steckbrief (live runs CCT, 30.11.); one repair
        round names the failed quotes. Whatever still fails is dropped by the caller and reported."""
        sb, ue = ("Steckbrief des KMU (einzige Quelle für Zitate)", steckbrief), ("Unternehmensebene", unternehmen)
        prozess: Prozessebene = self.schritt("prozess", Prozessebene, sb, ue)
        falsch = [w for w in prozess.wissensaufgaben if not zitat_belegt(w.zitat, steckbrief)]
        if not falsch:
            return prozess
        rueckmeldung = ("Diese Zitate stehen NICHT wörtlich im Steckbrief: "
                        + "; ".join(f"«{w.zitat}» (Aufgabe «{w.aufgabe}»)" for w in falsch)
                        + ". Ersetze jedes durch ein zusammenhängendes Stück, das Zeichen für Zeichen im Steckbrief "
                          "steht, oder streiche die Aufgabe, wenn der Steckbrief sie nicht belegt.")
        return self.schritt("prozess", Prozessebene, sb, ue, ("Dein erster Entwurf", prozess),
                            ("Korrektur", rueckmeldung))

    def _fertig(self, start: float, steckbrief: str, status: str, unternehmen: Unternehmensebene, fazit: str,
                **rest) -> DesignErgebnis:
        ergebnis = DesignErgebnis(steckbrief=steckbrief, status=status, fazit=fazit, unternehmen=unternehmen,
                                  **rest)
        ergebnis.befunde = [Befund(regel="Zitat steht wörtlich im Steckbrief", schritt="Prozessebene", ok=False,
                                   stufe="fehler", detail=f"verworfen: «{w.aufgabe}», Zitat «{w.zitat}»")
                            for w in self.verworfen] + pruefe(ergebnis)
        ergebnis.tokens = self.tokens
        ergebnis.dauer_s = round(time.perf_counter() - start, 1)
        return ergebnis
