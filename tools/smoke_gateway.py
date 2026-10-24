"""End-to-end check through the gateway exactly as an agent calls it: Cognito token, MCP tools/list, tools/call.

    python tools/smoke_gateway.py

Reads `.env.gateway` (written by create_gateway.py).
"""
import base64
import json
import urllib.parse
import urllib.request

from deploy import REPO_ROOT

REFERENCE_ROI = {"stunden_pro_woche": 20, "zeitersparnis": 0.4, "stundensatz": 80,
                 "wochen": 46, "einmalkosten": 15000, "laufende_kosten": 3000}
EXPECTED_ROI = {"ersparnis_jahr": 29440, "netto_jahr": 26440, "amortisation_monate": 6.8, "roi_3j": 4.288}


def main() -> None:
    settings = read_settings()
    token = access_token(settings)
    tools = mcp(settings["PYTHIA_GATEWAY_URL"], token, "tools/list", {})["tools"]
    names = sorted(tool["name"] for tool in tools)
    print("tools:", names)
    assert len(names) == 4, f"expected 4 tools, got {names}"

    roi_tool = next(name for name in names if name.endswith("___roi_calc"))
    answer = mcp(settings["PYTHIA_GATEWAY_URL"], token, "tools/call", {"name": roi_tool, "arguments": REFERENCE_ROI})
    roi = json.loads(answer["content"][0]["text"])
    print("roi_calc:", roi)
    assert roi == EXPECTED_ROI, f"roi_calc through the gateway differs from the sheet: {roi}"
    print("OK")


def read_settings() -> dict:
    lines = (REPO_ROOT / ".env.gateway").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line)


def access_token(settings: dict) -> str:
    """OAuth client-credentials grant against the Cognito pool the gateway trusts."""
    credentials = f"{settings['PYTHIA_GATEWAY_CLIENT_ID']}:{settings['PYTHIA_GATEWAY_CLIENT_SECRET']}"
    request = urllib.request.Request(
        settings["PYTHIA_GATEWAY_TOKEN_URL"],
        data=urllib.parse.urlencode({"grant_type": "client_credentials",
                                     "scope": settings["PYTHIA_GATEWAY_SCOPE"]}).encode(),
        headers={"Authorization": "Basic " + base64.b64encode(credentials.encode()).decode(),
                 "Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["access_token"]


def mcp(url: str, token: str, method: str, params: dict) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(url, data=body, headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    })
    with urllib.request.urlopen(request, timeout=60) as response:
        reply = json.load(response)
    if "error" in reply:
        raise RuntimeError(f"MCP {method} failed: {reply['error']}")
    return reply["result"]


if __name__ == "__main__":
    main()
