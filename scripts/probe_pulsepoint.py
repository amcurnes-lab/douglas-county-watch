#!/usr/bin/env python3
"""Conservative connectivity probe for the public PulsePoint webapp endpoint.

This does not bypass access controls or attempt to decrypt undocumented payloads.
It records whether a runner receives a usable HTTP response and its shape.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import urllib.error
import urllib.request

URL = "https://api.pulsepoint.org/v1/webapp?resource=incidents&agencyid=EMS1306"
OUT = Path("incidents.json")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def main():
    previous = {}
    if OUT.exists():
        try:
            previous = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            previous = {}

    request = urllib.request.Request(URL, headers={
        "User-Agent": "DouglasCountyWatch/1.0 (personal dashboard connectivity check)",
        "Accept": "application/json, text/plain, */*",
    })
    error = None
    diagnostic = {}
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = response.read()
            diagnostic = {"httpStatus": response.status,
                          "contentType": response.headers.get("Content-Type"),
                          "bytes": len(body)}
            if not body:
                error = f"PulsePoint returned HTTP {response.status} with an empty body."
            else:
                try:
                    payload = json.loads(body.decode("utf-8"))
                    diagnostic["responseKeys"] = sorted(payload.keys()) if isinstance(payload, dict) else ["json-array"]
                    if isinstance(payload, dict) and {"ct", "iv", "s"}.issubset(payload.keys()):
                        error = "Runner reached PulsePoint, but the response is encrypted. No documented decryption/access method is configured; no incident data will be displayed as live."
                    else:
                        error = "Runner reached PulsePoint, but the response format is not mapped to verified incident records."
                except Exception:
                    error = "PulsePoint returned a non-JSON response; no incident data was accepted."
    except urllib.error.HTTPError as exc:
        error = f"PulsePoint returned HTTP {exc.code}."
        diagnostic = {"httpStatus": exc.code}
    except Exception as exc:
        error = f"Connection failed: {type(exc).__name__}: {exc}"

    # Preserve any prior successful snapshot; this probe never fabricates incidents.
    old_incidents = previous.get("incidents", []) if isinstance(previous.get("incidents"), list) else []
    last_success = previous.get("lastSuccessAt")
    state = "stale" if old_incidents and last_success else "offline"
    result = {
        "status": state,
        "lastSuccessAt": last_success,
        "checkedAt": now(),
        "error": error or "No verified incident records were returned.",
        "diagnostic": diagnostic,
        "incidents": old_incidents,
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
