---
name: comic
description: This skill should be used when the user asks to "make a comic", "create a comic book about ...", "turn this topic / chapter / worksheet into a comic", "a learning comic for my kid", "redo this comic with new images", or invokes /comic. Asks a short set of intake questions (topic, audience, length, page size, art style, depth, quizzes), then writes, illustrates, letters, renders and reviews a print-ready comic book PDF on its own, with an optional answer key.
argument-hint: "<topic | file | url> [--pages N] [--lang xx]"
user-invocable: true
---

# Comic

Make a print-ready comic book on any topic. The workflow has two halves:

- **Intake** (step 1). This is the only time the user is asked anything.
- **Production** (steps 2 to 9). It runs on its own: write, illustrate, letter,
  render, check, review, fix and deliver.

The quality comes from the review loop. A comic that renders is not a finished
comic. The failures that real readers caught in earlier comics include:

- tails that pointed at a nose, at a hat or at empty air
- a caption that jumped ahead in time, so the next page seemed to go backwards
- two rulers wearing the same coat of arms
- a historical figure who appeared without any introduction
- duplicate chapter numbers
- timeline lines running through labels
- a misquoted source
- a private name left in the answer key

Every step below exists to stop one of those.

`scripts/comic.py` lives next to this file. It needs Python 3.11+ (standard
library), Chrome or Chromium, and poppler (`pdftoppm`, `pdftotext`, `pdfinfo`).
Two commands also need Pillow, so run them as
`uv run --with pillow python3 <skill-dir>/scripts/comic.py ...`.

| Command | What it does |
| --- | --- |
| `doctor` | Checks Chrome, poppler, fonts, codex, uv and magick |
| `fonts` | Downloads the four OFL fonts into `~/.cache/comic-skill/fonts` |
| `gen DIR [--only ids] [--yes] [--change "..."]` | Generates character sheets, then panel images, with Codex |
| `cutout IMG...` | Turns a figure on white into a transparent PNG (Pillow) |
| `build DIR [--debug] [--pages 2,4-5]` | Writes `build/comic.html` and `key.html` from `comic.json`. With `--pages`, it writes `partial.html` (or `partial-debug.html`) instead, and the full build stays as it was |
| `render DIR [--debug] [--pages ...]` | Builds, then prints the PDFs (`comic`, `key`, `debug` or `partial`) with Chrome |
| `check DIR` | Renders the full book, measures the laid-out pages and reports findings; exit 1 on any error |
| `pages DIR [--dpi N] [--pdf key.pdf] [--pages 2,4-5]` | Renders PDF pages to PNG in `review/pages/` at 110 dpi, or in `review/debug/` at 200 dpi for debug PDFs |
| `sheets DIR` | Bubble contact sheets: each bubble with its speaker (Pillow) |

## Project folder

Everything for one comic lives in one folder. The default is
`~/Comics/<YYYY-MM-DD>-<slug>/`, unless the user names another place.

```text
brief.md      intake answers, audience, scope, assumptions
facts.md      numbered facts with sources; the script may only use these
bible.md      characters, looks, emblem table, ages over time, voice
comic.json    the whole book: meta, style, characters, images, pages
img/          chars/<id>.png sheets, <id>.png|jpg panels, prompts/, old/
build/        comic.html, comic.pdf, key.html, key.pdf, debug.*
review/       check.json, geometry.json, pages/, sheets/, review-notes.md
```

## Workflow

### 0. Preflight

