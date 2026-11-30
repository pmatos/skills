# Finding clothes on Zalando

These notes come from a real run on `en.zalando.de`. Other country domains use the same site, but confirm each URL pattern once before relying on it.

## Access

- Use the user's own browser, for example through Claude in Chrome. Open a new tab on the shop's home page and run the JavaScript tool in it.
- Plain HTTP requests (curl, Python) to Zalando pages return HTTP 403. The image CDN `img01.ztat.net` works with plain HTTP, which is how `lookbook.py images` downloads product photos.
- Never sign in for the user, never accept cookie banners beyond the necessary ones, and never touch the cart or wishlist.

## Helpers

Paste the contents of `assets/zalando.js` into the JavaScript tool once per tab. It defines:

| Function | Use |
|---|---|
| `zsearch(path, n)` | Fetches a search or category page and returns up to `n` cards with `slug`, `text` and `img`. |
| `zsearchAll(queries)` | Runs many `[name, path]` searches one at a time in the background and stores the cards. |
| `zsearches()` | Returns everything that `zsearchAll` has stored so far. |
| `zproduct(slug)` | Fetches one product page and returns brand, name, colour, sizes in stock, details and image URLs. |
| `zverifyAll(slugs)` | Runs `zproduct` over many slugs one at a time in the background and stores the results. |
| `zresults()` | Returns everything that `zverifyAll` has stored so far. |
| `zreport(sizes)` | Lists every checked product with the wanted sizes in stock, the price of each, material, fit and image paths. |
| `zshow(text)` | Replaces the page with `text`, so that the page-text tool can read it. |
| `zgrid(cards)` | Shows `[label, img]` pairs as an image grid over the page, for a screenshot. |

`img` values are CDN paths, the same as the `img` column in `items.tsv`.

The JavaScript tool times out after about 45 seconds. Start `zsearchAll` or `zverifyAll` and return at once, then read the results later. Results are kept in localStorage, so a reload loses nothing.

The JavaScript tool also returns only about 1,000 characters. For longer output, pass the text to `zshow` (`zreport` does this) and read it with the page-text tool.

## Searching

Filter by size in the path, then add a query:

```text
/women/__size-S/?q=linen+shirt
/womens-shoes/__size-38/?q=suede+ankle+boots
/men/__size-XL/?q=merino+crew+neck
```

- Confirm that the size filter works the first time on a new domain or department: the result count should drop. If it does not, find the size filter in the page's own filter links and copy its URL shape.
- Run many small, specific searches: one per garment, colour and fabric. Broad searches return the same best-sellers again and again.
- For a premium budget, add brand names to the queries. Plain searches return mostly cheap brands.
- Trouser sizes can carry a length, such as `40xR` or `31x30`. A filter such as `/women/__size-31x30/` may return nothing, so search without it and check the sizes with `zreport`.
- A card that says "From" shows the price of the cheapest size. The price of the size to order is in `zreport`.

## Checking candidates

1. Collect candidate slugs from several searches.
2. Run `zverifyAll` over them, then `zreport` with the sizes to order. Keep a product only if the person's size is in stock. A size that is close but not listed is not in stock.
3. Read the material and fit. These matter for rules like "natural fibres only", for the season (a linen jacket in winter), and for the shape notes (slim fits).
4. Look at the images with `zgrid` and a screenshot. If screenshots time out, download the card images with `curl` from the image CDN and montage them locally. Colour names such as "dark blue" or "berry" are unreliable: an "off-white" shirt can be a polka-dot print. Write the colour you see in `items.tsv`. Some products are photographed on a model with other clothes.
5. If the product page or its reviews say that it runs small or large, write the size advice in `notes.json`, for example "M or L; runs small". Do not add size advice from general impressions of a brand.

## Recording a product

Add one row to `data/items.tsv` for each product that you use:

| Column | From |
|---|---|
| `id` | Any unique number. Keep ids stable once outfits use them. |
| `brand`, `name`, `colour` | `zproduct` result, shortened to read well. |
| `price` | The price of the size to order, from `zreport`, as a plain number. |
| `slug` | The product path without the domain or query string. |
| `img` | One image path from `zreport`. Choose a photo of the product alone or on a model. A close-up or a lifestyle photo makes a confusing panel on the product sheet. |

Then run `lookbook.py images <dir>`.

## Rate limits

Parallel page loads quickly trigger HTTP 429. Keep a pause of two to three seconds between product pages. If 429 appears, wait a few minutes and lengthen the pause. If Zalando pages stop loading in the tab while other sites load, Zalando is throttling you: wait about five minutes. A frozen tab can be closed and replaced, because results kept in localStorage are shared by every Zalando tab. `zverifyAll` skips slugs that it already read, retries the ones that came back with `err`, and refuses to start while a run is still going.
