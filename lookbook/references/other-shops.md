# Other shops

Besides Zalando, the skill can use shops built on Shopify, such as Edikted. Browse them in the user's browser, as with Zalando, and never touch the cart.

## Country and currency

Open the shop's home page first. Shopify picks the country and currency from the visitor's location, and a shop may redirect to a regional store, as edikted.com does to edikted.co.uk. Check `Shopify.country` and `Shopify.currency.active` in the JavaScript tool. Every price that the helpers read is in that active currency.

## Helpers

Paste `assets/shopify.js` into the JavaScript tool on the shop's page.

| Helper | What it does |
|---|---|
| `ssearch(query)` | Searches the shop and returns handle, title and price. |
| `sproduct(handle)` | Returns every variant with its size, stock and price, image URLs and the description, which holds the material. |
| `srunAll(queries, sizes)` | Searches and reads every hit in the background and keeps the products that have one of `sizes` in stock in `ok`. |
| `sresults()` | Returns everything that `srunAll` has stored. |

A Shopify search has no size filter, so `srunAll` reads every hit. Look at each product's first image before choosing it, as with Zalando.

## Recording a product

In `data/items.tsv`, give the full product link as `slug`, using the shop's main domain so that each visitor lands in their own regional store: `https://edikted.com/products/<handle>`. Give the full image URL from `sproduct` as `img`. The dashboard names the shop from the link.
