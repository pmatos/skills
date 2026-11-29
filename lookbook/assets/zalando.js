// Paste into the browser's JavaScript tool on a Zalando page (any country domain).
// Defines the helpers listed in references/zalando.md. Results are kept in
// localStorage under "lookbook-z:", so a long background run survives tool timeouts.

// The CDN path after /spp-media-p1/, without the query string: the items.tsv `img` column.
window.zimg = (url) => ((url || '').split('/spp-media-p1/')[1] || '').split('?')[0];

window.zsearch = async (path, n = 24) => {
  const r = await fetch(path, { credentials: 'include' });
  if (r.status !== 200) throw new Error('HTTP ' + r.status + ' for ' + path);
  const d = new DOMParser().parseFromString(await r.text(), 'text/html');
  const out = [];
  d.querySelectorAll('article').forEach((a) => {
    const l = a.querySelector('a[href*=".html"]');
    if (!l) return;
    const img = a.querySelector('img');
    out.push({
      slug: new URL(l.getAttribute('href'), location.origin).pathname.slice(1),
      text: (a.textContent || '').replace(/\s+/g, ' ').replace(/heart_outlined|Premium delivery/g, '').trim().slice(0, 170),
      img: zimg(img && img.getAttribute('src')),
    });
  });
  return out.slice(0, n);
};

// Product pages render their data client-side, so read them in a hidden same-origin iframe.
window.zproduct = (slug) => new Promise((res) => {
  const f = document.createElement('iframe');
  f.style.cssText = 'position:fixed;left:-3000px;width:1200px;height:900px';
  const done = (v) => { f.remove(); res(v); };
  const to = setTimeout(() => done({ slug, err: 'timeout' }), 25000);
  f.onload = () => setTimeout(() => {
    clearTimeout(to);
    try {
      const d = f.contentDocument;
      let pg = null;
      d.querySelectorAll('script[type="application/ld+json"]').forEach((s) => {
        try {
          const j = JSON.parse(s.textContent);
          (Array.isArray(j) ? j : [j]).forEach((x) => { if (x && x.hasVariant) pg = x; });
        } catch (e) { /* not product data */ }
      });
      if (!pg) return done({ slug, err: 'no product data (blocked, rate-limited or not a product page)' });
      const variants = pg.hasVariant.map((v) => {
        const o = Array.isArray(v.offers) ? v.offers[0] : v.offers;
        return { size: v.size || v.name || '', inStock: /InStock/.test((o && o.availability) || ''), price: o && o.price };
      });
      // Detail panels are collapsed, so innerText is empty; textContent still has the text.
      const clean = (el) => el.textContent.replace(/\s+/g, ' ').trim();
      const details = [];
      d.querySelectorAll('dt').forEach((dt) => {
        const dd = dt.nextElementSibling;
        if (dd) details.push(clean(dt).replace(/:$/, '') + ': ' + clean(dd));
      });
      const imgs = (Array.isArray(pg.image) ? pg.image : [pg.image]).filter(Boolean).slice(0, 4);
      done({
        slug, brand: pg.brand && pg.brand.name, name: pg.name, colour: pg.color,
        inStock: variants.filter((v) => v.inStock).map((v) => v.size), variants, details: details.slice(0, 16), imgs,
      });
    } catch (e) { done({ slug, err: String(e) }); }
  }, 3500);
  f.src = '/' + slug;
  document.body.appendChild(f);
});

// Reads products one at a time with a pause; parallel reads trigger HTTP 429.
window.zverifyAll = (slugs, pauseMs = 2500) => {
  if (window.zbusy) return 'a run is still going; call zresults() later';
  const key = 'lookbook-z:products';
  const got = JSON.parse(localStorage.getItem(key) || '{}');
  window.zbusy = true;
  localStorage.removeItem(key + ':done');
  window.zjob = (async () => {
    try {
      for (const s of slugs) {
        if (got[s] && !got[s].err) continue;
        got[s] = await window.zproduct(s);
        localStorage.setItem(key, JSON.stringify(got));
        await new Promise((r) => setTimeout(r, pauseMs));
      }
      localStorage.setItem(key + ':done', '1');
    } finally {
      window.zbusy = false;
    }
  })();
  return slugs.length + ' queued';
};

window.zresults = () => JSON.parse(localStorage.getItem('lookbook-z:products') || '{}');

// Runs many [name, path] searches one at a time in the background.
window.zsearchAll = (queries, n = 12, pauseMs = 1500) => {
  if (window.zsbusy) return 'a search run is still going; call zsearches() later';
  const key = 'lookbook-z:search';
  const got = JSON.parse(localStorage.getItem(key) || '{}');
  window.zsbusy = true;
  (async () => {
    try {
      for (const [name, path] of queries) {
        try {
          got[name] = await window.zsearch(path, n);
        } catch (e) {
          got[name] = [{ slug: '', text: String(e), img: '' }];
        }
        localStorage.setItem(key, JSON.stringify(got));
        await new Promise((r) => setTimeout(r, pauseMs));
      }
    } finally {
      window.zsbusy = false;
    }
  })();
  return queries.length + ' searches queued';
};

window.zsearches = () => JSON.parse(localStorage.getItem('lookbook-z:search') || '{}');

// The JavaScript tool returns only about 1,000 characters, so long output goes into the
// page as plain text, where the page-text tool reads it in full. Product iframes stay.
window.zshow = (text) => {
  let p = document.getElementById('lookbook-z-out');
  if (!p) {
    [...document.body.children].forEach((c) => { if (c.tagName !== 'IFRAME') c.remove(); });
    p = document.createElement('pre');
    p.id = 'lookbook-z-out';
    p.style.cssText = 'white-space:pre-wrap;font:12px monospace';
    document.body.appendChild(p);
  }
  p.textContent = text;
  return text.length + ' characters shown';
};

// One line per stored product: the wanted sizes in stock, each with its own price, and
// the image paths. A card that says "From" shows the cheapest size, not the one to order.
window.zreport = (sizes) => {
  const want = new Set(sizes.map(String));
  return window.zshow(Object.entries(window.zresults()).map(([slug, p]) => {
    if (p.err) return slug + '\tERR ' + p.err;
    const ok = p.variants.filter((v) => v.inStock && want.has(String(v.size).trim()));
    return [slug, p.brand, p.name, p.colour, ok.map((v) => v.size + '=' + v.price).join(' ') || 'NOT IN SIZE',
      (p.details || []).filter((d) => /material|fit/i.test(d)).join('; '), p.imgs.map(zimg).join(' ')].join('\t');
  }).join('\n'));
};

// Shows a grid of [label, img path] pairs over the page, for a screenshot.
window.zgrid = (cards, cols = 8) => {
  let g = document.getElementById('lookbook-z-grid');
  if (!g) {
    g = document.createElement('div');
    g.id = 'lookbook-z-grid';
    document.body.prepend(g);
  }
  g.style.cssText = `display:grid;grid-template-columns:repeat(${cols},1fr);gap:4px;background:#fff;position:relative;z-index:99999`;
  g.innerHTML = cards.map(([label, img]) => '<div style="font:11px sans-serif;text-align:center">'
    + `<img src="https://img01.ztat.net/article/spp-media-p1/${img}?imwidth=300" style="width:100%;height:190px;object-fit:contain;background:#f4f4f4">`
    + `<div>${String(label).replace(/</g, '&lt;')}</div></div>`).join('');
  window.scrollTo(0, 0);
  return cards.length + ' cards';
};
