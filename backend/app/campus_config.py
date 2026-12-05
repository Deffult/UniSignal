"""Load and validate a real campus definition from JSON (stdlib only).

Coordinates are metres on a flat plan (origin top-left) so any campus map image can be traced without GPS data.
Schema: see config/campus.example.json and docs/DEPLOYMENT.md."""
import json
import math
import re
from dataclasses import dataclass

CODE = re.compile(r"^[A-Za-z0-9]{1,8}$")
SERVICE = re.compile(r"^[a-z_]{2,20}$")
MAX_BUILDINGS = 200


class CampusConfigError(ValueError):
    pass


def _finite(v) -> float:
    """float() that also rejects NaN/Infinity (json.load accepts them, and every comparison with NaN is False)."""
    f = float(v)
    if not math.isfinite(f):
        raise ValueError("not finite")
    return f


@dataclass(frozen=True)
class CampusDef:
    name: str
    description: str
    fictional: bool
    width: float
    height: float
    buildings: list  # list of dicts: code, name, x, y, w, h, services


def parse(raw: dict) -> CampusDef:
    errs: list[str] = []
    if not isinstance(raw, dict):
        raise CampusConfigError("campus file must contain a JSON object")
    name = str(raw.get("name", "")).strip()
    if not name or len(name) > 120:
        errs.append("name is required (max 120 chars)")
    m = raw.get("map") or {}
    try:
        width, height = _finite(m.get("width", 1000)), _finite(m.get("height", 700))
    except (TypeError, ValueError):
        width = height = 0
    if not (50 <= width <= 100000 and 50 <= height <= 100000):
        errs.append("map.width and map.height must be between 50 and 100000 metres")
    blds = raw.get("buildings")
    if not isinstance(blds, list) or not blds:
        errs.append("buildings must be a non-empty list")
        blds = []
    if len(blds) > MAX_BUILDINGS:
        errs.append(f"at most {MAX_BUILDINGS} buildings")
    seen, out = set(), []
    for i, b in enumerate(blds[:MAX_BUILDINGS]):
        tag = f"buildings[{i}]"
        if not isinstance(b, dict):
            errs.append(f"{tag} must be an object")
            continue
        code, bname = str(b.get("code", "")), str(b.get("name", "")).strip()
        if not CODE.match(code):
            errs.append(f"{tag}.code must be 1-8 letters/digits")
        elif code.upper() in seen:
            errs.append(f"{tag}.code {code!r} is duplicated")
        seen.add(code.upper())
        if not bname or len(bname) > 120:
            errs.append(f"{tag}.name is required (max 120 chars)")
        try:
            x, y, w, h = (_finite(b[k]) for k in ("x", "y", "w", "h"))
        except (KeyError, TypeError, ValueError):
            errs.append(f"{tag} needs numeric x, y, w, h")
            continue
        if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
            errs.append(f"{tag} ({code}) must lie inside the {width:g} x {height:g} map")
        svc = b.get("services", [])
        if not isinstance(svc, list) or not all(isinstance(s, str) and SERVICE.match(s) for s in svc):
            errs.append(f"{tag}.services must be a list of lowercase keys such as wifi, printer, study")
            svc = []
        out.append({"code": code, "name": bname, "x": x, "y": y, "w": w, "h": h, "services": sorted(set(svc))})
    fictional = raw.get("fictional", False)
    if not isinstance(fictional, bool):  # bool("false") is True, so a quoted value would silently keep the demo banner
        errs.append('"fictional" must be true or false (without quotes)')
        fictional = False
    if errs:
        raise CampusConfigError("Invalid campus config: " + "; ".join(errs))
    return CampusDef(name=name, description=str(raw.get("description", ""))[:1000], fictional=fictional,
                     width=width, height=height, buildings=out)


def load(path: str) -> CampusDef:
    try:
        with open(path, encoding="utf-8") as f:
            return parse(json.load(f))
    except OSError as e:
        raise CampusConfigError(f"Cannot read campus config {path!r}: {e.strerror}") from e
    except json.JSONDecodeError as e:
        raise CampusConfigError(f"Campus config {path!r} is not valid JSON: {e.msg} (line {e.lineno})") from e
