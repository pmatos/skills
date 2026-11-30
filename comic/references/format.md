# comic.json format

One JSON file describes the whole book. Positions are fractions from 0 to 1,
measured from a top-left corner:

- an item's `x`, `y` and `w` are fractions of its **panel**
- a bubble's `to` is a fraction of the panel's **whole image**, uncropped, so
  it stays on the mouth when the crop changes. In a panel without an image,
  `to` is a panel fraction too
- page-level items use fractions of the whole **page** for everything

Font sizes are in pt. `comic.py build` validates the
file and names every problem it finds.

## Top level

```json
{
  "meta": { ... },
  "style": "art style preamble used in every image prompt",
  "characters": [ ... ],
  "images": [ ... ],
  "pages": [ ... ]
}
```

## meta

| Key | Meaning |
| --- | --- |
| `title` | Required. Becomes the PDF title, and is checked |
| `language` | ISO code, used for `<html lang>` |
| `page_size` | `"A4"` (default), `"Letter"`, `"A5"`, or `[w, h]` in pt |
| `forbidden` | Strings that must not appear in the PDF text or metadata (private names, family details, test dates) |
| `author` | Leave it out, unless the user wants an author in the metadata |
| `labels` | Words for the generated text, in the comic's language: `chapter`, `points`, `true`, `false`, `key_title`, `total`, `your_points` |
| `theme` | Colour and size overrides: `paper`, `ink`, `accent`, `caption`, `badge`, `quiz_paper`, `margin`, `gutter`, `min_font_pt`, `bubble_font_pt`, `caption_font_pt` |
| `key_notes` | Bullet points at the top of the answer key |
| `page_numbers` | Default `true`. The cover is never numbered |
| `start_number` | The number of the first page, default 1. The cover counts but shows no number |

Spanish example:

```json
"labels": {"chapter": "Capítulo", "points": "pts", "true": "V", "false": "F",
           "key_title": "Soluciones", "total": "Total", "your_points": "Mis puntos"}
```

## characters

```json
{"id": "ada", "name": "Ada",
 "sheet_prompt": "11-year-old girl, curly red hair in two puffs, green dress with white collar, brown boots",
 "sheet_size": "landscape"}
```

`gen` makes `img/chars/<id>.png` from `sheet_prompt` and attaches it to every
image that lists the id in `refs`. `name` is used by the introduction check. A
bubble's `speaker` is a character id, or `"extra"` for an unnamed person.

## images

```json
{"id": "p03a", "size": "landscape", "refs": ["ada", "guide"],
 "calm": "upper 35%",
 "prompt": "Scene: ... who stands where (LEFT/CENTER/RIGHT), what they do, faces turned toward ..., period details, the emblem rule ..."}
```

| Key | Meaning |
| --- | --- |
| `size` | `landscape` (1536×1024), `square`, or `portrait` (1024×1536). Match the panel's shape |
| `refs` | Character ids whose sheets are attached |
| `calm` | The area kept free for lettering, such as `"upper 35%"` or `"left third"` |
| `cutout` | `true` for a single figure on white, for use as a transparent cutout (run `cutout` afterwards) |

## pages

Each page has a `kind`: `cover`, `comic` (the default), `text` or `quiz`.

While you write the script (step 4), bubbles can have rough positions. `gen`
only reads `meta`, `characters` and `images`. Exact `x`, `y`, `w` and `to`
come in lettering (step 6), once the images exist. `build` and `render` need
every bubble to have a position.

### cover and comic pages

```json
{"header": {"chapter": true, "title": "Paris in Crisis", "period": "1788"},
 "rows": [
   {"h": 1.2, "panels": [
      {"img": "p03a", "w": 2, "pos": "50% 40%", "items": [ ... ]},
      {"img": "p03b", "w": 1, "items": [ ... ]}]},
   {"h": 1, "panels": [{"img": "p03c", "items": [ ... ]}]}
 ]}
```

- `rows` stack from top to bottom. `h` is a row's relative height, and `w` is
  a panel's relative width within its row.
- `pos` is the CSS `object-position` used when the image is cropped to the
  panel, written as two percentages (`"50% 40%"`). Use it to keep faces in
  view. `check` warns when a panel shows less than 60% of its image. Then pick
  an image `size` that matches the panel's shape, or change the row heights.
- A panel without `img` is a text panel. `bg` sets its colour (default white).
  Use text panels for a summary strip, a "Remember:" box, or a page with few
  images.
- The same image may appear in two panels with different `pos` crops. This is
  useful when the image budget is small.
- `header.chapter: true` numbers chapters automatically (1, 2, 3, ...). Never
  type a chapter number. Use `header.badge` for a badge without a number, such
  as "The End". A `header.period` with a year counts in the chronology check.
- A cover has one row with one panel and no header. Put the title in it as a
  `label` item with a large `size`, and centre it with `"anchor": "center",
  "x": 0.5`.

### items inside a panel

