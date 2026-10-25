"""Competency questions (SPARQL) the ontology must answer. Fails loudly if one returns nothing."""
from pathlib import Path

from rdflib import Graph

g = Graph().parse(Path(__file__).parent / "pythia.ttl")
PFX = "PREFIX p: <https://pythia.team/ontology#>\n"
FRAGEN = {
    "Welche Schritte hat die vereinfachte Variante auf der Unternehmensebene?":
        "SELECT ?id ?t WHERE { ?s p:aufEbene p:Unternehmensebene ; p:vereinfacht true ; p:schrittId ?id ; p:titel ?t } ORDER BY ?id",
    "Welche Leitfragen gehören zu Schritt 1.1.6?":
        "SELECT ?q WHERE { ?s p:schrittId '1.1.6' ; p:leitfrage ?q }",
    "Was kommt nach der Wert-Aufwand-Matrix (1.3.3.4)?":
        "SELECT ?id ?t WHERE { ?s p:schrittId '1.3.3.4' ; p:nachfolger ?n . ?n p:schrittId ?id ; p:titel ?t }",
    "Wo steht Schritt 1.2.3 im Katalog?":
        "SELECT ?q WHERE { ?s p:schrittId '1.2.3' ; p:quelle ?q }",
    "Welche Relationen hat BMM4AI?":
        "SELECT ?r ?l WHERE { ?r rdfs:label ?l . FILTER(STRSTARTS(STR(?l), 'BMM4AI')) }",
    "Welche Rollen verlangt Schritt 1.3.3.2 in der vertieften Variante?":
        "SELECT ?l WHERE { ?s p:schrittId '1.3.3.2' ; p:rolleVertieft ?r . ?r rdfs:label ?l }",
    "Welche Schritte bearbeitet die IT-Leiter:in im Pythia-Team?":
        "SELECT ?id WHERE { ?s p:bearbeitetVon ?r ; p:schrittId ?id . ?r rdfs:label 'IT-Leiter:in'@de } ORDER BY ?id",
    "Welche Artefakte braucht die Aufgabe, die Schritt 1.1.5 bearbeitet, und aus welchem Schritt stammen sie?":
        "SELECT ?l ?id WHERE { ?a p:bearbeitet ?s ; p:braucht ?x . ?s p:schrittId '1.1.5' . ?x rdfs:label ?l . "
        "OPTIONAL { ?x p:ausSchritt ?q . ?q p:schrittId ?id } } ORDER BY ?id",
}
fails = 0
for frage, q in FRAGEN.items():
    rows = list(g.query(PFX + "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n" + q))
    print(f"\n{frage} ({len(rows)})")
    for r in rows[:6]:
        print("  ", " | ".join(str(x) for x in r))
    fails += not rows
raise SystemExit(1 if fails else 0)
