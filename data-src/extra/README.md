# Extra game data

JSON files here are merged on top of `data-src/rules.json`, `weapons.json` and `party.json` by
`python tools/build_data.py` (this README is ignored). Use them for homebrew or table rules without touching
the core files. The top-level key names the file to extend; objects merge and lists append. Every file needs an `origin`.

```json
{ "origin": "homebrew",
  "weapons": { "weapons": { "cobalt star": ["1d4", "bludgeoning", "m", "L"] } },
  "party": { "healingSpells": ["goodberry"] } }
```

The build refuses a name that already exists and anything that doesn't fit the table's shape. The site is public:
names and numbers only, no book text.
