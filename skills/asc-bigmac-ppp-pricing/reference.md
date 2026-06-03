# Reference — ASC Big Mac PPP pricing

## Report template (analyze-only)

```markdown
# Subscription PPP audit — [App name]

**Base (USA):** Weekly $X.XX · Yearly $X.XX  
**Index:** Economist Big Mac ([date from CSV])  
**Excluded:** USA, …

## Summary
| Product | Within ±15% PPP | Should lower | Should raise |
|---------|-----------------|--------------|--------------|

## Priority LOWER (overpriced vs PPP)
| Territory | Current | PPP ~USD | Gap |

## Priority RAISE (underpriced vs PPP)
| Territory | Current | PPP ~USD | Gap |

## Notes
- Prices snap to App Store tiers; PPP math is indicative.
- Applying requires `--start-date` and triggers Apple emails per territory (except exclusions).
```

## ASC territory codes

ASC uses **ISO 3166-1 alpha-3** (e.g. `USA`, `GBR`, `DEU`, `IND`). They align with Economist `iso_a3` for most markets. Eurozone members without a dedicated row use **EUZ** in the script.

List all territories:

```bash
asc pricing territories list --paginate --output table
```

## CSV import format

```csv
territory,price
IND,929
DEU,24.9
JPN,1960
```

Optional columns: `currency_code`, `start_date`, `preserve_current_price`, `price_point_id`.

Header aliases: `Countries or Regions` → `territory`.

## preserveCurrentPrice

Default `false` — new price applies on schedule per Apple rules. Set `--preserved` on import only if the user wants grandfathering (confirm intent; behavior varies by increase vs decrease).

## Rate limits

- Bulk `summary` / `price-points`: use **≤5 concurrent** requests and short sleeps.
- Full plan for 172 territories: ~3–6 minutes for equalize + resolution.
- Full import dry-run: ~4 minutes per subscription.

## Example outcomes (Rock Identifier–style bases)

US yearly **$24.99**, weekly **$2.99** (Jan 2026 index):

| Territory | Direction | Illustrative change |
|-----------|-----------|---------------------|
| IND | Lower | ₹2499 → ~₹929 yearly |
| JPN | Lower | ¥4000 → ~¥1960 yearly |
| DEU | Lower | €29.99 → ~€24.90 yearly |
| CHE | Raise | CHF 25 → ~CHF 29.90 yearly |
| GBR | Lower | £24.99 → ~£21.49 yearly |
| USA | Exclude | No change |

Weekly changes are often fewer rows (many territories already on the nearest weekly tier).

## Troubleshooting

| Error | Action |
|-------|--------|
| `asc not found` | Use `~/.local/bin/asc` or `asc install` |
| All import rows failed, no start date | Re-run with `--start-date` |
| `more than one future prices` | Territory already scheduled — skip in CSV or remove pending price in ASC |
| Price point not found | Re-run `plan` to re-resolve; widen min/max in script if needed |
| Big Mac 404 | URL is `.../master/output-data/big-mac-full-index.csv` |

## thebigmacindex.com API

Optional third-party PPP API (`api.thebigmacindex.com`) supports GDP-adjusted pricing and App Store fee math; full grid may require login. **This skill defaults to Economist CSV** for reproducibility and no API key.

## Documenting a production apply

Save in the app repo:

- `docs/yearly-ppp-YYYY-MM-DD.csv`
- `docs/weekly-ppp-YYYY-MM-DD.csv`
- Short markdown: base prices, exclusions, effective date, row counts, asc version (`asc version`)
