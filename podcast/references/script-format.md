# script.json format

`script.json` lives in the episode folder. All rendered files are written next
to it: `render/`, `music/`, `<title-slug>.mp3` and `transcript.md`.

```json
{
  "title": "Why Bees Dance",
  "language": "en",
  "speakers": {
    "george": { "role": "host" },
    "sarah": { "role": "cohost" },
    "charlie": { "role": "guest" }
  },
  "music": { "prompt": "Playful acoustic folk theme, ukulele and light percussion, no vocals" },
  "seed": 1234,
  "sections": [
    {
      "title": "The dance floor",
      "turns": [
        { "speaker": "george", "text": "A honeybee can give directions to a flower two miles away... with a dance." },
        { "speaker": "sarah", "text": "[laughs] And the other bees actually follow it." }
      ]
    }
  ]
}
```

## Fields

| Field | Required | Meaning |
| --- | --- | --- |
| `title` | yes | The episode title. It sets the MP3 file name, the ID3 title, and the headings of the transcript and show notes. |
| `language` | no | An ISO 639-1 code. The default is `en`, and it is passed to the API as `language_code`. |
| `speakers` | yes | 2 or 3 entries, keyed by a short id that the turns refer to. |
| `speakers.*.role` | yes | `host`, `cohost` or `guest`, each used at most once. The role picks the default voice from the config cast. |
| `speakers.*.name` | no | The name used in the transcript. It defaults to the cast name for the role, which fits its voice, and then to the capitalised id. |
| `speakers.*.voice_id` | no | Overrides the cast voice for this episode. Every speaker needs a different voice. |
| `music` | no | `false` turns music off for this episode. An object overrides any of `prompt`, `intro_ms`, `outro_ms`, `volume` and `model_id`, or names a `file` to reuse an existing theme. |
| `seed` | no | An integer that makes the renders more repeatable. Each request's seed is derived from `seed` and the request's own text, so moving a request does not change it. |
| `sections` | yes | An ordered list of `{ "title", "turns" }`. The section titles become chapters. |
| `turns[].speaker` | yes | A key from `speakers`. |
| `turns[].text` | yes | What is said, including any audio tags. |

## How the script becomes audio

- Turns are packed into requests of at most `chunk_max_chars` characters (1,800
  by default). A longer turn is split at sentence ends, so keep turns well
  under it.
- Every section starts a new request, and requests are cached by content, so an
  edit re-renders at most the requests in its own section.
