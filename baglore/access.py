"""Server-owned provider credentials. No dependency on browser/session extraction."""
from datetime import datetime, timezone
import base64
import json
import os
from pathlib import Path
import re
import tempfile

from .ingest import FetchError


class AccessRequired(FetchError):
    def __init__(self, provider, code, message, http_status=None):
        super().__init__(message)
        self.provider, self.code, self.http_status = provider, code, http_status

    def public(self):
        return {"provider": self.provider, "code": self.code, "httpStatus": self.http_status,
                "message": str(self), "action": "configure-provider-access"}


class RetryLater(FetchError):
    def __init__(self, provider, status, delay):
        super().__init__(f"{provider} requested a cooldown; resume after {delay:g} seconds")
        self.provider, self.http_status, self.retry_after = provider, status, delay

    def public(self):
        return {"provider": self.provider, "httpStatus": self.http_status, "retryAfterSeconds": self.retry_after}


def env_values(path):
    values = {}
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and re.fullmatch(r"[A-Z][A-Z0-9_]*", key.strip()):
                values[key.strip()] = value.strip().strip("\"'")
    return values


NAMES = {"pump": ["PUMP_API_KEY", "PUMP_COOKIE", "PUMP_ACCESS_TOKEN"], "fomo": ["FOMO_ACCESS_TOKEN", "FOMO_COOKIE"]}
PUMP_HEADER_NAMES = {"accept", "accept-encoding", "accept-language", "cache-control", "cookie", "pragma", "priority", "sec-ch-ua",
                     "sec-ch-ua-mobile", "sec-ch-ua-platform", "sec-fetch-dest", "sec-fetch-mode", "sec-fetch-site", "sec-fetch-user",
                     "upgrade-insecure-requests", "user-agent", "origin", "referer", "authorization"}


def pump_header_profile(env_file):
    path = Path(env_file).parent / ".cache/credentials/pump-request-headers.json"
    if not path.is_file():
        return {}, []
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("Pump header profile must be an owner-only regular file")
    profile = json.loads(path.read_text())
    headers = profile.get("headers", {})
    if (not isinstance(headers, dict) or set(headers) - PUMP_HEADER_NAMES
            or any(not isinstance(v, str) or "\r" in v or "\n" in v or len(v) > 32768 for v in headers.values())):
        raise ValueError("Invalid Pump header profile")
    order = profile.get("headerOrder", list(headers))
    if not isinstance(order, list) or len(order) > 50 or any(name not in PUMP_HEADER_NAMES for name in order):
        raise ValueError("Invalid Pump header ordering")
    return headers, order


def credentials(platform, env_file=Path(".env.local")):
    if platform not in NAMES:
        raise ValueError("Unknown credential provider")
    values = env_values(env_file)
    values.update({name: os.environ[name] for name in NAMES[platform] + [platform.upper() + "_USER_AGENT"] if name in os.environ})
    headers = {}
    if platform == "pump":
        if values.get("PUMP_API_KEY"):
            headers["Authorization"] = "Bearer " + values["PUMP_API_KEY"]
        elif values.get("PUMP_COOKIE"):
            headers["Cookie"] = values["PUMP_COOKIE"]
        elif values.get("PUMP_ACCESS_TOKEN"):
            headers["Authorization"] = "Bearer " + values["PUMP_ACCESS_TOKEN"]
    else:
        if values.get("FOMO_COOKIE"):
            headers["Cookie"] = values["FOMO_COOKIE"]
        elif values.get("FOMO_ACCESS_TOKEN"):
            headers["Authorization"] = "Bearer " + values["FOMO_ACCESS_TOKEN"]
    user_agent = values.get(platform.upper() + "_USER_AGENT")
    if user_agent and (platform == "fomo" or not values.get("PUMP_API_KEY")):
        headers["User-Agent"] = user_agent
    if platform == "pump" and not values.get("PUMP_API_KEY"):
        profile, order = pump_header_profile(env_file)
        if profile:
            merged = {**profile, **{k.lower(): v for k, v in headers.items()}}
            names = list(dict.fromkeys(order + list(merged)))
            headers = {name.title(): merged[name] for name in names if name in merged}
    if any("\r" in value or "\n" in value or len(value) > 32768 for value in headers.values()):
        raise ValueError("Invalid collector credential format")
    return headers


