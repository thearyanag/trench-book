"""Bind cached card images by token identity or platform user ID."""
from pathlib import Path
from functools import wraps
import hashlib
import json
import urllib.request
from urllib.parse import urlsplit

from .ingest import NoRedirect
from .concurrency import path_lock

TOKEN_HOSTS = {"assets.geckoterminal.com", "coin-images.coingecko.com", "assets.coingecko.com", "metadata.mobula.io"}


def artwork_lock(web):
    return path_lock(Path(web)/'assets')


def serialized_artwork(function):
    @wraps(function)
    def run(*args,**kwargs):
        web=kwargs['web'] if 'web' in kwargs else args[2]
        with artwork_lock(web):return function(*args,**kwargs)
    return run


def raster_type(body):
    if body.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if body.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
        return ".webp"
    if body[:6] in [b"GIF87a", b"GIF89a"]:
        return ".gif"
    raise ValueError("Not a supported raster image")


def cache_one(item, destination, allowed_hosts=TOKEN_HOSTS):
    asset, url = item
    try:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.hostname not in allowed_hosts:
            raise ValueError("Unrecognized image source")
        request = urllib.request.Request(url, headers={"User-Agent": "Baglore-token-artwork/1.0", "Accept": "image/*"})
        with urllib.request.build_opener(NoRedirect).open(request, timeout=20) as response:
            body = response.read(2_000_001)
        if len(body) > 2_000_000:
            raise ValueError("Image exceeds the export asset limit")
        extension = raster_type(body)
        digest = hashlib.sha256(body).hexdigest()
        filename = hashlib.sha256(asset.encode()).hexdigest()[:16] + "-" + digest[:12] + extension
        Path(destination).mkdir(parents=True, exist_ok=True)
        (Path(destination) / filename).write_bytes(body)
        from .storage import persist_file
        persist_file(Path(destination) / filename)
        return asset, {"file": filename, "source_url": url, "sha256": digest, "bytes": len(body)}, None
    except Exception as error:
        return asset, None, type(error).__name__ + ": " + str(error)


@serialized_artwork
def cache_fomo_artwork(source, model, web):
    """Only source-backed artwork for tokens/people actually selected in the wrap."""
    from .fomo_wrap import token
    from .social import atomic_json
    from concurrent.futures import ThreadPoolExecutor
    needed = set()
    def visit(node):
        if isinstance(node, dict):
            if node.get("asset") and node.get("label"):
                needed.add(node["asset"])
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)
    visit(model["cards"])
    sources = {}
    for row in source["closedPositions"] + source.get("activePositions", []) + list(source["details"].values()):
        info = token(row["trade"])
        url = row["trade"].get("tokenMetadata", {}).get("imageLargeUrl")
        if info and url and info["asset"] in needed:
            sources[info["asset"]] = url
    people = {source["profile"]["id"]}
    for card in model["cards"]:
        people.update(p["id"] for p in card["values"].get("profiles", []))
    portraits = {"fomo:" + p["id"]: p["profilePictureLink"] for p in
                 [source["profile"]] + source["graph"].get("followers", []) + source["graph"].get("following", [])
                 if p["id"] in people and p.get("profilePictureLink")}
    summary = {}
    for kind, urls, hosts in [("tokens", sources, TOKEN_HOSTS), ("profiles", portraits, {"prod-fomo-profile-pics.s3.amazonaws.com"})]:
        folder = Path(web) / "assets" / kind
        manifest_path = folder / "manifest.json"
        manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
        pending = [(key, url) for key, url in urls.items() if not cached_image_url(manifest.get(key, {}), folder, "/assets/" + kind + "/")]
        errors = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            for key, record, error in pool.map(lambda item: cache_one(item, folder, hosts), pending):
                if record:
                    manifest[key] = record
                else:
                    errors.append({"asset": key, "error": error})
        atomic_json(manifest_path, manifest)
        summary[kind] = {"needed": len(urls), "cached": sum(key in manifest for key in urls), "errors": errors}
    return summary


def cached_image_url(record, asset_dir, prefix):
    filename = record.get("file")
    if (filename and Path(filename).name == filename and not filename.startswith(".")
            and Path(filename).suffix in [".png", ".jpg", ".webp", ".gif"]
            and (asset_dir / filename).is_file()):
        return prefix + filename
    return None


def bind_token_logos(model, manifest, asset_dir):
    def visit(node):
        if isinstance(node, list):
            for item in node:
                visit(item)
        elif isinstance(node, dict):
            if node.get("asset") and node.get("label"):
                url = cached_image_url(manifest.get(node["asset"], {}), asset_dir, "/assets/tokens/")
                if url:
                    node["logoUrl"] = url
            for item in list(node.values()):
                if isinstance(item, (dict, list)):
                    visit(item)
    visit(model["cards"])
    return model


def bind_profile_pictures(model, manifest, asset_dir):
    own_id = model.get("profile", {}).get("id")
    if own_id:
        prefix=model.get('profile',{}).get('platform','fomo')
        url = cached_image_url(manifest.get(prefix+":" + own_id, {}), asset_dir, "/assets/profiles/")
        if url:
            model["profile"]["avatarUrl"] = url
    for card in model["cards"]:
        if card.get("platform") != "Fomo":
            continue
        for person in card.get("values", {}).get("profiles", []):
            url = cached_image_url(manifest.get("fomo:" + person["id"], {}), asset_dir, "/assets/profiles/")
            if url:
                person["avatarUrl"] = url
    return model


@serialized_artwork
def cache_wallet_artwork(dataset, model, web, pump=None):
    """Cache source-backed wallet/call token images and the selected Pump portrait."""
    from .social import atomic_json
    needed=set()
    def visit(node):
        if isinstance(node,dict):
            if node.get('asset') and node.get('label'):needed.add(node['asset'])
            for value in node.values():visit(value)
        elif isinstance(node,list):
            for value in node:visit(value)
    visit(model['cards'])
    urls={key:m['image_url'] for key,m in dataset.get('metadata',{}).items() if key in needed and m.get('image_url')}
    summary={}
    portrait=(pump or {}).get('profile',{}).get('profile_image')
    portraits={'pump:'+pump['profileId']:portrait} if portrait else {}
    for kind,items,hosts in [('tokens',urls,TOKEN_HOSTS),('profiles',portraits,{'socialimages.pump.fun'})]:
        folder=Path(web)/'assets'/kind;path=folder/'manifest.json'
        manifest=json.loads(path.read_text()) if path.exists() else {};errors=[]
        for key,url in items.items():
            if cached_image_url(manifest.get(key,{}),folder,'/assets/'+kind+'/'):continue
            _,record,error=cache_one((key,url),folder,hosts)
            if record:manifest[key]=record
            else:errors.append({'asset':key,'error':error})
        atomic_json(path,manifest)
        summary[kind]={'needed':len(items),'cached':sum(key in manifest for key in items),'errors':errors}
    return summary
