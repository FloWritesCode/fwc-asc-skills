# FWC ASC Skills

Cursor Agent Skills for [App Store Connect](https://developer.apple.com/app-store-connect/) workflows using the unofficial [**asc** CLI](https://github.com/rudrankriyam/App-Store-Connect-CLI).

Maintained by [FloWritesCode](https://github.com/FloWritesCode). Community tooling — not affiliated with Apple.

## Installation

Install the whole pack or one skill:

```bash
# All skills (when supported by your installer)
npx skills add FloWritesCode/fwc-asc-skills

# One skill
npx skills add FloWritesCode/fwc-asc-skills --skill asc-bigmac-ppp-pricing
```

Manual install for a single skill:

```bash
git clone https://github.com/FloWritesCode/fwc-asc-skills.git
cp -R fwc-asc-skills/skills/asc-bigmac-ppp-pricing ~/.cursor/skills/
```

Requires [asc](https://github.com/rudrankriyam/App-Store-Connect-CLI) on your machine (`asc doctor`).

## Skills

| Skill | Description |
|-------|-------------|
| [**asc-bigmac-ppp-pricing**](skills/asc-bigmac-ppp-pricing/) | Audit and schedule subscription prices by **Big Mac PPP** (Economist index + `asc`) |

More skills will be added here as separate folders under `skills/`.

## Repository layout

```
fwc-asc-skills/
├── README.md
├── LICENSE
└── skills/
    └── <skill-name>/
        ├── SKILL.md
        ├── reference.md   # optional
        └── scripts/       # optional
```

Follow the [Agent Skills](https://cursor.com/docs/context/skills) format: each skill is a directory with a `SKILL.md` frontmatter (`name`, `description`).

## Adding a skill

1. Create `skills/<skill-name>/SKILL.md` with YAML frontmatter.
2. Add a row to the table above.
3. Keep skills focused; put long reference material in `reference.md` or `scripts/`.

## Related packs

- [rudrankriyam/app-store-connect-cli-skills](https://github.com/rudrankriyam/app-store-connect-cli-skills) — large official-adjacent ASC skill collection

## License

MIT — see [LICENSE](LICENSE).
