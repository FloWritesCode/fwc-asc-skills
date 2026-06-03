#!/usr/bin/env python3
"""Plan or apply Big Mac PPP subscription prices via asc CLI.

Examples:
  python3 ppp_plan.py analyze --app APP_ID --yearly-sub SUB_Y --weekly-sub SUB_W
  python3 ppp_plan.py plan --app APP_ID --yearly-sub SUB_Y --weekly-sub SUB_W \\
    --base-yearly 24.99 --base-weekly 2.99 --exclude USA,AUS,IRL \\
    --out-dir ./ppp-prices
  python3 ppp_plan.py apply --yearly-sub SUB_Y --weekly-sub SUB_W \\
    --out-dir ./ppp-prices --start-date 2026-06-10 --dry-run
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BIG_MAC_CSV_URL = (
    "https://raw.githubusercontent.com/TheEconomist/big-mac-data/master/"
    "output-data/big-mac-full-index.csv"
)
EURO_ZONE = {
    "DEU", "FRA", "ESP", "ITA", "NLD", "BEL", "AUT", "PRT", "FIN", "GRC",
    "SVK", "SVN", "EST", "LVA", "LTU", "LUX", "CYP", "MLT", "HRV", "BGR",
}
DEFAULT_ASC = Path.home() / ".local/bin/asc"


def run_asc(asc: Path, *args: str, timeout: int = 120) -> str:
    return subprocess.check_output(
        [str(asc), *args],
        text=True,
        stderr=subprocess.DEVNULL,
        timeout=timeout,
    )


def load_big_mac(cache: Path) -> dict[str, dict]:
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(BIG_MAC_CSV_URL, timeout=60) as resp:
            cache.write_bytes(resp.read())
    latest_date = ""
    rows: dict[str, dict] = {}
    with cache.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["date"] > latest_date:
                latest_date = row["date"]
    with cache.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["date"] != latest_date:
                continue
            rows[row["iso_a3"]] = {
                "name": row["name"],
                "dollar_price": float(row["dollar_price"]),
                "dollar_ex": float(row["dollar_ex"]) if row["dollar_ex"] else None,
            }
    if "USA" not in rows:
        sys.exit("Big Mac CSV missing USA baseline row")
    return rows


def get_bm(bmc: dict, terr: str) -> dict | None:
    if terr in bmc:
        return bmc[terr]
    if terr in EURO_ZONE:
        for code in ("EUZ", "EMU"):
            if code in bmc:
                return bmc[code]
    return None


def ppp_local(bmc: dict, us_bm: float, base_usd: float, terr: str) -> float | None:
    info = get_bm(bmc, terr)
    if not info or not info["dollar_ex"]:
        return None
    target_usd = base_usd * (info["dollar_price"] / us_bm)
    return target_usd * info["dollar_ex"]


def equalize_map(asc: Path, sub_id: str, base_price: str) -> dict[str, float]:
    out = run_asc(
        asc,
        "subscriptions", "pricing", "equalize",
        "--subscription-id", sub_id,
        "--base-price", base_price,
        "--base-territory", "USA",
        "--dry-run",
        "--output", "json",
        timeout=180,
    )
    data = json.loads(out[out.find("{") :])
    return {r["territory"]: float(r["price"]) for r in data["territories"]}


def nearest_price(asc: Path, sub_id: str, terr: str, target: float) -> float | None:
    lo = max(target * 0.35, 0.01)
    hi = max(target * 1.65, target + 1)
    for attempt in range(4):
        try:
            out = run_asc(
                asc,
                "subscriptions", "pricing", "price-points", "list",
                "--subscription-id", sub_id,
                "--territory", terr,
                "--min-price", f"{lo:.2f}",
                "--max-price", f"{hi:.2f}",
                "--paginate",
                "--output", "json",
                timeout=120,
            )
            points = json.loads(out).get("data", [])
            if not points:
                out = run_asc(
                    asc,
                    "subscriptions", "pricing", "price-points", "list",
                    "--subscription-id", sub_id,
                    "--territory", terr,
                    "--paginate",
                    "--output", "json",
                    timeout=180,
                )
                points = json.loads(out).get("data", [])
            best = min(
                points,
                key=lambda pt: abs(float(pt["attributes"]["customerPrice"]) - target),
            )
            return float(best["attributes"]["customerPrice"])
        except Exception:
            time.sleep(0.8 * (attempt + 1))
    return None


def fmt_price(p: float) -> str:
    if p >= 100:
        return str(int(p)) if p == int(p) else str(p)
    return f"{p:.2f}".rstrip("0").rstrip(".")


def fetch_current(asc: Path, app_id: str, exclude: set[str]) -> dict[str, dict[str, dict]]:
    raw = run_asc(asc, "pricing", "territories", "list", "--paginate", "--output", "json")
    territories = [t["id"] for t in json.loads(raw)["data"] if t["id"] not in exclude]
    current: dict[str, dict[str, dict]] = {}

    def one(terr: str) -> tuple[str, dict[str, dict]]:
        out = run_asc(
            asc,
            "subscriptions", "pricing", "summary",
            "--app", app_id,
            "--territory", terr,
            "--output", "json",
            timeout=60,
        )
        prices = {
            s["id"]: s["currentPrice"]
            for s in json.loads(out)["subscriptions"]
        }
        return terr, prices

    with ThreadPoolExecutor(max_workers=4) as pool:
        for fut in as_completed({pool.submit(one, t): t for t in territories}):
            terr, prices = fut.result()
            current[terr] = prices
            time.sleep(0.12)
    return current


def resolve_all(
    asc: Path,
    territories: list[str],
    sub_id: str,
    base_usd: float,
    bmc: dict,
    us_bm: float,
    eq: dict[str, float],
) -> dict[str, dict]:
    result: dict[str, dict] = {}

    def work(terr: str) -> tuple[str, dict]:
        target = ppp_local(bmc, us_bm, base_usd, terr)
        if target is None:
            target = eq.get(terr)
        price = nearest_price(asc, sub_id, terr, target) if target is not None else None
        return terr, {"target": target, "price": price}

    with ThreadPoolExecutor(max_workers=5) as pool:
        futs = {pool.submit(work, t): t for t in territories}
        for fut in as_completed(futs):
            terr, row = fut.result()
            result[terr] = row
            time.sleep(0.05)
    return result


def write_csv(path: Path, rows: list[tuple[str, str]]) -> None:
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["territory", "price"])
        w.writerows(rows)


def changed_rows(
    current: dict[str, dict[str, dict]],
    resolved: dict[str, dict],
    sub_id: str,
) -> list[tuple[str, str]]:
    rows = []
    for terr in sorted(resolved):
        price = resolved[terr]["price"]
        if price is None:
            continue
        cur = float(current[terr][sub_id]["amount"])
        if abs(price - cur) >= 0.01:
            rows.append((terr, fmt_price(price)))
    return rows


def cmd_analyze(args: argparse.Namespace) -> int:
    asc = Path(args.asc)
    bmc = load_big_mac(Path(args.big_mac_cache))
    us_bm = bmc["USA"]["dollar_price"]
    exclude = set(args.exclude.split(",")) if args.exclude else set()
    current = fetch_current(asc, args.app, exclude)
    threshold = args.threshold

    for label, sub_id, base in [
        ("yearly", args.yearly_sub, args.base_yearly),
        ("weekly", args.weekly_sub, args.base_weekly),
    ]:
        high, low, ok = [], [], 0
        for terr, prices in sorted(current.items()):
            if sub_id not in prices:
                continue
            amt = float(prices[sub_id]["amount"])
            cur = prices[sub_id]["currency"]
            tgt = ppp_local(bmc, us_bm, float(base), terr)
            info = get_bm(bmc, terr)
            if tgt is None or not info or not info["dollar_ex"]:
                continue
            act = amt if cur == "USD" else amt / info["dollar_ex"]
            delta = (act - tgt) / tgt
            name = info["name"] if info else terr
            row = (terr, name, amt, cur, act, tgt, delta)
            if delta > threshold:
                high.append(row)
            elif delta < -threshold:
                low.append(row)
            else:
                ok += 1
        high.sort(key=lambda r: -r[6])
        low.sort(key=lambda r: r[6])
        print(f"\n=== {label} (US ${base}) ===")
        print(f"OK ±{int(threshold*100)}%: {ok}  LOWER: {len(high)}  RAISE: {len(low)}")
        for r in high[:args.top]:
            print(f"  LOWER {r[0]:3} {r[1]:20} {r[2]} {r[3]} ~${r[4]:.2f} → ${r[5]:.2f} (+{r[6]*100:.0f}%)")
        for r in low[:args.top]:
            print(f"  RAISE {r[0]:3} {r[1]:20} {r[2]} {r[3]} ~${r[4]:.2f} → ${r[5]:.2f} ({r[6]*100:.0f}%)")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    asc = Path(args.asc)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bmc = load_big_mac(Path(args.big_mac_cache))
    us_bm = bmc["USA"]["dollar_price"]
    exclude = set(args.exclude.split(",")) if args.exclude else set()

    raw = run_asc(asc, "pricing", "territories", "list", "--paginate", "--output", "json")
    territories = [t["id"] for t in json.loads(raw)["data"] if t["id"] not in exclude]

    eq_y = equalize_map(asc, args.yearly_sub, str(args.base_yearly))
    eq_w = equalize_map(asc, args.weekly_sub, str(args.base_weekly))

    print(f"Resolving {len(territories)} territories...")
    yearly = resolve_all(
        asc, territories, args.yearly_sub, float(args.base_yearly), bmc, us_bm, eq_y
    )
    weekly = resolve_all(
        asc, territories, args.weekly_sub, float(args.base_weekly), bmc, us_bm, eq_w
    )

    meta = {
        "base_yearly": args.base_yearly,
        "base_weekly": args.base_weekly,
        "exclude": sorted(exclude),
        "big_mac_date": Path(args.big_mac_cache).stat().st_mtime,
        "yearly": yearly,
        "weekly": weekly,
    }
    (out_dir / "resolved.json").write_text(json.dumps(meta, indent=2))

    current = fetch_current(asc, args.app, exclude) if args.app else {}
    y_rows = (
        changed_rows(current, yearly, args.yearly_sub)
        if current
        else [(t, fmt_price(yearly[t]["price"])) for t in sorted(yearly) if yearly[t]["price"]]
    )
    w_rows = (
        changed_rows(current, weekly, args.weekly_sub)
        if current
        else [(t, fmt_price(weekly[t]["price"])) for t in sorted(weekly) if weekly[t]["price"]]
    )

    write_csv(out_dir / "yearly-apply.csv", y_rows)
    write_csv(out_dir / "weekly-apply.csv", w_rows)
    print(f"Wrote {out_dir}/yearly-apply.csv ({len(y_rows)} rows)")
    print(f"Wrote {out_dir}/weekly-apply.csv ({len(w_rows)} rows)")
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    asc = Path(args.asc)
    out_dir = Path(args.out_dir)
    flags = ["--output", "json"]
    if args.dry_run:
        flags.append("--dry-run")
    if args.start_date:
        flags.extend(["--start-date", args.start_date])

    for sub_id, name in [(args.yearly_sub, "yearly"), (args.weekly_sub, "weekly")]:
        csv_path = out_dir / f"{name}-apply.csv"
        if not csv_path.exists():
            print(f"Skip missing {csv_path}", file=sys.stderr)
            continue
        out = run_asc(
            asc,
            "subscriptions", "pricing", "prices", "import",
            "--subscription-id", sub_id,
            "--input", str(csv_path),
            *flags,
            timeout=600,
        )
        data = json.loads(out[out.find("{") :])
        print(f"{name}: created={data.get('created')} failed={data.get('failed')} total={data.get('total')}")
        for fail in data.get("failures") or []:
            print(f"  FAIL {fail}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Big Mac PPP pricing for ASC subscriptions")
    p.add_argument("--asc", default=str(DEFAULT_ASC))
    p.add_argument("--big-mac-cache", default=str(Path.home() / ".cache/asc-bigmac/big-mac-full-index.csv"))
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("analyze", help="Report territories far from PPP (no writes)")
    a.add_argument("--app", required=True)
    a.add_argument("--yearly-sub", required=True)
    a.add_argument("--weekly-sub", required=True)
    a.add_argument("--base-yearly", default="24.99")
    a.add_argument("--base-weekly", default="2.99")
    a.add_argument("--exclude", default="USA")
    a.add_argument("--threshold", type=float, default=0.15)
    a.add_argument("--top", type=int, default=20)

    pl = sub.add_parser("plan", help="Build apply CSVs snapped to price points")
    pl.add_argument("--app", required=True, help="Needed to skip unchanged territories")
    pl.add_argument("--yearly-sub", required=True)
    pl.add_argument("--weekly-sub", required=True)
    pl.add_argument("--base-yearly", default="24.99")
    pl.add_argument("--base-weekly", default="2.99")
    pl.add_argument("--exclude", default="USA")
    pl.add_argument("--out-dir", default="./ppp-prices")

    ap = sub.add_parser("apply", help="Import CSVs via asc (requires --start-date for approved subs)")
    ap.add_argument("--yearly-sub", required=True)
    ap.add_argument("--weekly-sub", required=True)
    ap.add_argument("--out-dir", default="./ppp-prices")
    ap.add_argument("--start-date", required=True, help="YYYY-MM-DD, at least 1-2 days ahead")
    ap.add_argument("--dry-run", action="store_true")

    args = p.parse_args()
    if args.command == "analyze":
        return cmd_analyze(args)
    if args.command == "plan":
        return cmd_plan(args)
    if args.command == "apply":
        return cmd_apply(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
