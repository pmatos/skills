# Lettering

Place the bubbles only after the panel images exist. Until then, you cannot
know where any mouth is.

## Find the mouth

1. Run `render DIR --debug` and `pages DIR --pdf debug.pdf`. The page images
   go to `review/debug/` at 200 dpi, so the grid labels are readable. Crop to
   one panel when you need more detail. With `--pages`, the debug render goes
   to `partial-debug.pdf` instead, and the full `debug.pdf` stays as it was.
2. Each panel shows two coordinate systems:
   - **Blue lines** (.1 to .9) are fractions of the **whole image**. Read the
     speaker's mouth off them and write it as `to`. These coordinates stay
     true when the crop changes (`pos`, row heights, panel widths), and the
     tail follows. Lines outside the visible crop are not drawn.
   - **Orange ticks** on the top and left edges (1 to 9) are tenths of the
     **panel**. Use them for the bubble's `x`, `y` and `w`.
   - The labels are drawn above captions and bubbles, with a white halo. A
     panel without an image has only the orange ticks.
3. Set `to` **just outside the head on the mouth side**: 1–3% beyond the
   cheek or chin line, in calm space. It must not land on the nose, an eye,
   the hat, the hair or the forehead. A tail that ends on a feature looks like
   it comes out of that feature.
4. Make sure the speaker is the one whose mouth you picked. In crowds, choose
   the figure with the open mouth and the raised arm.

## Place the bubble

- Put it in a calm part of the picture, near its speaker: usually above them,
  and toward the side they face.
- Never cover any part of a head (hair, forehead, eyes, nose, mouth, chin),
  hands that are doing something, or the object the panel is about. This holds
  for every head in the panel, not only the speaker's. A bubble just above a
  head usually sits on the hair: leave a clear gap.
- The distance from the bubble edge to the target should be 10–70pt. Beyond
  100pt the tail is capped, and `check` reports it.
- The target must be clearly outside the bubble. If the bubble covers the
  speaker's head, the tail has nowhere to go, and `check` reports `inside`.
- The tail must not cross another bubble or a caption. Move one of them.
- The tail must not cross any face or hair, the speaker's included. The tail
  leaves the bubble about 50pt in from a corner, so a bubble straight above a
  head sends its tail through the hair. Put the bubble on the side the speaker
  faces, and a little to that side, so the tail reaches the mouth from the
  front.
- Keep the bubble at least 2% inside the panel border, and away from the panel
  edge on the speaker's side.

## Reading order

Readers go left to right and top to bottom, inside each panel and across the
page. The first speaker's bubble sits higher or further left. When the drawing
has the first speaker on the right, put their bubble top left anyway and let
the tail cross: a crossing tail is better than a misread conversation. `check`
warns when a later bubble sits above or left of an earlier one in the same
panel.

## Bubble kinds and sizes

| kind | Use for | Look |
| --- | --- | --- |
| `speech` | Normal talk | Rounded bubble, curved tail |
| `shout` | Exclamations and slogans | Display font, all caps |
| `thought` | Thinking | Handwritten font, a trail of circles instead of a tail |
| `whisper` | Whispering, secrets | Dashed outline, italic |

- Set `w` so the text runs 3–5 lines. Long thin bubbles look awkward.
- Shrink the words before you shrink the font. The floor is `min_font_pt`
  (7.5pt by default), and `check` enforces it.
- Two bubbles from one speaker in sequence use `link: true` on the second. It
  draws a connector, and only the first bubble needs a tail. Put the second
  bubble directly below the first (they must overlap horizontally) or directly
  beside it (overlapping vertically). Otherwise `check` reports it.

## How the bubbles are drawn

Each bubble is one SVG outline: a rounded rectangle with the tail cut into its
edge. The tail therefore never shows as a line inside the bubble. A tail
leaves from the side edge when the target is level with the bubble, and from
the top or bottom edge otherwise. Its tip ends exactly at `to`.

## Failures from earlier comics, and their checks

| Failure | Caught by |
| --- | --- |
| The tail outline poked into the bubble | Fixed by the single-outline drawing |
| The tail ended on a nose, a hat or the forehead | Bubble sheets plus the rule "just outside, mouth side" |
| The tail pointed at empty air beside the speaker | Bubble sheets (the wide tiles show bubble and speaker together) |
| The tail crossed the speaker's hair or face on its way to the mouth | `tails-NN.png` close-ups, read at full size, plus one verdict line per bubble |
| The tip ended nearer to a background face than to the speaker | `tails-NN.png` close-ups |
| The bubble sat on the speaker's forehead and hair, with the tip in place | Face check: one verdict per panel, pages read one at a time |
| A caption covered chins and mouths in a crowd | Face check |
| The bubble sat on the speaker's head (no tail possible) | `check`: tail `inside` |
| The bubble was too far from the speaker | `check`: tail capped |
| Row heights changed and every tail moved off its mouth | Prevented: `to` is in image fractions |
| The tail crossed another bubble | `check`: tail crosses |
| Bubbles overlapped each other or a caption | `check`: overlap |
| The bubble ran over the panel border | `check`: crosses its panel border |
| Text was too small after shrinking | `check`: below minimum |
