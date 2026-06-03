# asc-bigmac-ppp-pricing

Cursor Agent Skill for **Big Mac PPP** subscription pricing with the unofficial [asc CLI](https://github.com/rudrankriyam/App-Store-Connect-CLI) and [The Economist Big Mac Index](https://github.com/TheEconomist/big-mac-data).

Community-maintained; not affiliated with Apple, McDonald's, or The Economist.

## What it does

1. **Analyze** — Compare live App Store Connect prices to purchasing-power parity (PPP) by territory.
2. **Plan** — Map PPP targets to valid App Store price points and write import CSVs.
3. **Apply** — Schedule changes via `asc subscriptions pricing prices import` (with required `start-date` for approved subscriptions).

Includes `scripts/ppp_plan.py` for automation and rate-limited ASC API calls.

## Requirements

- [asc CLI](https://github.com/rudrankriyam/App-Store-Connect-CLI) installed and authenticated (`asc doctor`)
- Python 3.10+
- Auto-renewable subscription IDs and US base prices (weekly + yearly)

## Installation

### Cursor (recommended)

```bash
npx skills add FloWritesCode/asc-bigmac-ppp-pricing
```

Or install a specific skill name if your tooling supports the `--skill` flag:

```bash
npx skills add FloWritesCode/asc-bigmac-ppp-pricing --skill asc-bigmac-ppp-pricing
```

### Manual

```bash
git clone https://github.com/FloWritesCode/asc-bigmac-ppp-pricing.git
mkdir -p ~/.cursor/skills
cp -R asc-bigmac-ppp-pricing/skills/asc-bigmac-ppp-pricing ~/.cursor/skills/
```

### asc skill pack (optional)

If you use the broader ASC skills repo:

```bash
npx skills add rudrankriyam/app-store-connect-cli-skills
```

This repository is a **standalone** skill focused only on PPP pricing.

## Quick start

```bash
SCRIPT=~/.cursor/skills/asc-bigmac-ppp-pricing/scripts/ppp_plan.py

# Audit (no writes)
python3 "$SCRIPT" analyze \
  --app "YOUR_APP_ID" \
  --yearly-sub "YEARLY_SUB_ID" \
  --weekly-sub "WEEKLY_SUB_ID" \
  --exclude "USA,AUS,IRL"

# Build CSVs
python3 "$SCRIPT" plan \
  --app "YOUR_APP_ID" \
  --yearly-sub "YEARLY_SUB_ID" \
  --weekly-sub "WEEKLY_SUB_ID" \
  --exclude "USA,AUS,IRL" \
  --out-dir ./ppp-prices

# Dry-run apply (then remove --dry-run after review)
python3 "$SCRIPT" apply \
  --yearly-sub "YEARLY_SUB_ID" \
  --weekly-sub "WEEKLY_SUB_ID" \
  --out-dir ./ppp-prices \
  --start-date "YYYY-MM-DD" \
  --dry-run
```

Ask Cursor to use the **asc-bigmac-ppp-pricing** skill when working on territory pricing.

## Repository layout

```
skills/asc-bigmac-ppp-pricing/
├── SKILL.md           # Agent instructions (Cursor skill)
├── reference.md       # Report templates, troubleshooting
└── scripts/
    └── ppp_plan.py    # analyze | plan | apply
```

## Data sources

- **Prices:** App Store Connect API via `asc`
- **PPP index:** [TheEconomist/big-mac-data](https://github.com/TheEconomist/big-mac-data) (`output-data/big-mac-full-index.csv`, latest observation)

## License

MIT — see [LICENSE](LICENSE). Big Mac index data is subject to [The Economist's terms](https://github.com/TheEconomist/big-mac-data); cite the index if you publish analyses.

## Related

- [App Store Connect CLI](https://github.com/rudrankriyam/App-Store-Connect-CLI)
- [asc PPP pricing skill (CSV/equalize focus)](https://github.com/rudrankriyam/app-store-connect-cli-skills) — `asc-ppp-pricing`
- [Proposed native PPP plan/apply in asc](https://github.com/rudrankriyam/App-Store-Connect-CLI/issues/928)
