# score: blind lip reading vs the real audio

Word accuracy = 1 - WER (jiwer), floored at 0. Words are lower-cased and stripped of punctuation before comparison (`wife's` -> `wifes`, `G.I.` -> `gi`). A word counts only if it is exactly the same word.

**Headline (on-camera speech): 0 %**  (WER 1.37, so 1 - WER = -37 % before the floor; 1 hits, 18 substitutions, 0 deletions, 8 insertions; 19 reference words)

Strict (every audible word in the segment, including speech while the speaker is off camera): **7 %**  (WER 0.93; 3 hits, 24 substitutions, 14 deletions, 0 insertions; 41 reference words)

The reading is the answer of a separate session that got only the 12 mouth-crop sheets and the instruction (see `blind_read.md`, and `log.md` for why the first attempt was thrown away).

The headline uses only words whose speaker's mouth is on screen and tracked for at least half of the word. Lips that are not in the picture cannot be read, so the strict number is given for completeness.

## Per segment

| seg | person | time (s) | face | truth (on camera) | AI read | H/S/D/I | accuracy |
|---|---|---|---|---|---|---|---|
| seg01 | SMITH | 6.44-7.14 | 86 px | (no whole word on camera) | uh | 0/0/0/1 | n/a |
| seg02 | ROCK | 6.70-11.62 | low-res 65 px | wow. Will Smith just smacked the s*** out of me. | yes oh yes that's the thing but yes yeah yes (smile/laugh) | 0/10/0/0 | 0 % |
| seg03 | SMITH | 16.56-17.16 | 287 px | (no whole word on camera) | ah uh | 0/0/0/2 | n/a |
| seg04 | SMITH | 19.00-20.20 | 292 px | Yes. | nice | 0/1/0/0 | 0 % |
| seg05 | SMITH | 21.08-27.20 | 293 px | Keep my wife's name out your f***ing mouth. | yeah yes oh my wow yes I'm not sure I said no ah | 1/7/0/5 | 0 % |

Non-verbal remarks in the reading, shown on screen but not scored as words: (smile/laugh)

## Truth (Whisper medium.en, corrected)

| t (s) | speaker | on camera | word | status |
|---|---|---|---|---|
| 4.00-4.70 | ROCK | no | Oh | off |
| 4.70-5.40 | ROCK | no | wow, | off |
| 6.64-7.08 | ROCK | yes (low-res) | wow. | sub |
| 9.10-9.52 | ROCK | yes (low-res) | Will | sub |
| 9.52-9.82 | ROCK | yes (low-res) | Smith | sub |
| 9.82-10.06 | ROCK | yes (low-res) | just | sub |
| 10.06-10.36 | ROCK | yes (low-res) | smacked | sub |
| 10.36-10.54 | ROCK | yes (low-res) | the | sub |
| 10.54-10.68 | ROCK | yes (low-res) | s*** | sub |
| 10.68-10.88 | ROCK | yes (low-res) | out | sub |
| 10.88-11.00 | ROCK | yes (low-res) | of | sub |
| 11.00-11.56 | ROCK | yes (low-res) | me. | sub |
| 14.00-14.00 | SMITH | no | Keep | off |
| 14.00-14.14 | SMITH | no | my | off |
| 14.14-14.60 | SMITH | no | wife's | off |
| 14.60-14.92 | SMITH | no | name | off |
| 14.92-15.52 | SMITH | no | out | off |
| 15.52-15.86 | SMITH | no | your | off |
| 15.86-16.28 | SMITH | no | f***ing | off |
| 16.28-16.72 | SMITH | no | mouth. | off |
| 17.86-18.34 | ROCK | no | Wow | off |
| 18.34-18.84 | ROCK | no | dude. | off |
| 19.46-19.82 | SMITH | yes | Yes. | sub |
| 20.04-20.12 | ROCK | no | It | off |
| 20.12-20.34 | ROCK | no | was | off |
| 20.34-20.66 | ROCK | no | a | off |
| 20.66-21.08 | ROCK | no | G.I. | off |
| 21.38-21.63 | ROCK | no | Jane | off |
| 21.63-21.88 | ROCK | no | joke. | off |
| 22.08-22.34 | SMITH | yes | Keep | sub |
| 22.34-22.86 | SMITH | yes | my | hit |
| 22.86-23.98 | SMITH | yes | wife's | sub |
| 23.98-24.32 | SMITH | yes | name | sub |
| 24.32-25.04 | SMITH | yes | out | sub |
| 25.04-25.40 | SMITH | yes | your | sub |
| 25.40-26.12 | SMITH | yes | f***ing | sub |
| 26.12-26.88 | SMITH | yes | mouth. | sub |
| 26.88-27.28 | ROCK | no | I'm | off |
| 27.28-27.62 | ROCK | no | going | off |
| 27.62-28.00 | ROCK | no | to, | off |
| 28.16-28.42 | ROCK | no | okay? | off |

Status: hit = read correctly, sub = read as another word, del = not read, off = speaker off camera (not in the headline).

## Corrections made to Whisper's output

- tokens 'G' + '.I.' merged into one word 'G.I.'
- 'Janger.' (prob 0.18) -> 'Jane joke.' (the line is 'It was a G.I. Jane joke'; small.en also failed here: 'G. I. J. J.')
- timing of 'Oh wow,' was 0.0-5.38 s (stretched over the silent walk-up); set to 4.00-4.70 / 4.70-5.40 s from the small.en pass and the audio envelope. Words unchanged.
