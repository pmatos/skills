# Review

`check` measures the geometry, but it does not judge meaning. This file covers
the judgement. Write each finding in `review/review-notes.md` as page, what is
wrong, and the fix, and keep a status per finding.

## Order of the review

1. `check DIR` reports 0 errors, and every warning is fixed or explained in
   the notes.
2. Run `sheets DIR` and look at every bubble tile.
3. Run `pages DIR` and look at each page at 110 dpi or more, from the first to
   the last, against the checklist below. Zoom into small text and line work
   with `pdftoppm -r 220 -x … -y … -W … -H …`.
4. Run `pages DIR --pdf key.pdf` and review the answer key.
5. A fresh reviewer goes over the pages (brief below).
6. Fix the findings and render again. Then check again, and review the changed
   pages again **from the new render**.
7. Do a final pass over the PDFs you will deliver.

## Checklist

### Story and flow

- [ ] Read only the dated captions, in order (`check` prints them). Does time
  only move forward? Does every step back say so in its text?
- [ ] Does each caption describe its own moment, without jumping ahead to
  later outcomes?
- [ ] Is every named person introduced before or as they act: who they are,
  and why they matter? A king who gives up his crown needs a line saying
  which country he rules.
- [ ] Is every term explained the first time it appears?
- [ ] Are the ages right? A protagonist who is 11 in 1850 is 31 in 1870, so
  check both the captions and the drawing.
- [ ] Does each page lead into the next? Does each chapter end with a summary
  or "Remember" box?
- [ ] Is the length and depth what the brief promised? Is anything from the
  "must include" list missing?

### Facts

- [ ] Does every number, date, name and place match `facts.md`?
- [ ] Is every quotation word for word, with cuts shown by "…"? Is any word
  missing? A dropped word can change the grammar of a famous quote.
- [ ] Are the terms correct? Look for a category error, such as listing a
  principle as a right.
- [ ] Are the anachronisms in the drawings acceptable? Note any you accept on
  purpose, such as a flag that is iconic but early.

### Drawings

- [ ] Does each character match their sheet: face, hair, outfit, prop, age?
- [ ] Is every emblem right? Look at the flags, sashes, badges, arms and
  uniform colours. Does each person wear only their own? Were any duplicated?
- [ ] Is there no text, letter or fake writing in any picture? Is no sign
  misspelled?
- [ ] Are there any extra fingers, merged faces or strange crowds?
- [ ] Does the picture match the caption: who acts, who watches, what is
  where?
- [ ] Is each image cropped so that faces stay inside the panel? Adjust `pos`
  if not.

### Lettering

- [ ] On the `tails-NN.png` sheets, read at full size: does every tip end
  just outside the **right** speaker's mouth or face? Not on a nose, a hat,
  the hair, the neck or the body, and not in empty air beside the head.
- [ ] Does every tail reach its tip without crossing a face or hair, including
  the speaker's own?
- [ ] Is every tip nearer to its speaker's face than to anyone else's?
- [ ] Does `review-notes.md` have one verdict line for every bubble?
- [ ] Does no bubble cover any part of a head (hair, forehead, eyes, nose,
  mouth, chin) or the key object? Check every head, not only the speaker's.
- [ ] Is the reading order natural in every panel and across each page?
- [ ] Do captions and boxes avoid every head, including faces in a crowd,
  and sit in calm areas such as sky, wall or floor?
- [ ] Does `review-notes.md` have one face-check line for every panel with a
  picture?
- [ ] Do labels laid over pictures (signs, book covers, map names) fit their
  surface?
- [ ] After any change to `pos` or the row heights, do the tails still end on
  their mouths? `to` follows the picture, but a bubble placed in panel
  fractions can now sit over a face.
- [ ] On information pages and diagrams: does any label sit on a line or
  outline, run over a border, or sit outside the area it names?

### Numbering and structure

- [ ] Do chapter badges run 1, 2, 3 … with no duplicates? Do page numbers run
  in order?
- [ ] Do headers and periods match the content of their pages?
- [ ] Do the timeline labels have no line through them, and are the years in
  order?

### Quizzes and key

- [ ] Can every question be answered from the comic alone? Never refer the
  reader to a textbook.
- [ ] Does each question cover the chapters it follows, and nothing that comes
  later?
- [ ] Does each key answer match the question and the comic? Do the
  true/false answers match the statements?
- [ ] Are the totals computed? (They are generated: never type one.)
- [ ] Is the answer key complete, without notes meant for one family?

### Privacy and delivery

- [ ] Does no private name, family detail, school, test date or
  textbook-specific reference appear anywhere, including the key? (`check`
  scans the PDF text for `meta.forbidden`. You still have to look at text
  that is inside the pictures.)
- [ ] Is the PDF title the comic's title, with no author? (`check` checks
  this.)
- [ ] Do the files you deliver have the names you planned, in the place the
  user wanted?

## Fresh reviewer brief

Start one subagent with no shared context. Give it only paths and this brief.
Never include your own conclusions, because a reviewer who is told what is
fixed tends to confirm it.

```text
You are reviewing a finished comic book for <reader age> readers in <language>.
Read <project>/brief.md (what was promised) and <project>/facts.md (the facts
the comic may use). Then look at every image in <project>/review/pages/ in
order, and at every sheet in <project>/review/sheets/, one image at a time
at its own size. Report problems only,
each with its page number, what is wrong, and why it matters to the reader.
Look hard for these:
- story: time jumping backwards, captions that describe later outcomes,
  people who act before anyone says who they are, unexplained terms, wrong
  ages
- facts: anything that contradicts facts.md, misquotes, wrong terms
- drawings: wrong or duplicated flags, sashes or badges, text inside
  pictures, extra limbs, characters who change appearance, pictures that
  contradict their captions
- lettering: a speech-bubble tail that ends on a nose, a hat, the hair or
  empty air, or that crosses a face on its way, or ends nearer someone else
  instead of just outside the speaker's mouth, bubbles or captions over any
  part of a head (also in crowds), a wrong
  reading order, labels on lines or outside their area
- structure: duplicate or skipped chapter or page numbers, quiz questions the
  comic does not answer, key answers that do not match
- privacy: personal names, family details, schools or test dates
Do not edit anything. Return a numbered list, with the most serious problem
first.
```

Check each reported problem against the page yourself before you fix it.
Reviewers make mistakes too.
