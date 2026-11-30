# Quizzes

Include quizzes only when the intake said so. When it did, every quiz gets
answers in the generated answer key.

## Where they go

- **After each chapter:** a short check of 4–7 questions on the chapter just
  read, worth about 15–25 points. Place it right after the chapter. Its intro
  says "No looking back! Then compare with the answer key."
- **Final test:** 4–8 questions across the whole comic. When there is more than
  one quiz, set `score_summary: true`. This adds a line with every quiz's
  computed total.
- A quiz page that overflows is a `check` error. Split the quiz across two
  pages, or cut questions.

## Question design

- Ask only what the comic itself teaches. Never refer to a textbook page.
- Mix the types: `order` (sequence of events), `match` (who said what),
  `mc` (with the number of correct answers stated, such as "4 answers are
  correct"), `truefalse`, `fill` (a short gap text), `table` (complete a
  scheme), and `short` (explain in 1–2 sentences).
- Score by effort: 1 point per item for recall, and 2–4 for an explanation.
  Say in the prompt what earns full marks when a question is open: "Give two
  reasons."
- For true/false and multiple choice, write wrong options that are plausible
  but clearly wrong according to the comic. Avoid trick wording.
- Write each answer as the reader would: "Newton 1687: gravity". Never
  use arrows, because the fonts lack them and `check` reports them. For open
  questions, give a sample answer and the criteria for full marks.
- A quote question uses the quotation exactly as the comic prints it.

## The answer key

`render` writes `build/key.pdf` from the `answer` fields. It contains:

- the title, plus the computed total of all quizzes
- `meta.key_notes`: how to use the comic (read a chapter, do the check without
  looking back, correct it, and re-read only the mistakes) and where the
  numbers come from
- one table per quiz: question number, points, the question's prompt, and the
  answer. True/false answers list each statement with its label.

Keep out of the key any notes meant for one family or one class: names, study
plans, other subjects, test dates. Put each of those in `meta.forbidden`.
