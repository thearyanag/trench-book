"""Cache source-backed raster token logos for offline card display and PNG exports."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baglore.__main__ import key_from_file
from baglore.ingest import CoinGecko
from baglore.artwork import cache_one as cache_artwork, raster_type
from baglore.ui import EXAMPLES, PERSONAL, ROOT, get_wrap, load

DEST = ROOT / "web/assets/tokens"
ALLOWED = {"assets.geckoterminal.com", "coin-images.coingecko.com", "assets.coingecko.com", "metadata.mobula.io"}


def collect_tokens(value, found):
    if isinstance(value, list):
        for item in value:
            collect_tokens(item, found)
    elif isinstance(value, dict):
        if value.get("asset") and value.get("label"):
            found.add(value["asset"])
        for item in value.values():
            if isinstance(item, (dict, list)):
                collect_tokens(item, found)


def cache_one(item, destination=DEST, allowed_hosts=ALLOWED):
    return cache_artwork(item, destination, allowed_hosts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-requests", type=int, default=4)
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    path = DEST / "manifest.json"
    manifest = load(path) if path.exists() else {}
    assets, metadata = set(), {}
    for slug, (_, report_path, _) in EXAMPLES.items():
        report = load(report_path)
        supplement = report_path.parent / "ui-metadata.json"
        if supplement.exists():
            for asset, info in load(supplement).items():
                metadata.setdefault(asset, {}).update(info)
        for asset, info in report.get("metadata", {}).items():
            metadata.setdefault(asset, {}).update({k: v for k, v in info.items() if v is not None})
        collect_tokens(get_wrap(slug)["cards"], assets)
    sources = {asset: info["image_url"] for asset, info in metadata.items() if info.get("image_url")}
    profiles = load(PERSONAL / "profiles.json")
    thesis = profiles["fomo"]["thesis"]
    if thesis.get("imageUrl"):
        sources["solana:" + thesis["mint"]] = thesis["imageUrl"]
    missing = sorted(asset for asset in assets if asset not in sources and asset not in manifest)
    client = CoinGecko(key_from_file(ROOT / ".env.local"), ROOT / ".cache/coingecko", args.max_requests)
    networks = {}
    for asset in missing:
        network, address = asset.split(":", 1)
        networks.setdefault(network, []).append(address)
    for network, addresses in networks.items():
        for offset in range(0, len(addresses), 30):
            data = client.get(f"/onchain/networks/{network}/tokens/multi/" + quote(",".join(addresses[offset:offset+30]), safe=","))
            for token in data.get("data", []):
                info = token["attributes"]
                if info.get("image_url"):
                    sources[network + ":" + info["address"]] = info["image_url"]
    pending = {asset: sources[asset] for asset in sorted(assets) if asset in sources
               and not (asset in manifest and (DEST / manifest[asset]["file"]).is_file())}
    errors = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for asset, info, error in pool.map(cache_one, pending.items()):
            if info:
                manifest[asset] = info
            else:
                errors.append({"asset": asset, "reason": error})
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"tokens": len(assets), "cached": sum(asset in manifest for asset in assets),
                      "newFiles": len(pending) - len(errors), "metadataRequests": client.requests,
                      "withoutLogo": sorted(assets - manifest.keys()), "errors": errors}, indent=2))


if __name__ == "__main__":
    main()
