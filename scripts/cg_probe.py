"""Small read-only CoinGecko probe. Credentials stay in .env.local."""
import argparse
import datetime
import json
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "baglore-api-validation-2026-12-05" / "coingecko"
BASE = "https://pro-api.coingecko.com/api/v3"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_key():
    for line in (ROOT / ".env.local").read_text().splitlines():
        if line.strip().startswith("COINGECKO_API_KEY="):
            value = line.split("=", 1)[1].strip().strip("\"'")
            if value:
                return value
    raise RuntimeError("CoinGecko key is missing from .env.local")


def probe(label, path, params=None):
    if not re.fullmatch(r"[a-z0-9_-]+", label):
        raise ValueError("Invalid receipt label")
    if not path.startswith("/") or path.startswith("//") or "?" in path or "#" in path:
        raise ValueError("Use a relative API path and separate query parameters")
    key = read_key()
    params = params or {}
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={
        "x-cg-pro-api-key": key,
        "Accept": "application/json",
        "User-Agent": "Baglore-data-validation/1.0",
    })
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
            raw = response.read()
            status = response.status
    except urllib.error.HTTPError as error:
        raw = error.read()
        status = error.code
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        print(json.dumps({"label": label, "request_failed": type(error).__name__}))
        return None
    # Neither request headers nor the key are written to receipts or output.
    safe_text = raw.decode("utf-8", errors="replace").replace(key, "[REDACTED]")
    try:
        body = json.loads(safe_text)
    except json.JSONDecodeError:
        body = {"non_json_prefix": safe_text[:300]}
    receipt = {
        "observed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "method": "GET", "url": url, "http_status": status,
        "body": body,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / (label + ".json")
    target.write_text(json.dumps(receipt, indent=2) + "\n")
    data = body.get("data") if isinstance(body, dict) else None
    summary = {"label": label, "http_status": status, "receipt": str(target)}
    if isinstance(body, dict):
        summary["response_keys"] = list(body)
    if isinstance(data, list):
        summary["rows"] = len(data)
        summary["has_next_cursor"] = bool(body.get("meta", {}).get("next_cursor"))
    elif isinstance(data, dict):
        summary["attribute_keys"] = list(data.get("attributes", {}))
    if status >= 400:
        summary["error"] = body
    print(json.dumps(summary))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("path")
    parser.add_argument("--param", action="append", default=[])
    args = parser.parse_args()
    query = dict(item.split("=", 1) for item in args.param)
    probe(args.label, args.path, query)
