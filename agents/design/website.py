"""Steckbrief draft from the SME's website: homepage plus up to 6 pages about the company, products and jobs.

A website shows the outside view (industry, offer, size, locations, customers). Pain points and internal processes
are rarely on it, so the draft lists them as «noch zu ergänzen». Every statement carries a quote that the code finds
verbatim on the page it names; anything else is dropped, as in the Prozessebene.

Safety (trust boundary, the URL comes from a user): only http(s); every host the request touches, including
redirect targets, must resolve to public addresses (no localhost, private nets or 169.254.169.254 on EC2);
robots.txt is respected; 10 s and 2 MB per page.
"""
import ipaddress
import re
import socket
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from typing import Literal

from pydantic import BaseModel, Field

from design.pruefung import zitat_belegt

AGENT = "PythiaSteckbrief/0.1 (KMU-Beratung FHNW KI-4-KMU)"
MAX_SEITEN = 6
MAX_BYTES = 2_000_000
MAX_ZEICHEN = 12_000  # per page into the model; company pages say what matters near the top
TIMEOUT_S = 10
STICHWORTE = ("ueber", "uber", "über", "about", "unternehmen", "firma", "portrait", "porträt", "wir", "team",
              "geschichte", "produkt", "leistung", "dienstleistung", "angebot", "service", "loesung", "lösung",
              "kompetenz", "jobs", "karriere", "stellen", "career")
WEG = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"}

Feld = Literal["Firma", "Branche", "Angebot", "Grösse", "Standorte", "Kundschaft", "Engpass", "KI heute"]


class UnsichereAdresse(ValueError):
    pass


def pruefe_adresse(url: str) -> str:
    """Returns the URL when it is http(s) and its host resolves only to public IPs, else raises."""
    teile = urllib.parse.urlsplit(url.strip())
    if teile.scheme not in ("http", "https") or not teile.hostname:
        raise UnsichereAdresse(f"nur http(s)-Adressen: {url!r}")
    try:
        adressen = {info[4][0] for info in socket.getaddrinfo(teile.hostname, teile.port or 443)}
    except socket.gaierror as fehler:
        raise UnsichereAdresse(f"Host nicht gefunden: {teile.hostname}") from fehler
    for adresse in adressen:
        ip = ipaddress.ip_address(adresse.split("%")[0])
        if not ip.is_global:
            raise UnsichereAdresse(f"{teile.hostname} zeigt auf eine interne Adresse ({ip})")
    return url.strip()


class _SichereWeiterleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        pruefe_adresse(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SichereWeiterleitung)


def holen(url: str) -> str:
    anfrage = urllib.request.Request(pruefe_adresse(url), headers={"User-Agent": AGENT})
    with _OPENER.open(anfrage, timeout=TIMEOUT_S) as antwort:
        if "html" not in antwort.headers.get("Content-Type", "text/html"):
            return ""
        roh = antwort.read(MAX_BYTES + 1)[:MAX_BYTES]
        return roh.decode(antwort.headers.get_content_charset() or "utf-8", errors="replace")


