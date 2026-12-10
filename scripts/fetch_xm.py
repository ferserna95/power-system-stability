"""Download hourly generation by technology for Colombia's grid (SIN) from XM's public API.

    python scripts/fetch_xm.py --start 2024-01-01 --end 2026-11-30

For every hour it keeps, per technology:

* ``p_<tech>``: generation, MW (hourly energy in MWh = average MW)
* ``cap_<tech>``: net effective capacity of the plants that generated in that hour, MW

plus the system demand. Plant-level data is aggregated on the fly, so the output
(``data/xm_hourly_by_technology.csv``) is small enough to version. API docs:
https://github.com/EquipoAnaliticaXM/API_XM
"""

from __future__ import annotations

import argparse
import json
import ssl
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

API = "https://servapibi.xm.com.co"
MAX_DAYS = 30
OUT = Path(__file__).resolve().parents[1] / "data" / "xm_hourly_by_technology.csv"

TECH = {
    "HIDRAULICA": "hydro",
    "TERMICA": "thermal",
    "COGENERADOR": "cogeneration",
    "SOLAR": "solar",
    "EOLICA": "wind",
}


def _ssl_context() -> ssl.SSLContext:
    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        return ssl.create_default_context()


CTX = _ssl_context()


def post(endpoint: str, body: dict, attempts: int = 5) -> list[dict]:
    data = json.dumps(body).encode()
    for k in range(attempts):
        req = urllib.request.Request(
            f"{API}/{endpoint}", data=data, method="POST",
            headers={"Content-Type": "application/json", "User-Agent": "gridstab/0.1"},
        )
        try:
            with urllib.request.urlopen(req, timeout=180, context=CTX) as r:
                return json.load(r).get("Items") or []
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            if k == attempts - 1:
                raise RuntimeError(f"XM API failed for {body}: {exc}") from exc
            time.sleep(2 ** (k + 1))
    return []


def chunks(start: date, end: date):
    cur = start
    while cur <= end:
        stop = min(cur + timedelta(days=MAX_DAYS - 1), end)
        yield cur, stop
        cur = stop + timedelta(days=1)


def body(metric: str, entity: str, a: date, b: date) -> dict:
    return {"MetricId": metric, "Entity": entity, "StartDate": a.isoformat(), "EndDate": b.isoformat()}


def resource_types() -> dict[str, str]:
    today = date.today().isoformat()
    items = post("lists", {"MetricId": "ListadoRecursos", "Entity": "Sistema",
                           "StartDate": today, "EndDate": today})
    return {
        e["Values"]["Code"].strip().upper(): TECH.get(e["Values"]["Type"].strip().upper(), "other")
        for it in items for e in it["ListEntities"]
    }


def hourly_rows(items: list[dict]):
    """Yield (timestamp, code, MW) from an hourly response (values in kWh per hour)."""
    for it in items:
        day = datetime.fromisoformat(it["Date"])
        for e in it["HourlyEntities"]:
            v = e["Values"]
            code = (v.get("code") or "").strip().upper()
            for h in range(1, 25):
                raw = v.get(f"Hour{h:02d}")
                if raw not in (None, ""):
                    yield day + timedelta(hours=h - 1), code, float(raw) / 1000.0


def process_chunk(a: date, b: date, types: dict[str, str]) -> pd.DataFrame:
    gen = post("hourly", body("Gene", "Recurso", a, b))
    cap = post("daily", body("CapEfecNeta", "Recurso", a, b))
    dem = post("hourly", body("DemaReal", "Sistema", a, b))

    capacity = {}
    for it in cap:
        d = it["Date"][:10]
        for e in it["DailyEntities"]:
            capacity[(d, e["Code"].strip().upper())] = float(e["Value"]) / 1000.0  # kW -> MW

    acc: dict = defaultdict(lambda: defaultdict(float))
    for ts, code, mw in hourly_rows(gen):
        tech = types.get(code, "unclassified")
        row = acc[ts]
        row[f"p_{tech}"] += mw
        if mw > 0:
            cap_mw = capacity.get((ts.date().isoformat(), code))
            if cap_mw is None or cap_mw < mw:
                # no published capacity: fall back to the plant's own output
                row[f"capfill_{tech}"] += mw - (cap_mw or 0.0)
                cap_mw = mw
            row[f"cap_{tech}"] += cap_mw
            row[f"n_{tech}"] += 1
    for ts, _, mw in hourly_rows(dem):
        acc[ts]["demand"] += mw

    df = pd.DataFrame.from_dict(acc, orient="index").sort_index()
    df.index.name = "timestamp"
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2026-11-30")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)

    types = resource_types()
    parts = list(chunks(start, end))
    with ThreadPoolExecutor(args.workers) as pool:
        frames = list(pool.map(lambda c: process_chunk(*c, types), parts))
        for (a, b), f in zip(parts, frames):
            print(f"{a} .. {b}: {len(f)} hours")

    df = pd.concat(frames).sort_index().fillna(0.0)
    df = df[[c for c in sorted(df.columns)]].round(3)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT)
    print(f"Wrote {len(df)} hours, {len(df.columns)} columns to {OUT}")


if __name__ == "__main__":
    main()
