"""Cache verified public profile photos for social cards and self-contained exports."""
import json

from cache_token_logos import cache_one
from baglore.ui import PERSONAL, WEB, load


def main():
    destination = WEB / "assets/profiles"
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "manifest.json"
    manifest = load(path) if path.exists() else {}
    sources = load(PERSONAL / "profile-pictures.json")
    errors = []
    for identity, source in sources.items():
        if identity in manifest and (destination / manifest[identity]["file"]).is_file():
            continue
        _, entry, error = cache_one((identity, source["imageUrl"]), destination=destination,
                                    allowed_hosts={"prod-fomo-profile-pics.s3.amazonaws.com"})
        if entry:
            manifest[identity] = {**entry, "profileUrl": source["profileUrl"], "observedOn": source["observedOn"]}
        else:
            errors.append({"identity": identity, "reason": error})
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"profiles": len(sources), "cached": len(manifest), "errors": errors}, indent=2))


if __name__ == "__main__":
    main()
