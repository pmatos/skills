# Art

## The style preamble

`comic.json` holds a `style` string, which is the first paragraph of every
image prompt. Describe the style by its traits only, never by naming a series
or an artist. A good preamble names five things: the line, the colour, the
character proportions, the background detail and the mood.

| Preset | Preamble |
| --- | --- |
| Clean and bright (default for ages 8–14) | Comic book panel illustration. Clean bold black ink outlines, flat bright cel-shaded colours, friendly expressive cartoon characters with big heads (about 1:4 head to body), detailed but uncluttered backgrounds true to the topic's time and place, warm and appealing for young readers. |
| Storybook | Soft painted colours with gentle texture, rounded friendly characters, warm light, calm uncluttered backgrounds. |
| Screentone | Black and white comic art with crisp ink lines, grey screentone shading, dynamic camera angles, expressive faces. |
| Retro newsprint | Bold outlines, a limited palette of four colours, visible halftone dots, slightly off-register colour printing. |

`gen` adds these rules to every prompt by itself: no text, letters, numbers,
signs, labels, speech bubbles, captions, signatures or panel borders.

## Character sheets first

- Run `gen DIR` with no `--only`. It makes only the missing character sheets
  (`img/chars/<id>.png`) and stops.
- Look at each sheet. Check the face, hair, outfit, emblem and age against the
  bible. A sheet that is wrong here is wrong in every panel.
- Every panel that shows the character lists them in `refs`, and `gen`
  attaches the sheet. Name each character in the prompt with the bible's
  short description, for example "ADA (11, red curly hair, green dress)". The
  model needs both the sheet and the words.
- Draw a character at a much later age as a separate character sheet: "Ada,
  age 30". Never trust the model to age someone.

## Writing a panel prompt

Say where everything is. Image models follow explicit layout far better than
mood words.

1. **Who, where and facing which way.** "ADA stands at the LEFT, facing
   right, pointing at the door. The BAKER stands at the RIGHT, facing her,
   arms spread." Faces should turn toward the bubble side.
2. **Space for lettering.** Set `calm` to the area the bubbles will use
   (`"upper 35%"`), and put the speakers' heads just below or beside it. A
   bubble needs calm space between the speaker's mouth and the bubble.
   Otherwise the tail crosses a face or another bubble. When three or more
   people speak, keep them small and low in the frame.
3. **Period and place details**, with the facts from `facts.md`. Add negative
   facts too: "absolutely NO flags on Great Britain".
4. **The emblem rule.** Copy the rows that apply from the emblem table, with
   "only" and "no": "Only the QUEEN wears the green sash with the silver
   lion. The duke in red wears a plain gold chain with no sash. The bishop
   wears no badge." Without this the model copies one emblem
   onto everyone.
5. **Shape.** Match `size` to the panel: wide panels are `landscape` and tall
   panels are `portrait`. Use `pos` in the panel to keep faces in view after
   the crop.

Never ask for diagrams, maps with names, charts, timelines, documents with
readable text, or signs. Build those as HTML. A prop with writing on it, such
as a sign or a book cover, gets its words from a `label` item laid over a
blank surface.

## Generation discipline

- **Test one image first.** Run `gen DIR --only <id>` and look at it before
  fanning out. One test catches a broken style preamble before 30 images
  inherit it.
- **Fan out.** Run `gen DIR --yes --jobs 4`. An image takes about one minute. Jobs are capped at 8, and each
  failed job is retried once. Images that already exist are skipped. `--force`
  regenerates them.
- `gen` checks that each output is a real PNG, writes a JPG copy for panels,
  and keeps every prompt in `img/prompts/`.
- Codex runs in its `workspace-write` sandbox with the image's folder as its
  workspace. It can read the reference sheets but write only into that folder.

## Inspect every image

Look at every generated image at full size, comparing it with its prompt and
with the emblem table. Regenerate it when any of these is true:

- there is text, a letter, a number or a fake sign in the picture
- a flag, sash, coat of arms or uniform colour is wrong, or is copied onto the
  wrong person
- the image is anachronistic: a flag that did not exist yet, a modern object,
  or a building from the wrong century
- someone has extra or missing fingers or limbs, a merged face, or a crowd
  with duplicated faces in the foreground
- a character does not match their sheet: hair, outfit, age, the guide's prop
- there is no calm area where the bubbles must go, or the speakers face away
  from it
- the composition contradicts the caption, for example "the general only
  watches" while he leads the charge

## Fixing an image

- **Small change, same picture.** Run `gen DIR --only <id> --change "the
  duke's chain is plain gold, with no green sash"`. It
  sends the current image as the reference. The old version is kept in
  `img/old/`.
- **Wrong composition.** Rewrite the prompt more explicitly, then run `gen DIR
  --only <id> --force`.
- **A tiny local defect**, such as one badge colour, can be painted over with
  Pillow on the PNG. Re-save the JPG afterwards and look at it again at page
  size.

## Cutouts

A guide who appears beside info boxes needs a few poses on a pure white
background: pointing, reading, waving. Generate each as an image with
`"cutout": true`. Then run `uv run --with pillow python3 comic.py cutout
img/<id>.png` to get `img/<id>_t.png` with a transparent background, and use
`<id>_t` in `cutout` items and `note` blocks. To make the guide face the other
way, use `flip: true`.

## Image budget

Every image is one generation, and so is every retry, `--change` and
`--force`. When the user or the setting limits the number of images, cut it
like this:

- use fewer panels, with one strong image per page
- reuse an image in a second panel with a different `pos` crop
- use text panels (no `img`) for summaries
- run `--retries 0`

## Fonts for other scripts

The bundled fonts cover Latin letters only. For Greek, Cyrillic, Arabic, CJK
and other scripts, set `meta.fonts` to font files that cover the script, for
example from the Noto family:

```json
"fonts": {"body": "~/fonts/NotoSansJP-Bold.ttf", "display": "~/fonts/DelaGothicOne-Regular.ttf", "hand": "~/fonts/KleeOne-Regular.ttf"}
```

Each role replaces one bundled font. `body` covers all running text, `display`
covers titles, badges, shouts, sound effects and dark captions, and `hand`
covers thought bubbles. `check` tests every string against the file for its
role.

## Providers

The default provider is the Codex CLI, through its built-in image generation
tool. Without Codex, run `gen DIR --provider manual`. It prints each image's
target path, size, reference sheets and prompt file. Make each image with
whatever image tool the session has, and save the PNG at the printed path.
Everything after that step works the same.
