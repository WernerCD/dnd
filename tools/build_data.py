"""Build site/game-data.js (window.DND_DATA) from the hub's data files in data-src/. The pages' scripts hold no game data.

    python tools/build_data.py           format data-src/*.json and write site/game-data.js
    python tools/build_data.py --check   fail if a data file isn't formatted or game-data.js is out of date (CI)

data-src/rules.json     classes, casters, hit dice, XP, conditions, skills, point buy, coins
data-src/weapons.json   the SRD weapon table (2024) and the 2014 differences, for the Character Sheet's attacks
data-src/party.json     the healing and utility spells and features the Party page looks for
data-src/identity.json  each site's signature colour (STYLE 6m); checked for contrast and separation, written into
                        the generated "site identity" section of shared/dnd-shared.css
data-src/extra/*.json   optional additions merged on top, e.g. {"origin": "homebrew", "weapons": {"weapons": {"star mace": ["1d4", "bludgeoning", "m", "L"]}}}
                        (top-level key = the file to extend; objects merge, lists append; every file needs an "origin")
Used by sheet.js, party.js, loot.js, characters.js and importer.js; the page loads game-data.js before them.
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "data-src", ROOT / "site" / "game-data.js"
FILES = ("rules", "weapons", "party")
CHECK = "--check" in sys.argv


def flat(v):
    return not isinstance(v, (dict, list)) or (isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v))


def dump(v, ind=0):   # objects indented; lists of plain values (and lists of those) on one line each
    pad, sub = "  " * ind, "  " * (ind + 1)
    if isinstance(v, dict):
        if not v: return "{}"
        if ind >= 1 and all(flat(x) for x in v.values()) and len(json.dumps(v)) < 100: return json.dumps(v, ensure_ascii=False)
        return "{\n" + ",\n".join(f"{sub}{json.dumps(k, ensure_ascii=False)}: {dump(x, ind + 1)}" for k, x in v.items()) + "\n" + pad + "}"
    if isinstance(v, list):
        if not v: return "[]"
        if all(flat(x) for x in v) and not any(isinstance(x, list) for x in v): return json.dumps(v, ensure_ascii=False)
        return "[\n" + ",\n".join(sub + (json.dumps(x, ensure_ascii=False) if flat(x) else dump(x, ind + 1)) for x in v) + "\n" + pad + "]"
    return json.dumps(v, ensure_ascii=False)


errors, unformatted = [], []
data = {}
for name in FILES:
    f = SRC / f"{name}.json"
    raw = f.read_text(encoding="utf-8")
    data[name] = json.loads(raw)
    want = dump(data[name]) + "\n"
    if raw.replace("\r\n", "\n") != want:
        if CHECK: unformatted.append(f.name)
        else: f.write_text(want, encoding="utf-8", newline="\n")

# ---- extra sources ----------------------------------------------------------
origins = {}
for f in sorted((SRC / "extra").glob("*.json")) if (SRC / "extra").is_dir() else []:
    x = json.loads(f.read_text(encoding="utf-8"))
    o = x.pop("origin", None)
    if not o: errors.append(f"extra/{f.name}: needs an \"origin\""); continue
    for top, add in x.items():
        if top not in data: errors.append(f"extra/{f.name}: unknown data file {top!r} (one of {', '.join(FILES)})"); continue
        for k, v in add.items():
            cur = data[top].get(k)
            if isinstance(cur, dict) and isinstance(v, dict):
                dup = sorted(set(cur) & set(v))
                if dup: errors.append(f"extra/{f.name}: {top}.{k} already has {', '.join(dup)}")
                cur.update(v)
            elif isinstance(cur, list) and isinstance(v, list): cur.extend(v)
            else: errors.append(f"extra/{f.name}: {top}.{k} must extend an existing object or list")
            origins[o] = origins.get(o, 0) + len(v)

# ---- validate ----------------------------------------------------------------
R, W, P = data["rules"], data["weapons"], data["party"]
if len(R["xpByLevel"]) != 20: errors.append("rules.xpByLevel needs 20 values")
if not set(R["casters"]) <= set(R["classes"]): errors.append("rules.casters lists a class not in rules.classes")
for k in ("thirdCasterSubclasses",): re.compile(R[k])
re.compile(P["healingFeatures"])
for name, w in list(W["weapons"].items()) + list(W["edition2014"].items()):
    if not (isinstance(w, list) and len(w) == 4 and w[2] in ("s", "m") and re.fullmatch(r"\d*d?\d+", w[0])):
        errors.append(f"weapons: {name!r} needs [die, type, s|m, properties]")
for need, row in P["utility"]:
    if not isinstance(row, list): errors.append(f"party.utility {need!r}: needs a list of spells")
if errors: sys.exit("\n".join("ERROR " + e for e in errors))

# ---- site identity (STYLE 6m): data-src/identity.json -> the generated section of shared/dnd-shared.css ----
def _lin(h):
    return [(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))]
def _contrast(a, b):
    la, lb = (.2126 * x[0] + .7152 * x[1] + .0722 * x[2] for x in (_lin(a), _lin(b)))
    hi, lo = max(la, lb), min(la, lb); return (hi + .05) / (lo + .05)
def _oklab(h):
    r, g, b = _lin(h)
    l, m, s = ((.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3), (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3),
               (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3))
    return (.2104542553 * l + .7936177850 * m - .0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .8086757660 * s)

IDF = SRC / "identity.json"
ID = json.loads(IDF.read_text(encoding="utf-8"))
if IDF.read_text(encoding="utf-8").replace("\r\n", "\n") != dump(ID) + "\n":
    if CHECK: unformatted.append(IDF.name)
    else: IDF.write_text(dump(ID) + "\n", encoding="utf-8", newline="\n")
sites = ID["sites"]
for mode, need in (("light", 3.0), ("dark", 4.5)):
    for repo, x in sites.items():
        if not re.fullmatch(r"#[0-9a-f]{6}", x[mode]): errors.append(f"identity {repo}.{mode}: {x[mode]!r} is not #rrggbb"); continue
        worst = min(_contrast(x[mode], s) for s in ID["surfaces"][mode])
        if worst < need: errors.append(f"identity {repo}.{mode}: contrast {worst:.2f} < {need} on the {mode} surfaces")
    keys = [k for k in sites if re.fullmatch(r"#[0-9a-f]{6}", sites[k][mode])]
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            d = 100 * sum((p - q) ** 2 for p, q in zip(_oklab(sites[a][mode]), _oklab(sites[b][mode]))) ** .5
            if d < 10: errors.append(f"identity {mode}: {a} and {b} are too alike (dE {d:.1f} < 10)")
if errors: sys.exit("\n".join("ERROR " + e for e in errors))
var = lambda r: "--c-" + r.replace("dnd-", "").replace("multiclass-planner", "planner").replace("druid-wildshapes", "wildshape")
tok = lambda mode: " ".join(f"{var(r)}: {x[mode]};" for r, x in sites.items())
ident = "\n".join([
    "/* --- site identity (generated by tools/build_data.py from data-src/identity.json -- do not edit here) --- */",
    f":root {{ {tok('light')} --site: var(--gold); }}",
    f'@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ {tok("dark")} }} }}',
    f':root[data-theme="dark"] {{ {tok("dark")} }}',
    *[f'[data-site="{r}"] {{ --site: var({var(r)}); }}' for r in sites],
    *[f'a[href^="https://wernercd.github.io/{r}/"] {{ --tool: var({var(r)}); }}' for r in sites],
    "/* --- end site identity --- */"])
CSSF = ROOT / "shared" / "dnd-shared.css"
css = CSSF.read_text(encoding="utf-8").replace("\r\n", "\n")
m = re.search(r"/\* --- site identity .*?/\* --- end site identity --- \*/", css, re.S)
if not m: sys.exit("ERROR shared/dnd-shared.css has no '/* --- site identity' section to fill")
if m.group(0) != ident:
    if CHECK: unformatted.append("shared/dnd-shared.css (site identity section)")
    else: CSSF.write_text(css[:m.start()] + ident + css[m.end():], encoding="utf-8", newline="\n")

js = ("/* generated by tools/build_data.py from data-src/ -- do not edit by hand; edit the JSON files there */\n"
      "window.DND_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
note = f"{len(W['weapons'])} weapons, {len(R['classes'])} classes, {len(P['utility'])} utility groups" + (f"; extra: {origins}" if origins else "")
if CHECK:
    bad = []
    if unformatted: bad.append("not formatted: " + ", ".join(unformatted))
    if not OUT.exists() or OUT.read_text(encoding="utf-8").replace("\r\n", "\n") != js: bad.append("site/game-data.js is out of date")
    if bad: sys.exit("; ".join(bad) + " (run python tools/build_data.py)")
    print(f"game-data.js up to date ({note})")
else:
    OUT.write_text(js, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(js) // 1024} KB): {note}")
