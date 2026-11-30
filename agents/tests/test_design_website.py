"""Website draft offline: address safety, page selection, text extraction, quote check (fake pages, fake LLM)."""
import pytest

from design import website
from design.llm import Antwort
from design.website import (
    Angabe,
    Firmenwebsite,
    UnsichereAdresse,
    WebsiteAngaben,
    pruefe_adresse,
    unterseiten,
    zerlegen,
)

START = """<html><head><style>.x{}</style><script>var a=1;</script></head><body>
<nav><a href="/ueber-uns">Über uns</a><a href="/leistungen">Leistungen</a><a href="/jobs">Jobs</a>
<a href="https://andere.ch/ueber">fremd</a><a href="/datenschutz">Datenschutz</a>
<a href="/prospekt.pdf">Prospekt</a></nav>
<h1>Muster Haustechnik AG</h1><p>Wir planen und installieren Heizungen im Kanton Solothurn.</p>
<footer>© 2026 Impressum</footer></body></html>"""
SEITEN = {
    "https://muster.ch": START,
    "https://muster.ch/ueber-uns": "<p>Seit 1985 beschäftigen wir rund 40 Mitarbeitende in Olten und Grenchen.</p>",
    "https://muster.ch/leistungen": "<p>Heizung, Sanitär und Wärmepumpen für Private und Gewerbe.</p>",
    "https://muster.ch/jobs": "<p>Wir suchen per sofort zwei Servicetechniker Heizung (100 %).</p>",
    "https://muster.ch/robots.txt": "User-agent: *\nDisallow: /jobs",
}


@pytest.fixture(autouse=True)
def oeffentlich(monkeypatch):
    """Every test host counts as public; the address check itself is tested on real loopback/metadata IPs."""
    monkeypatch.setattr(website, "pruefe_adresse", lambda url: url.strip())


class FakeLLM:
    def __init__(self, angaben):
        self.angaben = angaben

    def strukturiert(self, system, aufgabe, schema):
        assert "var a=1" not in aufgabe and "Impressum" not in aufgabe
        return Antwort(WebsiteAngaben(angaben=self.angaben), 10)


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://169.254.169.254/latest/meta-data/",
                                 "http://localhost:8501", "file:///etc/passwd", "ftp://muster.ch"])
def test_interne_und_fremde_adressen_abgelehnt(url):
    with pytest.raises(UnsichereAdresse):
        pruefe_adresse(url)


def test_text_ohne_script_nav_footer_und_passende_unterseiten():
    text, links = zerlegen(START)
    assert "Wir planen und installieren Heizungen" in text
    assert "var a" not in text and "Impressum" not in text and "Über uns" not in text
    assert unterseiten("https://muster.ch", links) == [
        "https://muster.ch/ueber-uns", "https://muster.ch/leistungen", "https://muster.ch/jobs"]


def test_robots_und_zitatpruefung():
    angaben = [
        Angabe(feld="Grösse", aussage="Rund 40 Mitarbeitende", zitat="rund 40 Mitarbeitende in Olten",
               url="https://muster.ch/ueber-uns"),
        Angabe(feld="Angebot", aussage="Heizung und Wärmepumpen", zitat="Heizung, Sanitär und Wärmepumpen",
               url="https://muster.ch/leistungen"),
        Angabe(feld="Branche", aussage="Marktführer", zitat="führender Anbieter der Schweiz",  # not on the page
               url="https://muster.ch"),
    ]
    entwurf = Firmenwebsite("muster.ch", holen_fn=SEITEN.__getitem__).steckbrief(FakeLLM(angaben))
    assert "https://muster.ch/jobs" not in entwurf.seiten  # robots.txt forbids it
    assert [a.feld for a in entwurf.angaben] == ["Grösse", "Angebot"]
    assert entwurf.verworfen[0].zitat == "führender Anbieter der Schweiz"
    assert "Noch zu ergänzen" in entwurf.text and "rund 40 Mitarbeitende in Olten" in entwurf.text


def test_seite_ohne_text_gibt_hinweis():
    leer = {"https://leer.ch": "<html><body><div id='app'></div><script>render()</script></body></html>"}
    entwurf = Firmenwebsite("https://leer.ch", holen_fn=lambda u: leer.get(u, "")).steckbrief(FakeLLM([]))
    assert not entwurf.angaben and "JavaScript" in entwurf.hinweis
