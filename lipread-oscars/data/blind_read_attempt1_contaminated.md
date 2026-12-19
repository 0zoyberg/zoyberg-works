# Attempt 1: REJECTED, not blind

This is the verbatim answer of the first reader subagent (Agent tool, general-purpose). It reported that its spawn
context contained the project brief, so it knew the event. It is kept only as a record. It is not used for the video
or the score.

---

## Read this first: the read is NOT blind

The context copied in when I was spawned contained the project brief, which names the event and says the "known lines should appear". So I knew what the clip was before opening the sheets.

- I kept each word only where the mouth shapes support it, and set confidence from the shapes alone.
- I left out transcript words I remember but cannot see (most of seg02).
- Seg05 reads as a full sentence. The shapes do align syllable by syllable, but I cannot separate that from prior knowledge.
- **Any word-accuracy score computed from this is an upper bound, not evidence of blind lip-reading.** For a real blind number, rerun with a reader whose spawn context does not include the brief, or disclose the leak in `score.md` and on screen.

The sheets are spaced 0.04 s apart, which is 25 fps, not about 30. Timestamps below are the labels printed on the sheets.

## Result

```json
{
  "fps_observed": 25,
  "blind": false,
  "contamination_note": "Reader's spawn context named the event; confidences reflect visual evidence only.",
  "segments": [
    {
      "segment": "seg01",
      "start": 6.44, "end": 7.12,
      "words": [],
      "note": "Face rotating into view, mouth mostly occluded until ~6.80. Lips closed or neutral, slight asymmetric parting 6.76-6.88. No readable speech."
    },
    {
      "segment": "seg02",
      "start": 6.70, "end": 11.58,
      "words": [
        {"word": "wow", "start": 6.74, "end": 7.46, "confidence": 45,
         "visemes": "wide open with both teeth rows (6.78-6.82) -> sustained small rounded opening (6.94-7.46)",
         "alternatives": ["whoa", "oh"]},
        {"word": "me", "start": 10.78, "end": 11.20, "confidence": 25,
         "visemes": "lip closure (10.82-10.94) -> spread, teeth showing, merging into a smile",
         "alternatives": ["be", "please"]}
      ],
      "unreadable_spans": [
        {"start": 7.50, "end": 8.06, "visemes": "teeth spread, jaw still: grin or held 'ee', probably not speech"},
        {"start": 8.38, "end": 10.78,
         "visemes": "round onset 8.38 -> spread teeth 8.42-9.14 | closed 9.18-9.30 | open 9.34-9.46 | closed 9.50-9.70 | spread teeth 9.74-9.98 | closed 10.02-10.10 | wide open 10.14-10.26 | spread teeth 10.30-10.62 | open 10.66-10.74",
         "note": "About 8-10 syllables of speech, but the crop is too small and blurred to pick words. Not filled from memory."}
      ]
    },
    {
      "segment": "seg03",
      "start": 16.56, "end": 17.12,
      "words": [
        {"word": "mouth", "start": 16.56, "end": 16.84, "confidence": 35,
         "visemes": "starts mid-word: tall wide-open shout (16.56-16.60) -> narrowing/pucker (16.64-16.76) -> small opening with tooth or tongue glimpse (16.80-16.84)",
         "alternatives": ["out", "now"]}
      ],
      "note": "Onset not in the crop. Same closing shape as the end of seg05."
    },
    {
      "segment": "seg04",
      "start": 19.00, "end": 20.16,
      "words": [
        {"word": "yes", "start": 19.32, "end": 19.92, "confidence": 20,
         "visemes": "teeth together (19.32-19.40) -> jaw wide open, tongue flat and forward (19.48-19.60) -> teeth clenched and spread, held (19.68-19.88)",
         "alternatives": ["hey", "yeah"]}
      ],
      "note": "Single shouted syllable; may be a non-verbal yell or grimace."
    },
    {
      "segment": "seg05",
      "start": 21.08, "end": 27.16,
      "words": [
        {"word": "keep", "start": 21.40, "end": 22.36, "confidence": 50,
         "visemes": "teeth part (21.40-21.52) -> long spread vowel, upper teeth prominent (21.80-22.12) -> lip closure (22.16-22.24) -> release",
         "alternatives": ["leave", "deep"]},
        {"word": "my", "start": 22.40, "end": 22.70, "confidence": 40,
         "visemes": "lips closed (22.40-22.52) -> wide open (22.56-22.64)",
         "alternatives": ["by", "why"]},
        {"word": "wife's", "start": 22.72, "end": 23.28, "confidence": 40,
         "visemes": "strong lip protrusion (22.72-22.88) -> round opening -> wide open, tongue visible (23.00-23.08) -> teeth closing (23.12-23.20)",
         "alternatives": ["wife", "wise", "why's"]},
        {"word": "name", "start": 23.32, "end": 24.32, "confidence": 30,
         "visemes": "teeth clenched, spread, held (23.32-23.76) -> wide open (23.84-24.00) -> spread (24.04-24.16) -> lips closed (24.24-24.32)",
         "alternatives": ["same", "shame", "game"]},
        {"word": "out", "start": 24.36, "end": 24.88, "confidence": 40,
         "visemes": "long widening open vowel, tongue visible (24.36-24.80) -> teeth (24.84-24.88)",
         "alternatives": ["at", "hot"]},
        {"word": "your", "start": 24.92, "end": 25.20, "confidence": 30,
         "visemes": "rounded, pursed lips with small opening (24.92-25.04) -> small open (25.08-25.12)",
         "alternatives": ["of", "you", "the"]},
        {"word": "fucking", "display": "f***ing", "start": 25.44, "end": 26.16, "confidence": 25,
         "visemes": "upper teeth near lower lip (25.44-25.48) -> wide open (25.52-25.60) -> teeth nearly closed (25.64-25.76) -> open, spread (25.80-25.92) -> teeth together (25.96-26.04)",
         "alternatives": ["second", "having"]},
        {"word": "mouth", "start": 26.20, "end": 27.08, "confidence": 55,
         "visemes": "lip closure (26.20-26.44) -> very wide, tall open (26.48-26.76) -> rounding (26.80-26.88) -> small opening with tooth or tongue glimpse (27.00-27.04)",
         "alternatives": ["bout", "now"]}
      ]
    }
  ]
}
```

## Things to know before using it

- **Seg02 has only two words.** The stretch 8.38-10.78 is clearly speech, but the crop is too low-resolution to read. A larger crop of that mouth would be needed for a real attempt.
- **Seg01 and seg02 overlap in time** (6.44-7.12 and 6.70-11.58) and show two different mouths. Seg01 has no speech.
- **Seg03 starts mid-word.** The first shout's onset is not in the crop, so only its last word is readable.
- **Profanity** is unmasked in `word` for scoring, with the masked form in `display`.
- **Speaker identity:** I did not identify anyone, and no names appear in the read.

I wrote no files; the JSON above is the whole deliverable.
