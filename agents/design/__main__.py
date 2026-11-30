"""Live run: python -m design "Steckbrief …" [--out datei.json]   (from agents/; reads ../app/.env)"""
import argparse
import os
import sys
from pathlib import Path

ENV = Path(__file__).resolve().parents[2] / "app" / ".env"


def lade_env(pfad: Path) -> None:
    """KEY=VALUE lines into os.environ, without overriding what is already set."""
    if pfad.exists():
        for zeile in pfad.read_text(encoding="utf-8").splitlines():
            if "=" in zeile and not zeile.lstrip().startswith("#"):
                k, v = zeile.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main() -> None:
    lade_env(ENV)
    from design.adviser import DesignAdviser
    from design.llm import LiteLLM

    parser = argparse.ArgumentParser()
    parser.add_argument("steckbrief")
    parser.add_argument("--out")
    args = parser.parse_args()
    ergebnis = DesignAdviser(LiteLLM()).beraten(args.steckbrief)
    json_text = ergebnis.model_dump_json(indent=1)
    if args.out:
        Path(args.out).write_text(json_text, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(ergebnis.status, "|", ergebnis.tokens, "Tokens |", ergebnis.dauer_s, "s")
    print(ergebnis.fazit)
    for b in ergebnis.befunde:
        if not b.ok:
            print(f"  [{b.stufe}] {b.schritt}: {b.regel} – {b.detail}")


if __name__ == "__main__":
    main()