Run `doctor`. If fonts are missing, run `fonts`. Never build with a missing
font, because a fallback font changes every measurement. If `codex` is missing,
image generation needs `--provider manual` (see
[art](references/art.md#providers)). Tell the user once, in the intake.

### 1. Intake: ask, then stop asking

Ask the questions in [intake](references/intake.md) with `AskUserQuestion`. Use
two rounds at most, with up to four questions each. Always cover these:

- the topic and any source material to follow (a textbook chapter, a worksheet,
  or an existing comic to redo)
- the reader's age and the language
- the length and the page size
- the depth
- **whether quizzes are wanted**. If they are: after each chapter, one final
  test, or both, and whether an answer key is wanted
- the art style
- the guide and the protagonists
- names and personal details that must never appear

Put the recommended option first in each question.

Write `brief.md` with the answers. From here on, **ask nothing more**. Decide
anything that is still open yourself, using the defaults in intake.md, and list
each guess under `## Assumptions` in `brief.md`. Copy every private name or
detail the user mentioned into `meta.forbidden`.

### 2. Facts

Build `facts.md` from the user's sources first, then from research to fill the
gaps. Number each fact and give its source. Note the dates precisely, and quote
sources word for word. A paraphrase inside quotation marks counts as a
misquote. Add a dated list of events in order: this is the backbone of the
story. Everything the comic states must trace back to `facts.md`.

### 3. Story bible

Write `bible.md` following [story](references/story.md#the-bible). It covers:

- the guide character and the protagonists
- each character's look, written so an image model can follow it
- each character's age at each story date
- the **emblem table**: who wears which flag, sash, badge, colours or uniform.
  No two people share an emblem unless history says so.

### 4. Script

Write `comic.json` in the format given in [format](references/format.md),
following the rules in [story](references/story.md). These are the key rules:

- **Chronology.** Story time only moves forward, so put dated captions in
  order. A step back must be a real flashback, so mark it `"flashback": true`
  and say so in its text.
- **Introductions.** Introduce every named person before or as they first act.
  The guide can do this in a bubble ("Who is that? ...").
- **Layout.** One idea per panel, at most two or three bubbles per panel, and
  25 words or fewer per bubble.
- **Generated content.** Write the chapter numbers and quiz point totals as
  generated values. Never type them by hand.
- **What not to draw.** Never use an image for diagrams, maps with labels or
  timelines. Build them as text blocks.
- **Quizzes**, if wanted, follow [quiz](references/quiz.md). Every question
  needs an `answer`.
- **Bubbles.** Write the dialogue as bubbles now, with rough positions. `gen`
  reads only `meta`, `characters` and `images`, so placeholder positions are
  fine until lettering. Exact positions come in step 6.

### 5. Images

Follow [art](references/art.md):

1. Run `gen DIR`. It makes the character sheets only. Look at every sheet and
   check it against the bible: the look, the emblems and the age. Regenerate
   bad sheets with `gen DIR --only chars/<id> --force`.
2. Generate **one** panel (`gen DIR --only <id>`) and look at it.
3. Fan out with `gen DIR --yes --jobs 4`. Each image takes about a minute.
   If the number of images is limited, read
   [art](references/art.md#image-budget).
4. Look at **every** image, comparing it with its prompt and with the emblem
   table. Common faults are text in the picture, wrong or duplicated flags,
   extra limbs, anachronisms, and a character who looks different from their
   sheet. Fix a fault with `--change "..."`, or with `--force` and a sharper
   prompt.

### 6. Lettering

Place the bubbles only after the images exist. Follow
[lettering](references/lettering.md):

1. Run `render DIR --debug` and `pages DIR --pdf debug.pdf`. The images go to
   `review/debug/`. Each panel shows blue lines in **image**
   fractions (for `to`) and orange ticks in **panel** fractions (for `x`, `y`
   and `w`).
2. For each bubble, read the speaker's mouth off the blue lines and set `to`
   just outside the head, on the mouth side. Because `to` is tied to the
   picture, later changes to the crop or the row heights do not move it off
   the mouth.
3. Put the bubble in a calm area near the speaker, not over a face.
4. Order the bubbles left to right, top to bottom.

### 7. Render and check

Run `check DIR`, which renders first, and loop until it reports **0 errors**.
Then deal with each warning: fix it, or write down why it stays. `check`
covers:

- tails: inside the bubble, stopping short, crossing other text, or ending
  outside the panel
- text overflow, overlaps, panel borders and page edges
- the minimum font size, missing images or fonts, and characters the fonts
  lack
- panels that crop away most of their image, and linked bubbles that are not
  directly below or beside each other
- timeline collisions and page overflow
- chronology back-steps and characters who speak before an introduction
- forbidden strings in the PDF text and metadata, and a missing PDF title

It also prints every dated caption in reading order. Read that list. Each
finding names its place as `p<page>/<panel>/<item>`. The page counts from 1,
and the panel and item count from 0 in the order they appear in
`comic.json`.

### 8. Review: the part that makes the comic good

`check` cannot see whether a tail reaches the right mouth, whether a flag is
correct, or whether the story makes sense. Do all of the following, using the
checklist in [review](references/review.md):

1. **Tail review (mandatory, one verdict per bubble).** Run `check` first,
   then `sheets DIR`. It writes two kinds of sheet:
   - `bubbles-NN.png` shows each bubble with its speaker, so you can see who
     the tail points at. If a tile cuts the speaker off, run
     `sheets DIR --margin 120`.
   - `tails-NN.png` shows each tail end at full size, so you can see exactly
     where the tip lands and what the tail passes over.

   Read every sheet of both kinds, one image per Read and at its own size.
   Never shrink sheets or join several into one image: a tip then shrinks to a
   few pixels, and wrong tails look fine. Then write one line per bubble into
   `review/review-notes.md`, such as `p9/0/3 jules: tip in front of mouth,
   tail clear, body clear: OK`. A bubble with no verdict line has not been
   reviewed. A bubble fails when any of these is true:
   - the tip ends on hair, a hat, the top of the head, the neck or the body
   - the tip ends in empty air more than about 15pt from the face
   - the tip sits nearer to another person's face than to the speaker's
   - the tail crosses any face or hair on its way, including the speaker's
   - the bubble itself covers any part of a head: hair, forehead, eyes, nose,
     mouth or chin. This applies to every head, not only the speaker's.
     A tip in the right place does not make up for a bubble on the face.

   To fix a tail, move the bubble, not only `to`. The tail leaves the bubble
   about 50pt in from a corner, so put the bubble on the speaker's mouth side.
   Then the tail can reach the mouth without crossing the head. After the fix,
   run `check` and `sheets` again and read the changed tiles again.
2. **Page by page.** Run `pages DIR` and look at every page at 110 dpi or more,
   one page per Read. Never join pages into a strip: at that size a caption
   over a chin or a bubble over a forehead is invisible. Check each page
   against the full checklist: story and flow, facts, drawings, emblems,
   lettering, numbering and quizzes. Look at the answer key too.

   **Face check (mandatory, one verdict per panel).** For every panel with a
   picture, name each caption, box and bubble, and say whether it touches a
   head. Write the result as one line per panel, such as `p15/0: caption in
   sky, clear: OK`. Any caption or bubble that covers part of a head fails,
   including faces in a crowd that a reader would notice. Move it into sky,
   wall, floor or another calm area. If the picture has no such area, change
   `pos` or the row height to make one.
3. **Fresh eyes.** Start a reviewer subagent with no shared context. Give it
   the page PNGs, `facts.md` and `brief.md`, and the brief in review.md. Give it
   only the pages, never your own conclusions. If no subagent tool exists, do a
   second full pass yourself in the reviewer's order.
4. Write every finding into `review/review-notes.md`, fix it, and go back to
   step 7.

**Stale-render rule:** any edit invalidates the review of the pages it touches.
The last review pass must read the **final** PDFs that you deliver, not an
earlier render. Re-run `pages` and `sheets` after the last fix, and look again
at every changed page.

### 9. Deliver

1. Copy `build/comic.pdf` (and `key.pdf`) to where the user wants them. Give
   them descriptive names, such as `<Title>.pdf` and `<Title>-Answers.pdf`.
2. Confirm that `check` passed on the final files. That check covers the title
   metadata, the absence of an author and the forbidden strings.
3. Report briefly:
   - what the comic covers, and how many pages and quizzes it has
   - the assumptions you made
   - open decisions the user may want to change, each with your
     recommendation
   - anything you chose to leave as it is

## Redoing an existing comic

The user may want to redo an existing comic with new images. In that case,
take its text from `pdftotext -layout` and keep the content, unless the user
asks for changes. Rebuild every page in `comic.json` rather than patching the
old PDF. Rebuilt pages have a real text layer, and they avoid the seams that
patches leave. While doing this, fix the old comic's own errors: duplicate
numbering, back-steps in time, and labels on lines. Report each fix you made
that the user did not ask for.
