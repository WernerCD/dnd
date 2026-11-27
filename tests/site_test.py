"""Hub-specific smoke tests (run by tools/smoke_test.py): the search box, and the Party page's loot tracker."""


def run(page, base, check):
    page.goto(base, wait_until="load"); page.wait_for_timeout(500)
    box = page.locator("#hubSearch")
    check(box.count() == 1, "[hub search] search box is on the hub")
    box.click(); box.fill("party"); page.wait_for_timeout(1500)
    check(page.locator("#hubResults li[role=option]").count() >= 1, "[hub search] typing 'party' lists the Party page")
    box.press("ArrowDown")
    check(page.locator("#hubResults li[aria-selected=true]").count() == 1, "[hub search] arrow keys select a result")
    box.press("Escape")
    check(page.locator("#hubResults").is_hidden(), "[hub search] Escape clears the results")
    page.keyboard.press("/")
    check(page.evaluate("document.activeElement.id") == "hubSearch", "[hub search] / focuses the box")

    # ---------- Party: loot and coins (site/loot.js) ----------
    page.goto(base + "party.html", wait_until="load"); page.wait_for_timeout(500)
    page.evaluate("localStorage.removeItem('dnd.party.loot')"); page.reload(wait_until="load"); page.wait_for_timeout(300)
    check(page.locator("#loot h2").count() == 1, "[loot] the Party page has a Loot and coins section")
    m = page.evaluate("""() => { const L = window.DndLoot; return {
        p: L.parse('120 gp, 35sp 4 pp'), half: L.parse('2.5 gp'), bare: L.parse('7'),
        take: L.take({pp: 1, gp: 0, ep: 0, sp: 0, cp: 0}, 1), short: L.take({pp: 0, gp: 1, ep: 0, sp: 0, cp: 0}, 101),
        few: L.fewest(1234) }; }""")
    check(m["p"] == {"gp": 120, "sp": 35, "pp": 4}, "[loot] '120 gp, 35sp 4 pp' parses to coins (got %r)" % m["p"])
    check(m["half"] == {"gp": 2, "sp": 5}, "[loot] '2.5 gp' parses to 2 gp 5 sp (got %r)" % m["half"])
    check(m["bare"] == {"gp": 7}, "[loot] a bare number is gold")
    check(m["take"] == {"pp": 0, "gp": 9, "ep": 0, "sp": 9, "cp": 9}, "[loot] spending 1 cp from 1 pp makes change (got %r)" % m["take"])
    check(m["short"] is None, "[loot] spending more than the purse holds is refused")
    check(m["few"] == {"gp": 12, "sp": 3, "cp": 4}, "[loot] 1234 cp is 12 gp 3 sp 4 cp")
    page.fill("#ltHaulIn", "103 gp 4 sp"); page.click("#ltHaul button[type=submit]"); page.wait_for_timeout(200)
    check(page.input_value("#ltCgp") == "103" and page.input_value("#ltCsp") == "4", "[loot] adding a haul fills the purse")
    page.fill("#ltN", "4"); page.dispatch_event("#ltN", "change"); page.wait_for_timeout(100)
    check("25 gp, 8 sp, 5 cp" in page.inner_text("#ltSplit"), "[loot] 103 gp 4 sp splits four ways as 25 gp 8 sp 5 cp (got %r)" % page.inner_text("#ltSplit")[:80])
    page.click("button[data-lt=pay]"); page.wait_for_timeout(200)
    check(page.input_value("#ltCgp") == "0" and page.input_value("#ltCsp") == "0" and page.input_value("#ltCcp") == "0", "[loot] paying out four shares empties an evenly divided purse")
    page.fill("#ltIn", "Bag of Holding"); page.fill("#ltIv", "500"); page.click("#ltAdd button[type=submit]"); page.wait_for_timeout(200)
    check(page.locator("#ltItems tbody tr").count() == 1, "[loot] an item can be added")
    page.once("dialog", lambda d: d.accept("250 gp")); page.click("#ltItems button[data-sell]"); page.wait_for_timeout(200)
    check(page.locator("#ltItems tbody tr").count() == 0 and page.input_value("#ltCgp") == "250", "[loot] selling an item removes it and adds the price")
    page.click("#ltUndo"); page.wait_for_timeout(200)
    check(page.locator("#ltItems tbody tr").count() == 1 and page.input_value("#ltCgp") == "0", "[loot] undo brings the sold item back")
    page.evaluate("localStorage.removeItem('dnd.party.loot')")
