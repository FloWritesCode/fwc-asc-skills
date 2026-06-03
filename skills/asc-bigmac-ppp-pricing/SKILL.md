---
name: asc-bigmac-ppp-pricing
description: >-
  Audits and applies App Store subscription prices by Big Mac PPP using the asc
  CLI and Economist index data. Use when optimizing territory pricing, comparing
  current prices to purchasing power, planning PPP updates, excluding storefronts
  from price changes, or scheduling subscription price changes with start dates.
---

# ASC + Big Mac PPP subscription pricing

End-to-end workflow: **Economist Big Mac data → PPP targets → nearest App Store price point → `asc` dry-run → scheduled apply**.

## Prerequisites

| Requirement | Notes |
|-------------|--------|
| **asc** | `~/.local/bin/asc` or on `PATH`; run `asc doctor` first |
| **Auth** | API key profile configured (e.g. `asc auth login`) |
| **IDs** | App ID, subscription IDs (yearly + weekly), US base prices |
| **Big Mac CSV** | Downloaded automatically by the bundled script from [TheEconomist/big-mac-data](https://github.com/TheEconomist/big-mac-data) (`output-data/big-mac-full-index.csv`, latest `date` row) |

ASC has **no native Big Mac command** (see [issue #928](https://github.com/rudrankriyam/App-Store-Connect-CLI/issues/928)). This skill uses Economist raw `dollar_price` vs **USA** as the PPP ratio.

## Quick reference (asc)

```bash
ASC=~/.local/bin/asc

# Resolve app + subscriptions
$ASC apps list --bundle-id "BUNDLE_ID"
$ASC subscriptions groups list --app "APP_ID"
$ASC subscriptions list --group-id "GROUP_ID"

# Current price in a territory
$ASC subscriptions pricing summary --app "APP_ID" --territory "DEU" --output table

# Apple FX equalization (not PPP) — dry-run only
$ASC subscriptions pricing equalize --subscription-id "SUB_ID" --base-price "24.99" --dry-run

# Apply scheduled price change (approved subscriptions REQUIRE start-date)
$ASC subscriptions pricing prices import \
  --subscription-id "SUB_ID" \
  --input "./yearly-apply.csv" \
  --start-date "YYYY-MM-DD" \
  --dry-run
```

## Bundled script

Installed path (from [FWC ASC Skills](https://github.com/FloWritesCode/fwc-asc-skills)):

```bash
# npx skills add FloWritesCode/fwc-asc-skills --skill asc-bigmac-ppp-pricing
SCRIPT=~/.cursor/skills/asc-bigmac-ppp-pricing/scripts/ppp_plan.py
```

# 1) Audit only — which territories to raise/lower
python3 "$SCRIPT" analyze \
  --app "APP_ID" \
  --yearly-sub "YEARLY_SUB_ID" \
  --weekly-sub "WEEKLY_SUB_ID" \
  --base-yearly 24.99 --base-weekly 2.99 \
  --exclude "USA,AUS,IRL" \
  --threshold 0.15

# 2) Plan — write CSVs (only territories where price actually changes)
python3 "$SCRIPT" plan \
  --app "APP_ID" \
  --yearly-sub "YEARLY_SUB_ID" \
  --weekly-sub "WEEKLY_SUB_ID" \
  --base-yearly 24.99 --base-weekly 2.99 \
  --exclude "USA,AUS,IRL" \
  --out-dir "./ppp-prices"

# 3) Apply — always dry-run import first, then live with start-date
python3 "$SCRIPT" apply \
  --yearly-sub "YEARLY_SUB_ID" \
  --weekly-sub "WEEKLY_SUB_ID" \
  --out-dir "./ppp-prices" \
  --start-date "YYYY-MM-DD" \
  --dry-run

python3 "$SCRIPT" apply ... # omit --dry-run when user confirms
```

Outputs in `--out-dir`:

- `yearly-apply.csv` / `weekly-apply.csv` — columns `territory`, `price`
- `resolved.json` — targets and resolved tiers (for review)

## Workflow checklist

Copy and track:

```
- [ ] 1. asc doctor + resolve APP_ID, subscription IDs, US base prices
- [ ] 2. analyze — report LOWER / RAISE vs PPP (user may only want report)
- [ ] 3. Confirm exclusions (e.g. USA, AUS, IRL — avoid Apple price-change emails)
- [ ] 4. plan — generate CSVs snapped to valid price points
- [ ] 5. apply --dry-run — must show failed: 0 (or fix rows)
- [ ] 6. apply with --start-date ≥2 days out — only after explicit user approval
- [ ] 7. Document run in repo (date, exclusions, row counts)
```

## PPP math

For territory `T` (ISO alpha-3, same as ASC e.g. `DEU`, `IND`):

1. `target_usd = base_usd × (big_mac_usd[T] / big_mac_usd[USA])`
2. `target_local = target_usd × dollar_ex[T]` (local currency units per USD from Economist CSV)
3. **Nearest tier**: `asc subscriptions pricing price-points list --territory T --min-price … --max-price … --paginate` — pick minimum `|customerPrice − target_local|`
4. **Eurozone** ASC territories without their own row use **EUZ** (Euro area) from the CSV.

Territories missing Big Mac data fall back to **Apple equalize** dry-run for target only (still snapped to a tier).

## Critical API behavior (approved subscriptions)

| Mistake | Symptom | Fix |
|---------|---------|-----|
| `import` without `--start-date` | `Initial price cannot be created again after subscription is approved` | Pass `--start-date YYYY-MM-DD` (1–2+ days ahead) |
| Wrong local price string | `row price "926.99" was not found` | Use `plan` script — only **valid** `customerPrice` values |
| Second schedule same territory | `cannot create more than one future prices for territory` | Skip territory or delete pending price in ASC first |
| Expect summary to update immediately | `pricing summary` shows **current** price until `startDate` | Normal — check ASC UI schedule |

**Do not apply** unless the user explicitly asks to change production prices.

## Excluding territories

Pass comma-separated ISO codes to `--exclude` (e.g. `USA,AUS,IRL`). Excluded storefronts are omitted from CSVs and receive **no** API calls — use when existing subscribers must not get Apple’s price-change email.

## Interpreting results

- **LOWER (vs PPP)**: Current price is high relative to burger purchasing power — common when Apple FX equalization copied US-tier multiples (India, Japan, etc.).
- **RAISE (vs PPP)**: Current price is low — e.g. Switzerland, Uruguay vs expensive Big Mac locales.
- **No CSV row**: Nearest tier equals current price — already aligned within one App Store step.

## Optional: manual asc without script

1. Fetch Economist CSV (same URL as script).
2. Loop `asc subscriptions pricing summary --app APP --territory XX --output json` (rate-limit: ~4 workers, 0.1–0.15s delay).
3. Build `territory,price` CSV manually.
4. `asc subscriptions pricing prices import --dry-run` then live with `--start-date`.

## Related

- Apple equalization (FX, not PPP): `asc subscriptions pricing equalize --dry-run`
- Future ASC template workflow: [subscriptions pricing plan/apply](https://github.com/rudrankriyam/App-Store-Connect-CLI/issues/928)
- GDP-adjusted index (gentler than raw Big Mac): Economist `USD_adjusted` column — extend script if user asks

## Additional detail

See [reference.md](reference.md) for report templates, failure handling, and example territory outcomes.
