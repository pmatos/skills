// Browser helpers for Shopify shops such as Edikted. Paste into the JavaScript tool on
// the shop's own page, after the shop has set the right country and currency. Results
// are kept in localStorage, so a reload or a new tab of the same shop loses nothing.

// Search one query. Returns handle, title and price in the shop's active currency.
window.ssearch = async (q, n = 10) => {
  const u = `/search/suggest.json?q=${encodeURIComponent(q)}&resources[type]=product&resources[limit]=${n}`;
  const r = await fetch(u, { credentials: 'include' });
  if (r.status !== 200) throw new Error('HTTP ' + r.status + ' for ' + q);
  const j = await r.json();
  return j.resources.results.products.map((p) => ({ handle: p.handle, title: p.title, price: p.price }));
};

// Reads one product: every variant with its size, stock and price, plus image URLs and
// the description text, which holds the material.
window.sproduct = async (handle) => {
  const r = await fetch(`/products/${handle}.js`, { credentials: 'include' });
  if (r.status !== 200) return { handle, err: 'HTTP ' + r.status };
  const d = await r.json();
  const txt = new DOMParser().parseFromString(d.description || '', 'text/html').body.textContent;
  return {
    handle, title: d.title, type: d.type, vendor: d.vendor,
    variants: d.variants.map((v) => ({ title: v.title, size: v.option2 || v.option1, available: v.available, price: v.price / 100 })),
    imgs: d.images.slice(0, 4).map((i) => 'https:' + i.split('?')[0]),
    text: txt.replace(/\s+/g, ' ').trim().slice(0, 400),
  };
};

// Runs many searches and product reads in the background, one at a time with a pause.
// Call sresults() later; sbusy is true while a run is going.
window.srunAll = (queries, sizes, n = 10, pauseMs = 1200) => {
  if (window.sbusy) return 'a run is still going; call sresults() later';
  const key = 'lookbook-s:' + location.host;
  const got = JSON.parse(localStorage.getItem(key) || '{}');
  const want = new Set(sizes.map(String));
  window.sbusy = true;
  (async () => {
    try {
      for (const q of queries) {
        let hits = [];
        try { hits = await window.ssearch(q, n); } catch (e) { continue; }
        for (const h of hits) {
          if (got[h.handle]) continue;
          const p = await window.sproduct(h.handle);
          if (!p.err) p.ok = p.variants.filter((v) => v.available && want.has(String(v.size).trim()));
          p.query = q;
          got[h.handle] = p;
          localStorage.setItem(key, JSON.stringify(got));
          await new Promise((res) => setTimeout(res, pauseMs));
        }
      }
    } finally { window.sbusy = false; }
  })();
  return queries.length + ' searches queued';
};

window.sresults = () => JSON.parse(localStorage.getItem('lookbook-s:' + location.host) || '{}');