| type | Keys | Notes |
| --- | --- | --- |
| `caption` | `text, x, y, w, look, date, flashback` | `look`: `yellow` (narration, `caption_font_pt`), `dark` (place and date heading, display font at 12pt), `white` (info). `date: "1806-01-01"` sharpens the chronology check. `flashback: true` exempts a caption you deliberately set earlier in time |
| `bubble` | `text, x, y, w, to, speaker, kind, link, tailless` | `to: [fx, fy]` is where the tail ends, just outside the speaker's mouth, given as **fractions of the whole image** (not of the panel), so it stays on the mouth when the crop changes. `kind`: `speech`, `shout` (display font, 12.5pt), `thought` (handwriting, 11pt), `whisper`. `link: true` continues the previous bubble of the same speaker. It needs no `to`, and it must sit directly below or beside that bubble. `tailless: true` only for an off-panel voice the caption explains |
| `box` | `text, x, y, w` | A white info box: facts, quotes, "Did you know?" |
| `label` | `text, x, y, size, rot` | A sign or object label in the display font, or the cover title |
| `sfx` | `text, x, y, size, rot` | A sound effect (BOOM!) |
| `cutout` | `img, x, y, w, h, flip` | A transparent PNG from `img/<id>.png` |

Options shared by all text items:

| Key | Meaning |
| --- | --- |
| `anchor` | `left` (default), `center` or `right`: which point of the item `x` names. Use `center` with `x: 0.5` to centre a cover title |
| `size` | Font size in pt, overriding the default |
| `color` | Text colour |
| `style` | Extra CSS appended to the item, as a last resort |

Leave out `w` on a dark caption so it shrinks to fit its text. With `w`, the
dark bar runs the full width.

Text markup: `<r>…</r>` for the accent colour (key terms), `<b>`, `<i>`, and
`//` for a line break. Every other `<` is printed literally. Text on comic
pages is already bold, so use `<r>` to stress a word there. `<b>` only shows on
text pages, quiz pages and the key.

`check` reports any character that the fonts lack, because it would print in
a fallback font. The bundled fonts cover Latin letters with accents, „ “ ” ‘ ’
« » – — … · × •, but not arrows (→), ticks (✔ ✓), crosses (✘ ✗) or circles
(○ ●). Write "=", ":" or "–" instead of an arrow. For a language in another
script, see [art](art.md#fonts-for-other-scripts).

Page-level `items` use the same types with fractions of the whole page. Use them
rarely.

### text pages

```json
{"kind": "text", "header": {"badge": "The End", "title": "What remains"},
 "blocks": [
   {"type": "heading", "text": "..."},
   {"type": "paragraph", "text": "..."},
   {"type": "cards", "columns": 3, "cards": [{"title": "...", "text": "...", "color": "#e9f6ec"}]},
   {"type": "note", "img": "guide_t", "text": "<b>Guide:</b> ..."},
   {"type": "list", "items": ["...", "..."]},
   {"type": "figure", "img": "p20a", "height": 180, "pos": "50% 40%"},
   {"type": "timeline", "title": "At a glance", "height": 190,
    "events": [{"year": 1969, "label": "1969 Moon landing//Apollo 11", "color": "#c0262d"}]},
   {"type": "score"}
 ]}
```

Blocks flow from top to bottom. If they do not fit, `check` reports page
overflow. The timeline lays out its labels itself, so that no label touches
another label or a connector line. If it cannot, `check` reports the unplaced
labels.

### quiz pages

```json
{"kind": "quiz", "title": "Check 2: Race to the Moon", "short": "Check 2",
 "intro": "No peeking! Then compare with the answer key.", "icon": "STOP",
 "score_summary": false,
 "questions": [
   {"type": "order", "points": 6, "prompt": "Put the events in order (1–6).", "items": ["...", "..."], "answer": ["1. ...", "2. ..."]},
   {"type": "mc", "points": 4, "prompt": "Tick the four correct answers.", "options": ["..."], "answer": ["...", "..."]},
   {"type": "truefalse", "points": 5, "prompt": "True or false?", "statements": ["..."], "answer": [false, true, true, false, true]},
   {"type": "match", "points": 4, "prompt": "Who said it?", "left": ["..."], "right": ["..."], "answer": ["quote = person", "..."]},
   {"type": "fill", "points": 4, "prompt": "Fill in the gaps.", "text": "The ___ landed on the ___ in 1969.", "answer": ["Eagle", "Moon"]},
   {"type": "table", "points": 3, "prompt": "Complete the table.", "headers": ["Power", "What it does"], "rows": [["Legislative", ""], ["", "carries out laws"]], "answer": "makes laws · Executive"},
   {"type": "short", "points": 2, "prompt": "Explain in one sentence ...", "lines": 2, "answer": "..."}
 ]}
```

- Totals are computed from `points`, so never write a total by hand.
- An empty string in a `table` row prints an answer line.
- `score_summary: true` (on the final test, when there is more than one quiz)
  adds a "My points" line with every quiz's computed total. A `score` block on
  a text page does the same. `no_score: true` leaves a quiz out of that line.
- The key prints each question's prompt above its answer. For `truefalse`, it
  lists each statement with the true or false label.
- Every question needs an `answer`. The answer key is generated from these
  answers into `build/key.html` and `key.pdf`.
