from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, getcontext

getcontext().prec = 50
ZERO = Decimal(0)
SOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
DEFAULT_QUOTES = {"solana:" + SOL, "solana:" + USDC}


def dec(value):
    if value is None or isinstance(value, bool):
        raise ValueError("Missing or invalid decimal")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal") from exc
    if not result.is_finite():
        raise ValueError("Nonfinite amount")
    return result


def stamp(value):
    if isinstance(value, (int, float)):
        return int(value / 1000 if value > 1e12 else value)
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("Timestamp needs an explicit timezone")
    return int(d.timestamp())


def iso(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat().replace("+00:00", "Z")


def asset(network, address):
    # Base58 Solana addresses are case-sensitive; hexadecimal EVM addresses are not.
    if network == "solana" and address == "11111111111111111111111111111111":
        address = SOL  # CG's native-SOL sentinel; accounting groups SOL and WSOL.
    return network + ":" + (address.lower() if address.startswith("0x") else address)


def json_safe(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(v) for v in value]
    return value


def evidence(event):
    return {"id": event["id"], "at": iso(event["time"]), "network": event["network"],
            "transaction": event["tx"], "source_ids": event["source_ids"]}
