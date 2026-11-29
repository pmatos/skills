# Intake

Ask in at most two `AskUserQuestion` rounds of up to four questions each. Each
question must stand alone and put the recommended option first. Skip any
question that the request already answers. For example, "a 16-page comic for my
10-year-old about volcanoes, in Spanish" already answers the length,
the audience, the topic and the language.

## Round 1: what the comic is

1. **Source material.** Should the comic follow something specific?
   - A textbook chapter, worksheet or notes that the user will provide
     (recommended when the comic is for school)
   - An existing comic to redo with new images, keeping its content
   - Free research on the topic
2. **Reader.** Who reads it?
   - Ages 9–12 (recommended default for learning comics)
   - Ages 6–8
   - Teenagers (13+)
   - Adults

   An exact age the user gives ("she is 8") is better than any band. Write it
   in the brief.

   Also ask for the language, if the request does not show it.
3. **Length and page size.**
   - About 20 pages, A4 portrait (recommended in Europe)
   - About 12 pages
   - About 30 pages
   - Letter portrait (recommended in the US)
4. **Depth.**
   - Standard: the key facts, the causes and the consequences, with names and
     dates a test would ask (recommended)
   - Overview: the big picture only
   - Deep: extra background, sources and side stories marked as extras

## Round 2: how it looks and works

1. **Quizzes.** Are quizzes wanted?
   - Yes: a short check after each chapter plus a final test, with an answer
     key (recommended for learning)
   - Yes: only a final test, with an answer key
   - No quizzes: the story only

   If there are quizzes, they always come with a separate answer key. With
   more than one quiz, the final test gets a score summary line.
2. **Art style.** Describe each style by its traits, never by a series or
   artist name:
   - Clean bold outlines, flat bright colours, friendly characters with big
     heads, detailed but uncluttered backgrounds (recommended for ages 8–14)
   - Soft painted colours with a gentle storybook mood
   - Black and white with screentone shading and dynamic angles
   - Retro newsprint: limited palette with halftone dots
3. **Guide and protagonists.**
   - A guide character who explains things, plus one young protagonist who
     lives through events (recommended). Example: an animal guide and a
     11-year-old ship's cabin girl.
   - A single narrator
   - Real historical figures only

   The user can name or describe the characters.
4. **Must include, must avoid, privacy.** This is a free-text question:
   - topics or terms that must appear (for example, a test's word list)
   - topics or terms that must not appear
   - names and personal details that must never appear anywhere

   Tell the user that every name they give here will be checked against the
   final PDFs.

## Defaults when unanswered

| Topic | Default |
| --- | --- |
| Pages | 20 for a school topic, 12 for a light one |
| Size | A4 portrait; Letter if the user writes US English |
| Depth | Standard |
| Quizzes | After each chapter plus a final test, with a key, for learning comics; none otherwise |
| Style | Clean bold outlines, flat bright colours |
| Guide | An animal guide and one young protagonist |
| Language | The language of the request |
| Output folder | `~/Comics/<YYYY-MM-DD>-<slug>/` |

## After intake

Write `brief.md` with these sections: topic, promise (one sentence), reader,
language, length and size, depth, quizzes, style, characters, must
include/avoid, privacy, and `## Assumptions`. Fill `meta.forbidden` with every
private name or detail, including names of family members and schools, and
test dates. Then ask nothing more until delivery.

A worksheet or textbook can contain private details: a class name, a teacher, a
test date, page references to one particular book, or notes addressed to a parent.
Keep these out of the comic unless the user asks for them, and add them to
`meta.forbidden`.
