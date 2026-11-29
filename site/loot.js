/* D&D Toolbox: Loot and coins (party.html#loot), v1.0.
 * The party's shared purse, the treasure it carries, and a fair split of the coins.
 *   'dnd.party.loot' = { v: 1, coins: { pp, gp, ep, sp, cp }, items: [{ id, n, q, v, who }], log: [{ t, s }], prev }
 *   v = value of one item in gp (or null); who = holder's character id, '' = the party; prev = state before the
 *   last change (one step of undo).
 * Coin rates and weight are the same in SRD 5.1 and 5.2: 1 pp = 10 gp, 1 gp = 2 ep = 10 sp = 100 cp, 50 coins = 1 lb.
 * Selling uses the SRD's usual rate for equipment, half its cost; the price can be changed before selling.
 * Reads the party list (window.DndParty, party.js) and never writes to it or to any character.
 */
(function () {
  var C = window.DndChar, P = window.DndParty; if (!C || !P) return;
  var G = window.DND_DATA; if (!G) { if (window.console) console.error('game-data.js did not load'); return; }   // game facts: data-src/*.json, built by tools/build_data.py
  var main = document.getElementById('party'); if (!main) return;
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var int = function (v, lo, hi) { if (v == null || v === '') return null; v = Math.round(Number(v)); if (!isFinite(v)) return null; return Math.max(lo, Math.min(hi, v)); };
  var KEY = 'dnd.party.loot', MAXC = 9999999;
  var DEN = G.rules.coins.order, CP = G.rules.coins.cp;
  var NAME = G.rules.coins.name;

  // ---------- coin maths (all in copper) ----------
  function value(c) { return DEN.reduce(function (t, d) { return t + (c[d] || 0) * CP[d]; }, 0); }
  function count(c) { return DEN.reduce(function (t, d) { return t + (c[d] || 0); }, 0); }
  function fewest(cp, dens) {   // cp as the fewest coins of the given denominations (largest first)
    var o = {}; (dens || ['gp', 'sp', 'cp']).forEach(function (d) { o[d] = Math.floor(cp / CP[d]); cp -= o[d] * CP[d]; }); return o;
  }
  function take(c, cp) {   // the purse after paying cp: keep the big coins, break only what must be broken
    var rem = value(c) - cp; if (rem < 0) return null;
    var o = {}; DEN.forEach(function (d) { o[d] = Math.min(c[d] || 0, Math.floor(rem / CP[d])); rem -= o[d] * CP[d]; });
    if (rem) { var ch = fewest(rem); DEN.forEach(function (d) { o[d] += ch[d] || 0; }); }   // change, as gold, silver and copper
    return o;
  }
  function add(c, d) { var o = {}; DEN.forEach(function (k) { o[k] = Math.min(MAXC, (c[k] || 0) + (d[k] || 0)); }); return o; }
  function coinText(c, empty) {
    var parts = DEN.filter(function (d) { return c[d]; }).map(function (d) { return c[d].toLocaleString() + ' ' + d; });
    return parts.length ? parts.join(', ') : (empty == null ? 'nothing' : empty);
  }
  function gpText(cp) { var g = cp / 100; return (Math.round(g * 100) / 100).toLocaleString(undefined, { maximumFractionDigits: 2 }) + ' gp'; }
  function lbText(n) { var lb = n / 50; return lb < 0.1 && n ? 'under 0.1 lb' : (Math.round(lb * 10) / 10).toLocaleString() + ' lb'; }
  function parse(t) {   // "120 gp, 35sp 4 pp" -> { gp: 120, sp: 35, pp: 4 }; a bare number counts as gold
    var o = {}, any = false, s = String(t || '').toLowerCase().replace(/,(?=\d{3}\b)/g, '');
    s.replace(/(\d+(?:\.\d+)?)\s*(pp|gp|ep|sp|cp|platinum|gold|electrum|silver|copper)?\b/g, function (_, n, d) {
      d = d ? (d.length === 2 ? d : DEN.filter(function (k) { return NAME[k] === d; })[0]) : 'gp';
      var cp = Math.round(Number(n) * CP[d]); if (!cp) return '';
      var f = fewest(cp, ['pp', 'gp', 'sp', 'cp'].slice(Math.max(0, ['pp', 'gp', 'sp', 'cp'].indexOf(d))));   // "2.5 gp" -> 2 gp 5 sp (never electrum as change)
      DEN.forEach(function (k) { if (f[k]) { o[k] = (o[k] || 0) + f[k]; any = true; } });
      return '';
    });
    return any ? o : null;
  }

  // ---------- state ----------
  function blank() { return { v: 1, coins: { pp: 0, gp: 0, ep: 0, sp: 0, cp: 0 }, items: [], log: [], prev: null }; }
  function clean(d) {
    var o = blank(); if (!d || typeof d !== 'object') return o;
    DEN.forEach(function (k) { o.coins[k] = int(d.coins && d.coins[k], 0, MAXC) || 0; });
    o.items = (Array.isArray(d.items) ? d.items : []).filter(function (x) { return x && x.n; }).slice(0, 200).map(function (x) {
      var v = x.v == null || x.v === '' ? null : Number(x.v);
      return { id: String(x.id || Math.random().toString(36).slice(2, 9)).slice(0, 12), n: String(x.n).slice(0, 80), q: int(x.q, 1, 9999) || 1, v: isFinite(v) && v >= 0 ? Math.round(v * 100) / 100 : null, who: String(x.who || '').slice(0, 40) };
    });
    o.log = (Array.isArray(d.log) ? d.log : []).filter(function (x) { return x && x.s; }).slice(0, 30).map(function (x) { return { t: Number(x.t) || 0, s: String(x.s).slice(0, 200) }; });
    o.prev = d.prev && typeof d.prev === 'object' ? d.prev : null;
    return o;
  }
  function read() { try { return clean(JSON.parse(localStorage.getItem(KEY) || 'null')); } catch (e) { return blank(); } }
  var S = read(), saveOk = true;
  function write() { try { localStorage.setItem(KEY, JSON.stringify(S)); saveOk = true; } catch (e) { saveOk = false; } }
  function change(what, fn) {   // every change: snapshot for undo, apply, log, save, redraw
    var before = JSON.parse(JSON.stringify(S)); before.prev = null;
    fn(S); S.prev = before;
    S.log.unshift({ t: Date.now(), s: what }); S.log = S.log.slice(0, 30);
    write(); draw(); say(what);
  }
  window.addEventListener('storage', function (e) { if (e.key === KEY) { S = read(); draw(); } });

  // ---------- page ----------
  var sec = document.createElement('section');
  sec.className = 'pt-loot'; sec.id = 'loot'; sec.setAttribute('aria-labelledby', 'ltH');
  sec.innerHTML =
    '<h2 id="ltH">Loot and coins</h2>' +
    '<p class="pt-intro">The party\'s shared purse and the treasure it carries, with an even split of the coins. Stored in this browser only: whoever keeps the party\'s books keeps it here.</p>' +
    '<div class="pt-grid">' +
    '<section class="sh-card" aria-labelledby="ltPurseH"><div class="sh-ch"><h3 id="ltPurseH">Party purse</h3></div>' +
      '<div class="lt-coins" id="ltCoins"></div>' +
      '<p class="lt-tot" id="ltTot" aria-live="polite"></p>' +
      '<form class="lt-haul" id="ltHaul" autocomplete="off"><label for="ltHaulIn">Add or spend coins</label>' +
      '<input id="ltHaulIn" type="text" inputmode="text" placeholder="e.g. 120 gp 35 sp 4 pp" aria-describedby="ltHaulHelp">' +
      '<input id="ltWhy" type="text" placeholder="What for (optional)" aria-label="What for (optional)" maxlength="60">' +
      '<div class="lt-row"><button type="submit" class="btn primary" data-lt="found">Add to purse</button><button type="button" class="btn" data-lt="spend">Spend</button></div>' +
      '<p class="small muted" id="ltHaulHelp">Write amounts with pp, gp, ep, sp or cp. A plain number is gold. Spending makes change from bigger coins when it has to.</p></form>' +
    '</section>' +
    '<section class="sh-card" aria-labelledby="ltSplitH"><div class="sh-ch"><h3 id="ltSplitH">Split the coins</h3></div>' +
      '<div class="lt-split-ctl"><label for="ltN">Shares</label><input id="ltN" type="number" min="1" max="20" inputmode="numeric">' +
      '<label class="lt-chk"><input type="checkbox" id="ltKeep"> One share stays in the purse</label>' +
      '<label class="lt-chk"><input type="checkbox" id="ltPlat"> Pay in platinum too</label></div>' +
      '<div id="ltSplit" aria-live="polite"></div>' +
    '</section>' +
    '<section class="sh-card wide" aria-labelledby="ltItemsH"><div class="sh-ch"><h3 id="ltItemsH">Treasure and items</h3></div>' +
      '<div id="ltItems" data-links></div>' +
      '<form class="lt-add" id="ltAdd" autocomplete="off">' +
      '<label class="sh-vh" for="ltIn">Item</label><input id="ltIn" type="text" placeholder="Item, e.g. Bag of Holding" maxlength="80" required>' +
      '<label class="sh-vh" for="ltIq">How many</label><input id="ltIq" type="number" min="1" max="9999" value="1" inputmode="numeric" title="How many">' +
      '<label class="sh-vh" for="ltIv">Value in gp, each</label><input id="ltIv" type="number" min="0" step="0.01" inputmode="decimal" placeholder="gp each" title="Value in gp, each (optional)">' +
      '<label class="sh-vh" for="ltIw">Held by</label><select id="ltIw"></select>' +
      '<button type="submit" class="btn primary">Add item</button></form>' +
    '</section>' +
    '<section class="sh-card wide" aria-labelledby="ltLogH"><div class="sh-ch"><h3 id="ltLogH">Ledger</h3></div>' +
      '<div class="lt-row lt-tools"><button type="button" class="btn" data-lt="undo" id="ltUndo">Undo last change</button><button type="button" class="btn" data-lt="copy">Copy summary</button><button type="button" class="link danger" data-lt="clear">Clear everything</button></div>' +
      '<p class="lt-msg small" id="ltMsg" role="status"></p>' +
      '<ol class="lt-log" id="ltLog"></ol>' +
    '</section>' +
    '</div>';
  main.appendChild(sec);
  var $ = function (id) { return document.getElementById(id); };
  function say(t) { $('ltMsg').textContent = saveOk ? t : t + ' (not saved: this browser is blocking storage)'; }

  // ---------- render ----------
  var userN = null;
  function members() { return P.members(); }
  function holder(id) { var ch = id && C.get(id); return ch ? ch.name : 'Party'; }
  function shares() { var n = userN || members().length || 1; return Math.max(1, Math.min(20, n)); }
  function plan() {   // { n, each (cp), coins of one share, paid (cp), left (cp) }
    var n = shares(), keep = $('ltKeep').checked, ways = n + (keep ? 1 : 0), tot = value(S.coins);
    var each = Math.floor(tot / ways), dens = $('ltPlat').checked ? ['pp', 'gp', 'sp', 'cp'] : ['gp', 'sp', 'cp'];
    return { n: n, keep: keep, each: each, coins: fewest(each, dens), paid: each * n, left: tot - each * n };
  }
  function put(id, h) { var el = $(id); if (el.__h !== h) { el.innerHTML = h; el.__h = h; } }   // rebuild only what changed, so a click survives a redraw
  function draw() {
    var fk = document.activeElement && document.activeElement.id;
    put('ltCoins', DEN.map(function (d) {
      return '<label class="lt-coin lt-' + d + '"><span>' + d + '<small>' + NAME[d] + '</small></span><input type="number" min="0" max="' + MAXC + '" inputmode="numeric" id="ltC' + d + '" data-coin="' + d + '" value="' + (S.coins[d] || 0) + '" aria-label="' + NAME[d] + ' pieces"></label>';
    }).join(''));
    var tot = value(S.coins), carried = S.items.reduce(function (t, x) { return t + (x.v || 0) * x.q * 100; }, 0);
    put('ltTot', 'Worth <b>' + gpText(tot) + '</b> &middot; ' + count(S.coins).toLocaleString() + ' coins weigh ' + lbText(count(S.coins)) +
      (carried ? '<br><span class="muted">Items listed below: ' + gpText(carried) + ' more</span>' : ''));
    // split
    var ms = members();
    if ($('ltN') !== document.activeElement) $('ltN').value = shares();
    var p = plan();
    put('ltSplit', !tot ? '<p class="muted">The purse is empty. Add coins on the left and the split shows here.</p>' :
      !p.each ? '<p class="muted">Not enough coins for ' + p.n + ' shares of at least 1 cp.</p>' :
      '<p class="lt-each">Each share: <b>' + esc(coinText(p.coins)) + '</b> <span class="muted">(' + gpText(p.each) + ')</span></p>' +
      (ms.length && p.n === ms.length ? '<ul class="lt-who">' + ms.map(function (ch) { return '<li>' + esc(ch.name) + '</li>'; }).join('') + '</ul>' : '') +
      '<p class="small muted">' + (p.left ? 'Stays in the purse: ' + gpText(p.left) + (p.keep ? ' (the party\'s share and the odd coins)' : ' (coins that don\'t divide evenly)') + '. ' : '') + 'Paying out takes ' + gpText(p.paid) + ' from the purse and makes change where needed.</p>' +
      '<button type="button" class="btn primary" data-lt="pay">Pay out ' + p.n + ' share' + (p.n === 1 ? '' : 's') + '</button>');
    // holders
    var opts = '<option value="">Party</option>' + ms.map(function (ch) { return '<option value="' + esc(ch.id) + '">' + esc(ch.name) + '</option>'; }).join('');
    var keepW = $('ltIw').value; $('ltIw').innerHTML = opts; $('ltIw').value = ms.some(function (ch) { return ch.id === keepW; }) ? keepW : '';
    // items
    put('ltItems', !S.items.length ? '<p class="muted">No treasure yet. Add what the party finds: gems, art, magic items, the dragon\'s egg.</p>' :
      '<div class="tw"><table class="lt-tbl"><caption class="sh-vh">Treasure the party carries</caption><thead><tr><th scope="col">Item</th><th scope="col">Qty</th><th scope="col">Value</th><th scope="col">Held by</th><th scope="col"><span class="sh-vh">Actions</span></th></tr></thead><tbody>' +
      S.items.map(function (x) {
        var sel = '<select data-who="' + esc(x.id) + '" id="ltW' + esc(x.id) + '" aria-label="Who holds ' + esc(x.n) + '"><option value="">Party</option>' + ms.map(function (ch) { return '<option value="' + esc(ch.id) + '"' + (ch.id === x.who ? ' selected' : '') + '>' + esc(ch.name) + '</option>'; }).join('') +
          (x.who && !ms.some(function (ch) { return ch.id === x.who; }) ? '<option value="' + esc(x.who) + '" selected>' + esc(holder(x.who) === 'Party' ? 'Left the party' : holder(x.who)) + '</option>' : '') + '</select>';
        return '<tr><th scope="row"><span data-link="item">' + esc(x.n) + '</span></th><td class="num">' + x.q + '</td>' +
          '<td class="num">' + (x.v == null ? '<span class="muted">&ndash;</span>' : gpText(x.v * x.q * 100) + (x.q > 1 ? ' <span class="muted small">(' + gpText(x.v * 100) + ' each)</span>' : '')) + '</td>' +
          '<td>' + sel + '</td><td class="lt-acts"><button type="button" class="link" data-sell="' + esc(x.id) + '" id="ltS' + esc(x.id) + '">Sell</button> <button type="button" class="link danger" data-del="' + esc(x.id) + '" id="ltD' + esc(x.id) + '" aria-label="Remove ' + esc(x.n) + '">Remove</button></td></tr>';
      }).join('') + '</tbody></table></div>');
    // ledger
    $('ltUndo').disabled = !S.prev;
    put('ltLog', S.log.length ? S.log.map(function (e) { var d = new Date(e.t); return '<li><time datetime="' + d.toISOString() + '">' + d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) + ' ' + d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' }) + '</time> ' + esc(e.s) + '</li>'; }).join('') : '<li class="muted">Nothing recorded yet.</li>');
    if (fk && $(fk) && $(fk) !== document.activeElement) $(fk).focus();
  }

  // ---------- actions ----------
  function haul(kind) {
    var c = parse($('ltHaulIn').value), why = $('ltWhy').value.trim().slice(0, 60);
    if (!c) { say('Write an amount first, such as 25 gp or 3 pp 12 sp.'); $('ltHaulIn').focus(); return; }
    if (kind === 'spend') {
      var after = take(S.coins, value(c));
      if (!after) { say('The purse holds ' + gpText(value(S.coins)) + ', not enough to spend ' + gpText(value(c)) + '.'); return; }
      change('Spent ' + coinText(c) + (why ? ' on ' + why : '') + '.', function (s) { s.coins = after; });
    } else change('Added ' + coinText(c) + (why ? ' (' + why + ')' : '') + '.', function (s) { s.coins = add(s.coins, c); });
    $('ltHaulIn').value = ''; $('ltWhy').value = '';
  }
  sec.addEventListener('submit', function (e) {
    e.preventDefault();
    if (e.target.id === 'ltHaul') haul('found');
    if (e.target.id === 'ltAdd') {
      var n = $('ltIn').value.trim().slice(0, 80); if (!n) return;
      var q = int($('ltIq').value, 1, 9999) || 1, vv = $('ltIv').value === '' ? null : Number($('ltIv').value), who = $('ltIw').value;
      if (vv != null && !(isFinite(vv) && vv >= 0)) vv = null;
      change('Found ' + (q > 1 ? q + ' x ' : '') + n + (who ? ' (' + holder(who) + ' carries it)' : '') + '.', function (s) {
        s.items.push({ id: Math.random().toString(36).slice(2, 9), n: n, q: q, v: vv == null ? null : Math.round(vv * 100) / 100, who: who });
      });
      $('ltIn').value = ''; $('ltIq').value = 1; $('ltIv').value = ''; $('ltIn').focus();
    }
  });
  sec.addEventListener('change', function (e) {
    var t = e.target;
    if (t.dataset.coin) {
      var d = t.dataset.coin, n = int(t.value, 0, MAXC) || 0;
      if (n !== S.coins[d]) change('Set ' + NAME[d] + ' to ' + n.toLocaleString() + ' ' + d + '.', function (s) { s.coins[d] = n; });
    } else if (t.dataset.who) {
      var it = S.items.filter(function (x) { return x.id === t.dataset.who; })[0];
      if (it) change(it.n + ' given to ' + holder(t.value) + '.', function (s) { s.items.forEach(function (x) { if (x.id === it.id) x.who = t.value; }); });
    } else if (t.id === 'ltN') { userN = int(t.value, 1, 20); draw(); }
    else if (t.id === 'ltKeep' || t.id === 'ltPlat') draw();
  });
  sec.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    var a = b.dataset.lt;
    if (a === 'spend') haul('spend');
    else if (a === 'pay') {
      var p = plan(), after = p.each && take(S.coins, p.paid); if (!after) return;
      var ms = members(), named = ms.length === p.n ? ' to ' + ms.map(function (ch) { return ch.name; }).join(', ') : '';
      change('Paid out ' + p.n + ' share' + (p.n === 1 ? '' : 's') + ' of ' + coinText(p.coins) + named + '.', function (s) { s.coins = after; });
    } else if (a === 'undo') {
      if (!S.prev) return; var last = S.log[0] ? S.log[0].s : 'the last change';
      S = clean(S.prev); S.prev = null; write(); draw(); say('Undone: ' + last);
    } else if (a === 'copy') copy();
    else if (a === 'clear') {
      if (!confirm('Clear the purse, the item list and the ledger? You can undo this once.')) return;
      var keepLog = []; change('Cleared everything.', function (s) { s.coins = blank().coins; s.items = []; s.log = keepLog; });
    } else if (b.dataset.sell) {
      var it = S.items.filter(function (x) { return x.id === b.dataset.sell; })[0]; if (!it) return;
      var ask = prompt('Sell ' + (it.q > 1 ? 'all ' + it.q + ' x ' : '') + it.n + ' for how many gp in total?' + (it.v != null ? ' Half the value is the usual price for gear.' : ''), it.v != null ? String(Math.round(it.v * it.q * 50) / 100) : '');
      if (ask == null) return;
      var got = parse(ask); if (!got && !/^\s*0\s*(gp)?\s*$/i.test(ask)) { say('That price wasn\'t a number of coins.'); return; }
      got = got || {};
      change('Sold ' + (it.q > 1 ? it.q + ' x ' : '') + it.n + ' for ' + coinText(got, '0 gp') + '.', function (s) { s.items = s.items.filter(function (x) { return x.id !== it.id; }); s.coins = add(s.coins, got); });
    } else if (b.dataset.del) {
      var dl = S.items.filter(function (x) { return x.id === b.dataset.del; })[0]; if (!dl) return;
      change('Removed ' + dl.n + ' from the list.', function (s) { s.items = s.items.filter(function (x) { return x.id !== dl.id; }); });
    }
  });
  function summary() {
    var by = {}; S.items.forEach(function (x) { (by[holder(x.who)] = by[holder(x.who)] || []).push((x.q > 1 ? x.q + ' x ' : '') + x.n + (x.v != null ? ' (' + gpText(x.v * x.q * 100) + ')' : '')); });
    return ['Party purse: ' + coinText(S.coins) + ' (worth ' + gpText(value(S.coins)) + ', ' + lbText(count(S.coins)) + ')']
      .concat(Object.keys(by).map(function (k) { return k + ': ' + by[k].join('; '); })).join('\n');
  }
  function copy() {
    var t = summary(), done = function () { say('Summary copied. Paste it into the group chat.'); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(done, function () { prompt('Copy the summary:', t); });
    else prompt('Copy the summary:', t);
  }
  window.DndLoot = { parse: parse, take: take, value: value, fewest: fewest, summary: summary };   // for tests

  C.onChange(draw);
  draw();
  if (location.hash === '#loot') setTimeout(function () { sec.scrollIntoView(); }, 0);
})();
