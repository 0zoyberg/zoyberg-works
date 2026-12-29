# Four AIs guard a bridge: prompt

Paste this into Claude Code in an empty folder. It rebuilds the video from `build_v3.py`, or gives you your own version with another film.

**What is real:** the footage. It is the 1940 film of the Tacoma Narrows Bridge from the Internet Archive, item [Pa2096Tacoma](https://archive.org/details/Pa2096Tacoma), marked Public Domain there. No people died in the collapse. One dog, Tubby, did.

**What is not real:** the call. ChatGPT, Claude, Gemini and Grok never saw this film. Every reaction and every percent is written by hand, and the video says "scripted reactions" from the first frame to the last.

```
Make a 48-second video, 1080x1350, 30 fps, no sound, with Python (Pillow, numpy) and ffmpeg only.

Source: src_1940.mp4, the 1940 Tacoma Narrows Bridge film (archive.org, item Pa2096Tacoma, 640x480).

Idea: four AIs sit on an emergency call and watch the bridge. One job: close the gate.

Screen, top to bottom:
1. Header: red blinking dot and "EMERGENCY CALL".
2. The film, 1080x700, with the label "Bridge camera, 1940 (real footage)".
3. Four tiles: ChatGPT, Claude, Gemini, Grok. Each has a big danger percent and GATE OPEN or GATE CLOSED. The speaker has a green outline.
4. One large panel with the line of the AI that speaks now. One line at a time, at least 1.1 seconds each, readable on a phone.
5. Footer: "scripted reactions" on the left, the handle on the right. It never leaves the screen.

Characters: ChatGPT panics by protocol. Claude asks about people. Gemini answers with maps. Grok gives the bridge 10/10 and is the one who shouts when it sees the dog.

Boxes: corner brackets that follow the car and the people. Take positions from contact sheets every 0.2 to 0.5 seconds and interpolate between them.

Ending: two seconds of silence when the deck falls. Then the AIs leave the call one by one, Grok last. Caption: "No people died. One dog did."

Check before you finish: contact sheets of the whole video, every box sits on its target, no label covers another, no text runs out of its panel.
```

## Run it
1. Download the film from the link above and save it as `src_1940.mp4`. The timings in `SC` fit that copy.
2. `pip install pillow numpy`, then `mkdir -p out`.
3. `python build_v3.py` gives `out/bridge-guard-v3.mp4` in about half a minute on an M1 Pro.

Lines, percents and timings are in the list `SC`. Fonts are the macOS ones; on another system change `HN` and `MN`.
