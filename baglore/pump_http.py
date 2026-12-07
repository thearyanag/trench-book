"""Normal curl HTTP/2 transport for Pump's accepted web-client header profile.

Credentials go through stdin, never argv. No browser, TLS impersonation package,
redirect following, or challenge solver is involved.
"""
from email.parser import BytesParser
import io
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.error import HTTPError
from urllib.parse import urlsplit

from .ingest import FetchError


def _quoted(value):
    if not isinstance(value, str) or "\r" in value or "\n" in value:
        raise ValueError("Invalid HTTP field")
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def request(url, headers, cache):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "frontend-api-v3.pump.fun":
        raise ValueError("Pump credentials cannot be forwarded to another host")
    marker = b"\nBAGLORE_HTTP_STATUS:"
    config = "url = " + _quoted(url) + "\n"
    config += "".join("header = " + _quoted(key + ": " + value) + "\n" for key, value in headers.items())
    folder = Path(cache)
    folder.mkdir(parents=True, exist_ok=True)
    fd, header_path = tempfile.mkstemp(prefix=".http2-", suffix=".headers", dir=folder)
    os.close(fd)
    try:
        result = subprocess.run(["curl", "--disable", "--http2", "--compressed", "--silent", "--show-error", "--max-time", "30",
                                 "--max-redirs", "0", "--max-filesize", "8000000", "--dump-header", header_path,
                                 "--config", "-", "--write-out", "\nBAGLORE_HTTP_STATUS:%{http_code}"],
                                input=config.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35)
        body, separator, code = result.stdout.rpartition(marker)
        raw_headers = Path(header_path).read_bytes()
        blocks = [b for b in raw_headers.split(b"\r\n\r\n") if b.startswith(b"HTTP/")]
        response_headers = BytesParser().parsebytes(blocks[-1].partition(b"\r\n")[2]) if blocks else BytesParser().parsebytes(b"")
        if result.returncode or not separator or not code.isdigit():
            raise FetchError("Pump HTTP/2 transport failed; curl with HTTP/2 and supported compression is required")
        status = int(code)
        if len(body) > 8_000_000:
            raise FetchError("Pump response exceeds the size limit")
        if status != 200:
            raise HTTPError(url, status, "Pump request was not accepted", response_headers, io.BytesIO(body))
        return body
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise FetchError("Pump HTTP/2 transport is unavailable or timed out") from None
    finally:
        Path(header_path).unlink(missing_ok=True)
