"""Check every D&D Toolbox site: local repo clean and pushed, last deploy green,
live pages up, and the shared header/footer/CSS/theme matching shared/.

Run from anywhere:  python Y:/Dev/GitHub/dnd/tools/check_sites.py
Exit code 0 = all OK, 1 = something to fix (printed as FAIL lines).
"""
import json, re, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
ROOT = HUB.parent
SITES = ["dnd", "dnd-druid-wildshapes", "dnd-items", "dnd-multiclass-planner", "dnd-magic", "dnd-monsters", "dnd-feats", "dnd-rules"]
BASE = "https://wernercd.github.io/"
UA = {"User-Agent": "dnd-toolbox-check/1"}

fails = []
def ok(site, what): print(f"  ok   {what}")
def bad(site, what): print(f"  FAIL {what}"); fails.append(f"{site}: {what}")

def run(args, cwd):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout.strip()

def fetch(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, ""

def shared_block(css):
    m = re.search(r"/\* === dnd-shared v[\d.]+.*?/\* === end dnd-shared v[\d.]+ === \*/", css, re.S)
    return m.group(0).replace("\r\n", "\n").strip() if m else None

canon_css = shared_block((HUB / "shared" / "dnd-shared.css").read_text(encoding="utf-8"))
canon_ver = re.search(r"dnd-shared (v[\d.]+)", canon_css).group(1)
foot_links = re.findall(r'<li><a href="(https://wernercd\.github\.io/[^"]+)"', (HUB / "shared" / "footer.html").read_text(encoding="utf-8"))
root_tokens = None

for site in SITES:
    print(f"\n== {site}")
    repo = ROOT / site
    # --- local repo ---
    _, st = run(["git", "status", "--porcelain"], repo)
    (ok if not st else bad)(site, "working tree clean" if not st else "uncommitted changes:\n         " + st.replace("\n", "\n         "))
    run(["git", "fetch", "-q"], repo)
    _, ab = run(["git", "rev-list", "--left-right", "--count", "HEAD...@{u}"], repo)
    ahead, behind = (ab.split() + ["?", "?"])[:2]
    (ok if ahead == behind == "0" else bad)(site, f"in sync with origin (ahead {ahead}, behind {behind})")
    _, head = run(["git", "rev-parse", "--short=8", "HEAD"], repo)
    # --- last deploy ---
    _, runs = run(["gh", "run", "list", "-R", f"WernerCD/{site}", "--limit", "5", "--json", "headSha,status,conclusion"], repo)
    runs = json.loads(runs or "[]")
    done = [r for r in runs if r["status"] == "completed" and r["conclusion"] != "cancelled"]
    last = done[0] if done else None
    if last and last["conclusion"] == "success" and last["headSha"].startswith(head):
        ok(site, f"latest commit {head} deployed (run green)")
    else:
        bad(site, f"deploy for {head} not green: {last and (last['headSha'][:8], last['conclusion'])}; in progress: {[r['headSha'][:8] for r in runs if r['status'] != 'completed']}")
    # --- shared CSS in the repo ---
    css = (repo / "site" / "styles.css").read_text(encoding="utf-8")
    blk = shared_block(css)
    (ok if blk == canon_css else bad)(site, f"styles.css shared block matches {canon_ver}" if blk == canon_css else f"styles.css shared block differs from {canon_ver} (found {blk and re.search(r'v[\d.]+', blk).group(0)})")
    # --- site identity (STYLE 6m): every page names this site, and the site has a colour in data-src/identity.json ---
    idj = json.loads((HUB / "data-src" / "identity.json").read_text(encoding="utf-8"))["sites"]
    miss = [p.name for p in sorted((repo / "site").glob("*.html")) if f'data-site="{site}"' not in p.read_text(encoding="utf-8")]
    (ok if site in idj and not miss else bad)(site, "site identity: colour defined, data-site on every page" if site in idj and not miss
        else f"site identity: {'no colour in data-src/identity.json; ' if site not in idj else ''}pages without data-site=\"{site}\": {miss}")
    STATBLOCK_SITES = ("dnd-monsters", "dnd-druid-wildshapes")
    for js in ["theme.js", "version.js", "character.js", "motion.js", "ui.js", "nav.js", "sw.js", "offline.js", "dice.js", "links.js"] + (["statblock.js"] if site in STATBLOCK_SITES else []) + [j for j in ("chart.js", "sources.js", "statblock.js") if (repo / "site" / j).exists() and not (j == "statblock.js" and site in STATBLOCK_SITES)]:
        canon = (HUB / "shared" / js).read_text(encoding="utf-8").replace("\r\n", "\n")
        f = repo / "site" / js
        if not f.exists(): bad(site, f"site/{js} missing"); continue
        mine = f.read_text(encoding="utf-8").replace("\r\n", "\n")
        # theme.js differs only in its OLD_KEY line
        strip = lambda t: re.sub(r"var OLD_KEY = [^;]*;", "", t)
        same = strip(mine) == strip(canon)
        (ok if same else bad)(site, f"site/{js} matches shared/{js}" if same else f"site/{js} differs from shared/{js}")
    # icons, link preview and manifest (STYLE 6h) must match shared/images/<repo>/
    img = HUB / "shared" / "images" / site
    want = {f"icons/{n}": img / n for n in ("icon-192.png", "icon-512.png", "maskable-512.png", "apple-touch-icon.png", "favicon-32.png")}
    want["og.png"] = img / "og.png"; want["manifest.webmanifest"] = img / "manifest.webmanifest"
    rb = lambda f: f.read_bytes().replace(bytes([13]), b"")
    off = [k for k, src in want.items() if not (repo / "site" / k).exists() or rb(repo / "site" / k) != rb(src)]
    try:   # STYLE 6m: the preview's bottom edge is drawn in the site's colour; a changed identity.json needs make_images.py
        from PIL import Image
        want_col = json.loads((HUB / "data-src" / "identity.json").read_text(encoding="utf-8"))["sites"][site]["dark"]
        px = "#%02x%02x%02x" % Image.open(img / "og.png").convert("RGB").getpixel((600, 625))
        (ok if px == want_col else bad)(site, f"og.png drawn in the site colour {want_col}" if px == want_col else f"og.png edge is {px}, identity.json says {want_col}: run tools/make_images.py")
    except ImportError: pass
    (ok if not off else bad)(site, "icons, og.png and manifest match shared/images" if not off else f"missing or different from shared/images/{site}/: {off} (STYLE 6h)")
    if site != "dnd":
        sj = repo / "site" / "search.json"
        (ok if sj.exists() else bad)(site, "site/search.json for the hub search" if sj.exists() else "no site/search.json (STYLE 6j)")
    lic = repo / "LICENSE"
    (ok if lic.exists() else bad)(site, "LICENSE present" if lic.exists() else "LICENSE missing (copy shared/LICENSE)")
    chk = repo / "tools" / "check_site.py"
    wf = (repo / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    good = chk.exists() and "check_site.py" in wf
    sm = repo / "tools" / "smoke_test.py"
    norm = lambda f: f.read_text(encoding="utf-8").replace(chr(13), "")
    smok = sm.exists() and norm(sm) == norm(HUB / "shared" / "smoke_test.py") and "smoke_test.py" in wf
    (ok if smok else bad)(site, "CI runs the shared browser smoke tests" if smok else "tools/smoke_test.py missing/differs from shared, or not run in pages.yml (STYLE 7)")
    (ok if good else bad)(site, "CI runs tools/check_site.py" if good else "tools/check_site.py missing or not run in pages.yml")
    if site != "dnd":
        heads = re.findall(r"^## (.+)$", (repo / "README.md").read_text(encoding="utf-8"), re.M)
        want = ["Features", "Data and copyright", "Layout", "Run locally", "Credits and license"]
        good = [h for h in heads if h in want] == want
        (ok if good else bad)(site, "README sections in the standard order" if good else f"README sections {heads} (want {want})")
    toks = re.search(r":root\s*\{.*?\}", css, re.S)
    toks = toks.group(0) if toks else ""
    shared_toks = {k: v for k, v in re.findall(r"(--[\w-]+):\s*([^;]+);", toks) if not k.startswith("--src")}
    if root_tokens is None: root_tokens = shared_toks
    diff = {k for k in set(root_tokens) | set(shared_toks) if root_tokens.get(k) != shared_toks.get(k)}
    (ok if not diff else bad)(site, ":root tokens match the hub" if not diff else f":root tokens differ: {sorted(diff)}")
    # --- live pages ---
    for page in ["", "changes.html"]:
        url = BASE + site + "/" + page
        code, html = fetch(url)
        if code != 200: bad(site, f"{url} -> HTTP {code}"); continue
        probs = []
        if 'class="wrap hub-bar"' not in html: probs.append("no shared header")
        if 'class="site-footer"' not in html: probs.append("no shared footer")
        if "getItem('dnd.theme')" not in html: probs.append("no dnd.theme head script")
        if 'href="changes.html"' not in html: probs.append("no Changes link")
        if 'src="version.js?v=' not in html: probs.append("no version.js update notice")
        if 'property="og:title"' not in html: probs.append("no og:title")
        if 'name="theme-color"' not in html: probs.append("no theme-color")
        missing = [l for l in foot_links if f'href="{l}"' not in html and not (l.rstrip("/").endswith("/" + site) and 'href="./"' in html)]
        if missing: probs.append("footer missing " + ", ".join(m.replace(BASE, "") for m in missing))
        if page == "" and 'id="charPick"' not in html: probs.append("no character picker")
        if page == "" and 'src="character.js?v=' not in html: probs.append("no character.js")
        if page == "" and ('src="motion.js?v=' not in html or 'src="ui.js?v=' not in html): probs.append("no motion.js/ui.js (STYLE 6d)")
        if 'nav.js?v=' not in html: probs.append("no nav.js tool menu (STYLE 3)")
        if 'offline.js?v=' not in html: probs.append("no offline.js (STYLE 6h)")
        if page == "" and ('dice.js?v=' not in html or 'links.js?v=' not in html): probs.append("no dice.js/links.js (STYLE 6k)")
        if 'rel="manifest"' not in html or 'property="og:image"' not in html: probs.append("no manifest/og:image head tags (head v1.4)")
        if page == "" and site != "dnd" and 'href="https://wernercd.github.io/dnd/"' not in html: probs.append("no back-link to hub")
        v = re.search(r'styles\.css\?v=([0-9a-z]+)', html)
        if v and v.group(1) != "dev" and not head.startswith(v.group(1)[:7]): probs.append(f"live page is {v.group(1)}, repo HEAD is {head}")
        (ok if not probs else bad)(site, f"/{page or ''} live" + ("" if not probs else ": " + "; ".join(probs)))
    code, nf = fetch(BASE + site + "/no-such-page-xyz")
    good = code == 404 and 'class="wrap hub-bar"' in nf
    (ok if good else bad)(site, "custom 404 page live" if good else f"no custom 404 page (HTTP {code})")
    code, live_css = fetch(BASE + site + "/styles.css")
    (ok if shared_block(live_css) == canon_css else bad)(site, f"live styles.css carries shared {canon_ver}")

# hub lists every site
_, hub = fetch(BASE + "dnd/")
for site in SITES[1:]:
    if not re.search(r'<a class="tool"[^>]*href="' + re.escape(f"{BASE}{site}/") + '"', hub): bad("dnd", f"hub has no live card for {site}")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} problem(s):\n- " + "\n- ".join(fails)))
sys.exit(1 if fails else 0)
