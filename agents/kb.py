"""Knowledge Base search (T5): Jessey's pythia-kb with the six KI-4-KMU documents.

Returns short passages with document and page so the agent can cite real sources.
Page numbers in the KB metadata are 0-based (Jessey, log J3), so 1 is added.
The Praxisleitfaden repeats many passages of the other PDFs; duplicates are merged.
"""
import json
import os
import re

import boto3
from strands import tool

_client = None


def _kb():
    global _client
    if _client is None:
        _client = boto3.client("bedrock-agent-runtime",
                               region_name=os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-1")))
    return _client


def _dokument(uri: str) -> str:
    name = uri.rsplit("/", 1)[-1].removesuffix(".pdf")
    name = name.removeprefix("FHNW-KI-KMU-Methodik-").replace("-", " ").replace("_", " ")
    return re.sub(r"\s+", " ", name).strip()


def kb_search_logic(frage: str, anzahl: int = 6) -> list[dict]:
    antwort = _kb().retrieve(
        knowledgeBaseId=os.environ["KNOWLEDGE_BASE_ID"],
        retrievalQuery={"text": frage},
        retrievalConfiguration={"vectorSearchConfiguration": {"numberOfResults": anzahl}})
    treffer, gesehen = [], set()
    for r in antwort.get("retrievalResults", []):
        text = re.sub(r"\s+", " ", r["content"]["text"]).strip()
        schluessel = text[:120].lower()
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        seite = (r.get("metadata") or {}).get("x-amz-bedrock-kb-document-page-number")
        treffer.append({
            "dokument": _dokument(r.get("location", {}).get("s3Location", {}).get("uri", "unbekannt")),
            "seite": str(int(seite) + 1) if seite is not None else "unbekannt",
            "text": text[:500],
        })
    return treffer


@tool
def kb_search(frage: str) -> str:
    """Sucht in den Dokumenten der KI-4-KMU-Methode (Methodenkatalog, Praxisleitfaden, Canvas, Fachartikel).

    Args:
        frage: Kurze Suchanfrage auf Deutsch, z. B. 'Kriterien Bewertung Auswirkung Machbarkeit 1.1.6'.
    """
    return json.dumps(kb_search_logic(frage), ensure_ascii=False)