class _Seite(HTMLParser):
    """Visible text and links of one page; script, style, navigation and footer are left out."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.links, self._weg, self._link = [], [], 0, None

    def handle_starttag(self, tag, attrs):
        if tag in WEG:
            self._weg += 1
        elif tag == "a":
            self._link = [dict(attrs).get("href") or "", ""]

    def handle_endtag(self, tag):
        if tag in WEG and self._weg:
            self._weg -= 1
        elif tag == "a" and self._link:
            self.links.append(tuple(self._link))
            self._link = None
        elif tag in ("p", "li", "h1", "h2", "h3", "h4", "div", "br", "tr"):
            self.text.append("\n")

    def handle_data(self, data):
        if self._link is not None:
            self._link[1] += data
        if not self._weg:
            self.text.append(data)


def zerlegen(html: str) -> tuple[str, list[tuple[str, str]]]:
    p = _Seite()
    p.feed(html)
    zeilen = (" ".join(z.split()) for z in "".join(p.text).splitlines())
    return "\n".join(z for z in zeilen if z), p.links


def unterseiten(start: str, links: list[tuple[str, str]]) -> list[str]:
    """Same-site links whose path or text sounds like company, offer, team or jobs; at most MAX_SEITEN."""
    host = urllib.parse.urlsplit(start).hostname.removeprefix("www.")
    gefunden = []
    for href, text in links:
        ziel = urllib.parse.urljoin(start, href).split("#")[0].split("?")[0]  # filter variants = same page
        teile = urllib.parse.urlsplit(ziel)
        if teile.scheme not in ("http", "https") or (teile.hostname or "").removeprefix("www.") != host:
            continue
        if re.search(r"\.(pdf|jpe?g|png|zip|docx?)$", teile.path, re.I) or ziel.rstrip("/") == start.rstrip("/"):
            continue
        if any(s in f"{teile.path} {text}".casefold() for s in STICHWORTE) and ziel not in gefunden:
            gefunden.append(ziel)
    return gefunden[:MAX_SEITEN]


class Angabe(BaseModel):
    feld: Feld
    aussage: str = Field(description="Was die Website sagt, ein Satz")
    zitat: str = Field(description="Zusammenhängendes Stück der Seite, Zeichen für Zeichen kopiert, 3–15 Wörter")
    url: str = Field(description="Die Seite, auf der das Zitat steht, exakt wie angegeben")


class WebsiteAngaben(BaseModel):
    angaben: list[Angabe]


class WebsiteSteckbrief(BaseModel):
    url: str
    seiten: list[str]
    angaben: list[Angabe]
    verworfen: list[Angabe] = Field(default_factory=list)
    hinweis: str = ""

    @property
    def text(self) -> str:
        """The draft as the Steckbrief text the adviser reads; the SME adds pain points and processes."""
        zeilen = [f"{a.feld}: {a.aussage} (Website: «{a.zitat}»)" for a in self.angaben]
        zeilen.append("Noch zu ergänzen: wo es heute hakt (Pain Points), welche Abläufe viel Zeit oder Wissen "
                      "brauchen, welche Daten und Systeme es gibt.")
        return "\n".join(zeilen)


SYSTEM = (
    "Du liest die Website eines Schweizer KMU und hältst fest, was sie über das Unternehmen sagt, für den Steckbrief "
    "einer KI-Beratung. Nur was auf den Seiten steht, nichts dazu erfinden, keine Werbefloskeln übernehmen. Felder: "
    "Firma, Branche, Angebot (Produkte und Dienstleistungen), Grösse (Mitarbeitende), Standorte, Kundschaft, "
    "Engpass (z. B. offene Stellen, die auf fehlende Fachkräfte deuten), KI heute. Zu jedem Feld höchstens 3 Angaben. "
    "Das Zitat kopierst du Zeichen für Zeichen von der genannten Seite. Antworte nur mit JSON.")


class Firmenwebsite:
    def __init__(self, url: str, holen_fn=holen):
        if not re.match(r"https?://", url.strip()):
            url = "https://" + url.strip()
        self.url = pruefe_adresse(url)
        self._holen = holen_fn

    def lesen(self) -> dict[str, str]:
        """Text by page URL: homepage first, then the sub-pages robots.txt allows."""
        text, links = zerlegen(self._holen(self.url))
        seiten = {self.url: text[:MAX_ZEICHEN]}
        robots = self._robots()
        for ziel in unterseiten(self.url, links):
            if robots and not robots.can_fetch(AGENT, ziel):
                continue
            try:
                seiten[ziel] = zerlegen(self._holen(ziel))[0][:MAX_ZEICHEN]
            except Exception:  # noqa: BLE001 - one broken sub-page must not stop the draft
                continue
        return {u: t for u, t in seiten.items() if t.strip()}

    def _robots(self) -> urllib.robotparser.RobotFileParser | None:
        teile = urllib.parse.urlsplit(self.url)
        try:
            inhalt = self._holen(f"{teile.scheme}://{teile.netloc}/robots.txt")
        except Exception:  # noqa: BLE001 - no robots.txt: everything allowed
            return None
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(inhalt.splitlines())
        return rp

    def steckbrief(self, llm) -> WebsiteSteckbrief:
        seiten = self.lesen()
        if sum(len(t) for t in seiten.values()) < 200:
            return WebsiteSteckbrief(url=self.url, seiten=list(seiten), angaben=[],
                                     hinweis="Die Website liefert kaum Text (vermutlich nur mit JavaScript lesbar). "
                                             "Bitte den Steckbrief von Hand schreiben.")
        aufgabe = "\n\n".join(f"## Seite {u}\n{t}" for u, t in seiten.items())
        angaben = llm.strukturiert(SYSTEM, aufgabe, WebsiteAngaben).daten.angaben
        echt = [a for a in angaben if a.url in seiten and zitat_belegt(a.zitat, seiten[a.url])]
        return WebsiteSteckbrief(url=self.url, seiten=list(seiten), angaben=echt,
                                 verworfen=[a for a in angaben if a not in echt])
