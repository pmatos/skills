# Story

## The bible

Write `bible.md` before the script, and keep it up to date.

This guide is written with history in mind. For a process topic, such as the
water cycle, digestion or how a law is made, read "events in order" as "steps
in order", and "dates" as the order of the steps. Read "emblems" as outfits and
props that belong to one character only.

- **Guide.** One recurring character who explains, introduces people and sums
  up. A guide works best when they can be anywhere at any time, like a talking
  animal, and have one distinctive prop, such as a coloured cap.
- **Protagonist.** A young person who lives through the events and reacts the
  way the reader would. Give them a job that puts them near the action. A
  ship's cabin girl, for example, sees every port. Write down their age at
  every date: "11 in 1850, so 31 in 1870". Then the drawings and captions
  agree.
- **Real people.** For each one, give their look at the date they appear, one
  line on who they are (the introduction the reader will need), and the
  outfit and insignia they actually wore.
- **The emblem table.** List everyone who carries a flag, sash, badge, coat of
  arms, uniform colour or symbol, and say which one. Two characters share an
  emblem only when history says so: two rulers of different countries never
  wear the same coat of arms. Copy the relevant rows into each image
  prompt.
- **Voice.** Short sentences, lively, and suited to the reader's age. Humour
  is welcome, but it must never get a fact wrong.

## The script rules

### Chronology

- Story time moves forward. Before writing, list every dated caption in
  order. `check` prints this list after every run.
- A caption describes its own moment. A caption that summarises later
  outcomes, such as "the strike lasted until 1912", makes the next page look like
  a step backwards. Write the outcome when the story reaches it.
- A real step back must announce itself in the text ("Six months earlier,
  ...") and carry `"flashback": true`. Thematic sections, such as a chapter on
  one region, may restart a little earlier. Prefer to reorder instead, and
  report every remaining step back to the user as an open decision.
- Give exact dates on dated captions (`"date": "1806-08-06"`), so that `check`
  can compare months as well as years.

### Introductions

- Introduce every named person before or as they act: who they are, and why
  they matter here. The guide does this well in one bubble ("Who is that?
  ..."). A queen, a minister or a scientist with no introduction leaves the
  reader lost.
- Introduce every term the first time it is used: Photosynthesis,
  Parliament, Monopoly. Keep it short, in a caption or a bubble, and mark the term
  in `<r>`.

### Panels and words

- One idea per panel and two or three bubbles at most. A page usually has 4
  to 7 panels, with one large panel for the key moment. With a small image
  budget, use 2 or 3 image panels plus a text panel. Keep each panel close to
  its image's shape, because `check` warns when a panel crops away more than
  40% of its picture.
- 25 words or fewer per bubble, and 40 or fewer per caption. Split anything
  longer.
- Bubbles carry voices, and captions carry time, place and explanation. Never
  put a speaker's words in a caption.
- Use real quotes only when `facts.md` holds the exact wording. Shorten them
  with "…", never by paraphrasing inside quotation marks.
- Every page should end with a reason to turn it.

### Depth

| Depth | What goes in |
| --- | --- |
| Overview | The big events and one cause and one effect each, with few dates |
| Standard | Every fact a school test would ask: names, dates, terms, causes, consequences. Add a "Remember:" box at the end of each chapter, or one shared box for very short chapters |
| Deep | Standard, plus sources, other views and side stories, each marked as an extra |

### Pages that are not story

- Information pages, such as reform overviews or "what remains today", are
  `text` pages with cards. Keep them visual and short.
- Diagrams, timelines, maps with labels and tables are always text blocks or
  HTML, never generated images. Image models misspell labels and invent
  borders.
- Put the chapter number in the header and let it number itself.

### Privacy

Never put a real child's name, a family detail, a school, a test date or a
reference to one particular textbook into the comic, unless the user asks for
it. Put each of them in `meta.forbidden`.