def provider_name(platform, headers):
    if platform == "fomo":
        return "fomo-direct"
    bearer = headers.get("Authorization", "").removeprefix("Bearer ")
    if bearer.startswith("pf_live_"):
        return "pump-official"
    return "pump-web" if headers.get("Cookie") or bearer else "pump-official"


def require_access(platform, headers, provider=None):
    provider = provider or provider_name(platform, headers)
    if provider == "pump-official":
        token = headers.get("Authorization", "").removeprefix("Bearer ")
        if "Cookie" in headers or "Origin" in headers or not re.fullmatch(r"pf_live_[A-Za-z0-9]{49}", token):
            raise AccessRequired("pump-official", "PUMP_API_KEY_REQUIRED",
                                 "Configure PUMP_COOKIE for Pump's web API or PUMP_API_KEY for https://api.pump.fun/v1; cookies and user JWTs must not be sent to the official server API")
    elif not headers.get("Authorization") and not headers.get("Cookie"):
        raise AccessRequired(provider, "SERVER_CREDENTIAL_REQUIRED",
                             f"{platform} direct ingestion needs a server credential; the Codex browser session is not available to this process")
    if provider != "pump-official" and headers.get("Authorization"):
        token = headers["Authorization"].removeprefix("Bearer ")
        # This only detects expiry; it is not signature validation or proof that Fomo accepts the token.
        try:
            payload = token.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            expiry = claims.get("exp")
        except (ValueError, IndexError, UnicodeError, TypeError):
            expiry = None
        if isinstance(expiry, (int, float)) and expiry <= datetime.now(timezone.utc).timestamp() + 15:
            raise AccessRequired(provider, "ACCESS_TOKEN_EXPIRED", f"The configured {platform} access token has expired; provision renewed access before retrying")


def save_credential(platform, kind, value, env_file, user_agent=None):
    names = {("pump", "api-key"): "PUMP_API_KEY", ("pump", "cookie"): "PUMP_COOKIE", ("pump", "access-token"): "PUMP_ACCESS_TOKEN",
             ("fomo", "access-token"): "FOMO_ACCESS_TOKEN", ("fomo", "cookie"): "FOMO_COOKIE"}
    if (platform, kind) not in names or not value or "\r" in value or "\n" in value or len(value) > 32768:
        raise ValueError("Invalid provider credential")
    if user_agent is not None and ("\r" in user_agent or "\n" in user_agent or len(user_agent) > 1024):
        raise ValueError("Invalid session user agent")
    if kind == "api-key":
        require_access("pump", {"Authorization": "Bearer " + value})
    path = Path(env_file)
    if path.is_symlink():
        raise ValueError("Credential file cannot be a symlink")
    name = names[(platform, kind)]
    if os.environ.get('BAGLORE_SECRET_ENV') == '1':
        # Cloudflare owns static bootstrap secrets. Fomo's separate rotating jar
        # has already been persisted; its current data cookie stays in memory.
        for old in NAMES[platform] + [platform.upper() + '_USER_AGENT']:
            os.environ.pop(old, None)
        os.environ[name] = value
        if user_agent:
            os.environ[platform.upper() + '_USER_AGENT'] = user_agent
        return name
    lines = path.read_text().splitlines() if path.exists() else []
    # One selected credential mode per platform; an old token cannot override a new cookie.
    agent_name = platform.upper() + "_USER_AGENT"
    lines = [line for line in lines if line.partition("=")[0].strip() not in NAMES[platform] + [agent_name]]
    lines.append(name + "=" + value)
    if user_agent:
        lines.append(agent_name + "=" + user_agent)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".provider-access-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write("\n".join(lines) + "\n")
        from .storage import persist_file
        persist_file(path, Path(temporary).read_bytes())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return name
