"""Quote check: a pain point counts only when its quote stands verbatim in the SME's description.

The model tends to quote its own summary instead of the description (eval of the design adviser, 30.11.2026);
an unchecked quote would let it invent problems the SME never named.
"""
import re
import unicodedata


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("ß", "ss")
    text = re.sub(r"[«»„“”\"'‚‘’]", "", text)
    return " ".join(text.split()).strip(" .,:;")


def zitat_belegt(zitat: str, beschreibung: str) -> bool:
    """True when the quote is non-trivial and appears verbatim (ignoring case, quote marks and spacing)."""
    z = _norm(zitat)
    return len(z) >= 8 and z in _norm(beschreibung)
