#!/usr/bin/env python3
"""Step 4: ground truth from the audio + word accuracy of the blind lip reading.

1. faster-whisper (medium.en, word timestamps) on src/segment_audio.wav -> data/truth.json
   (raw output kept, documented corrections applied, speaker + on-camera flag per word).
2. Word accuracy = 1 - WER (jiwer) between data/blind_read.json and the truth, per segment and overall
   -> data/score.md, data/score_words.json (normalised word list with hit/miss status for the video).

blind_read.json is read only. It is never edited here.
"""
import json, os, re, sys, time, wave
import numpy as np
import jiwer

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
WAV = os.path.join(ROOT, "src", "segment_audio.wav")

# Speaker of each utterance. Annotated by hand from the video (who is on screen, whose voice) - Whisper has no diarisation.
SPEAKERS = [("oh wow wow", "ROCK"), ("will smith just smacked the shit out of me", "ROCK"),
            ("keep my wifes name out your fucking mouth", "SMITH"), ("wow dude", "ROCK"), ("yes", "SMITH"),
            ("it was a gi jane joke", "ROCK"), ("keep my wifes name out your fucking mouth", "SMITH"), ("im going to okay", "ROCK")]


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def mask(w):
    for bad, rep in (("fucking", "f***ing"), ("fuck", "f***"), ("shit", "s***")):
        w = re.sub(bad, rep, w, flags=re.I)
    return w


def transcribe():
    from faster_whisper import WhisperModel
    w = wave.open(WAV)
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768   # numpy input: PyAV decode is broken here
    m = WhisperModel("medium.en", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(a, word_timestamps=True, vad_filter=False, beam_size=5, condition_on_previous_text=False)
    raw = []
    for s in segs:
        raw.append(dict(start=round(s.start, 2), end=round(s.end, 2), text=s.text.strip(),
                        words=[dict(word=x.word.strip(), start=round(x.start, 2), end=round(x.end, 2), prob=round(x.probability, 2)) for x in s.words]))
    return raw


def corrected(raw):
    """Apply the documented fixes to Whisper's output. Returns (words, corrections)."""
    words, fixes = [], []
    for s in raw:
        for x in s["words"]:
            words.append(dict(w=x["word"], start=x["start"], end=x["end"], prob=x["prob"]))
    out = []
    i = 0
    while i < len(words):
        x = words[i]
        n = norm(x["w"])
        if n == "g" and i + 1 < len(words) and norm(words[i + 1]["w"]) == "i":
            out.append(dict(w="G.I.", start=x["start"], end=words[i + 1]["end"], prob=min(x["prob"], words[i + 1]["prob"])))
            fixes.append("tokens 'G' + '.I.' merged into one word 'G.I.'")
            i += 2; continue
        if n == "janger":
            mid = round((x["start"] + x["end"]) / 2, 2)
            out.append(dict(w="Jane", start=x["start"], end=mid, prob=x["prob"]))
            out.append(dict(w="joke.", start=mid, end=x["end"], prob=x["prob"]))
            fixes.append(f"'Janger.' (prob {x['prob']}) -> 'Jane joke.' (the line is 'It was a G.I. Jane joke'; small.en also failed here: 'G. I. J. J.')")
            i += 1; continue
        out.append(dict(x)); i += 1
    # timing of the first two words: Whisper stretched 'Oh wow,' over 0.00-5.38 s although the take is silent until ~4 s
    if len(out) >= 2 and norm(out[0]["w"]) == "oh" and out[1]["end"] - out[0]["start"] > 3:
        fixes.append(f"timing of 'Oh wow,' was {out[0]['start']}-{out[1]['end']} s (stretched over the silent walk-up); set to 4.00-4.70 / 4.70-5.40 s from the small.en pass and the audio envelope. Words unchanged.")
        out[0].update(start=4.00, end=4.70); out[1].update(start=4.70, end=5.40)
    return out, fixes


def assign_speakers(words):
    i = 0
    for text, spk in SPEAKERS:
        toks = text.split()
        got = [norm(w["w"]) for w in words[i:i + len(toks)]]
        if got != toks:
            raise SystemExit(f"truth sanity check failed: expected '{text}', got '{' '.join(got)}'")
        for w in words[i:i + len(toks)]:
            w["speaker"] = spk
        i += len(toks)
    if i != len(words):
        raise SystemExit(f"truth sanity check failed: {len(words) - i} unexpected extra words: {[w['w'] for w in words[i:]]}")


def parse_blind(path):
    """-> {segment_id: [dict(w, start, end, conf)]}. Tolerant of small format differences; content untouched."""
    d = json.load(open(path))
    segs = d.get("segments") if isinstance(d, dict) else d
    out = {}
    for k, s in enumerate(segs):
        sid = s.get("segment") or s.get("id") or s.get("segment_id") or s.get("name") or f"seg{k + 1:02d}"
        m = re.search(r"seg\s*0*(\d+)", str(sid), flags=re.I)
        sid = f"seg{int(m.group(1)):02d}" if m else str(sid)
        ws = []
        for w in s.get("words") or []:
            word = w.get("word") or w.get("w") or w.get("text") or ""
            if not norm(word):
                continue
            conf = w.get("confidence", w.get("conf", 0))
            conf = conf * 100 if isinstance(conf, float) and conf <= 1.0 and conf != 0 and not float(conf).is_integer() else conf
            ws.append(dict(w=word, start=float(w.get("start", w.get("start_time", s.get("start", 0)))),
                           end=float(w.get("end", w.get("end_time", s.get("end", 0)))), conf=float(conf),
                           note=bool(re.fullmatch(r"\s*[\(\[].*[\)\]]\s*", word))))   # "(smile/laugh)": a non-verbal remark, not a word
        out.setdefault(sid, []).extend(ws)
    return out


def align(ref, hyp):
    """jiwer alignment -> counts and per-word status lists."""
    rs, hs = ["hit"] * 0, []
    if not ref and not hyp:
        return dict(H=0, S=0, D=0, I=0), [], []
    if not ref:
        return dict(H=0, S=0, D=0, I=len(hyp)), [], ["ins"] * len(hyp)
    if not hyp:
        return dict(H=0, S=0, D=len(ref), I=0), ["del"] * len(ref), []
    o = jiwer.process_words(" ".join(ref), " ".join(hyp))
    rst, hst = [None] * len(ref), [None] * len(hyp)
    for ch in o.alignments[0]:
        if ch.type == "equal":
            for i in range(ch.ref_start_idx, ch.ref_end_idx): rst[i] = "hit"
            for i in range(ch.hyp_start_idx, ch.hyp_end_idx): hst[i] = "hit"
        elif ch.type == "substitute":
            for i in range(ch.ref_start_idx, ch.ref_end_idx): rst[i] = "sub"
            for i in range(ch.hyp_start_idx, ch.hyp_end_idx): hst[i] = "sub"
        elif ch.type == "delete":
            for i in range(ch.ref_start_idx, ch.ref_end_idx): rst[i] = "del"
        elif ch.type == "insert":
            for i in range(ch.hyp_start_idx, ch.hyp_end_idx): hst[i] = "ins"
    return dict(H=o.hits, S=o.substitutions, D=o.deletions, I=o.insertions), rst, hst


def acc(c):
    n = c["H"] + c["S"] + c["D"]
    if n == 0:
        return None
    return max(0.0, 1 - (c["S"] + c["D"] + c["I"]) / n)


def main():
    t0 = time.time()
    track = json.load(open(os.path.join(DATA, "track.json")))
    fps, frames = track["meta"]["fps"], track["frames"]
    segs = json.load(open(os.path.join(DATA, "segments.json")))["segments"]
    truth_path = os.path.join(DATA, "truth.json")
    if os.path.exists(truth_path) and "--retranscribe" not in sys.argv:
        raw = json.load(open(truth_path))["whisper_raw"]
    else:
        raw = transcribe()
    words, fixes = corrected(raw)
    assign_speakers(words)
    for w in words:
        fs = range(int(w["start"] * fps), max(int(w["start"] * fps) + 1, int(round(w["end"] * fps))))
        vis = [f for f in fs if f < len(frames) and w["speaker"] in frames[f]["people"]]
        w["on_camera"] = len(vis) >= 0.5 * len(fs)
        w["low_res"] = bool(vis) and float(np.mean([frames[f]["people"][w["speaker"]]["low_res"] for f in vis])) > 0.5
        w["segment"] = None
        for s in segs:
            ov = min(w["end"], s["end"] + 0.1) - max(w["start"], s["start"] - 0.1)
            if s["person"] == w["speaker"] and w["on_camera"] and ov >= 0.5 * (w["end"] - w["start"]):
                w["segment"] = s["id"]
    json.dump(dict(meta=dict(model="faster-whisper medium.en, int8, beam 5, word timestamps", audio="src/segment_audio.wav (16 kHz mono)",
                             corrections=fixes, speakers="annotated by hand from the video (Whisper has no diarisation)",
                             on_camera="speaker's face is tracked for at least half of the word's duration",
                             text=" ".join(w["w"] for w in words)),
                   words=words, whisper_raw=raw), open(truth_path, "w"), indent=1)
    print("truth:", " ".join(w["w"] for w in words))
    for fx in fixes:
        print("  fix:", fx)

    # --blind PATH --out-dir DIR: score another reading into another folder (used only for layout tests)
    blind_path = sys.argv[sys.argv.index("--blind") + 1] if "--blind" in sys.argv else os.path.join(DATA, "blind_read.json")
    out_dir = sys.argv[sys.argv.index("--out-dir") + 1] if "--out-dir" in sys.argv else DATA
    if not os.path.exists(blind_path):
        print("no data/blind_read.json yet - truth only"); return
    blind = parse_blind(blind_path)
    tot = dict(H=0, S=0, D=0, I=0)
    rows, seg_out = [], []
    for w in words:
        w["status"] = "del" if w["on_camera"] else "off"
    for s in segs:
        ref_w = [w for w in words if w["segment"] == s["id"]]
        all_w = blind.get(s["id"], [])
        hyp_w = [w for w in all_w if not w["note"]]
        c, rst, hst = align([norm(w["w"]) for w in ref_w], [norm(w["w"]) for w in hyp_w])
        st_of = {id(w): st for w, st in zip(hyp_w, hst)}
        for w, st in zip(ref_w, rst): w["status"] = st
        for k in tot: tot[k] += c[k]
        a = acc(c)
        rows.append((s, ref_w, all_w, c, a))
        seg_out.append(dict(id=s["id"], person=s["person"], start=s["start"], end=s["end"], low_res=s["low_res"],
                            counts=c, accuracy=a,
                            words=[dict(w=w["w"], start=w["start"], end=w["end"], conf=w["conf"], status=st_of.get(id(w), "note")) for w in all_w]))
    # on-camera words that fell outside every speech segment are deletions too
    orphan = [w for w in words if w["on_camera"] and w["segment"] is None]
    tot["D"] += len(orphan)
    a_cam = acc(tot) or 0.0
    # strict: every audible word, on camera or not
    all_hyp = [norm(w["w"]) for s in segs for w in blind.get(s["id"], []) if not w["note"]]
    notes = [w["w"] for s in segs for w in blind.get(s["id"], []) if w["note"]]
    c_all, _, _ = align([norm(w["w"]) for w in words], all_hyp)
    a_all = acc(c_all) or 0.0
    n_cam = tot["H"] + tot["S"] + tot["D"]
    wer_cam = (tot["S"] + tot["D"] + tot["I"]) / max(n_cam, 1)
    wer_all = (c_all["S"] + c_all["D"] + c_all["I"]) / max(len(words), 1)
    json.dump(dict(accuracy_on_camera=round(a_cam, 4), wer_on_camera=round(wer_cam, 4), wer_all_audio=round(wer_all, 4),
                   non_verbal_notes=notes, hits_on_camera=tot["H"], ref_words_on_camera=n_cam, counts_on_camera=tot,
                   accuracy_all_audio=round(a_all, 4), counts_all_audio=c_all, ref_words_all_audio=len(words),
                   hyp_words=len(all_hyp), segments=seg_out,
                   truth_words=[dict(w=w["w"], start=w["start"], end=w["end"], speaker=w["speaker"], on_camera=w["on_camera"], status=w["status"]) for w in words]),
              open(os.path.join(out_dir, "score_words.json"), "w"), indent=1)

    L = ["# score: blind lip reading vs the real audio", "",
         "Word accuracy = 1 - WER (jiwer), floored at 0. Words are lower-cased and stripped of punctuation before comparison "
         "(`wife's` -> `wifes`, `G.I.` -> `gi`). A word counts only if it is exactly the same word.", "",
         f"**Headline (on-camera speech): {a_cam * 100:.0f} %**  (WER {wer_cam:.2f}, so 1 - WER = {(1 - wer_cam) * 100:.0f} % before the floor; {tot['H']} hits, {tot['S']} substitutions, {tot['D']} deletions, {tot['I']} insertions; {n_cam} reference words)", "",
         f"Strict (every audible word in the segment, including speech while the speaker is off camera): **{a_all * 100:.0f} %**  "
         f"(WER {wer_all:.2f}; {c_all['H']} hits, {c_all['S']} substitutions, {c_all['D']} deletions, {c_all['I']} insertions; {len(words)} reference words)", "",
         "The reading is the answer of a separate session that got only the 12 mouth-crop sheets and the instruction "
         "(see `blind_read.md`, and `log.md` for why the first attempt was thrown away).", "", 
         "The headline uses only words whose speaker's mouth is on screen and tracked for at least half of the word. "
         "Lips that are not in the picture cannot be read, so the strict number is given for completeness.", "",
         "## Per segment", "", "| seg | person | time (s) | face | truth (on camera) | AI read | H/S/D/I | accuracy |", "|---|---|---|---|---|---|---|---|"]
    for s, ref_w, all_w, c, a in rows:
        L.append(f"| {s['id']} | {s['person']} | {s['start']:.2f}-{s['end']:.2f} | {'low-res ' if s['low_res'] else ''}{s['face_w']:.0f} px | "
                 f"{mask(' '.join(w['w'] for w in ref_w)) or '(no whole word on camera)'} | {mask(' '.join(w['w'] for w in all_w)) or '(nothing read)'} | "
                 f"{c['H']}/{c['S']}/{c['D']}/{c['I']} | {'n/a' if a is None else f'{a * 100:.0f} %'} |")
    if notes:
        L += ["", f"Non-verbal remarks in the reading, shown on screen but not scored as words: {', '.join(notes)}"]
    if orphan:
        L += ["", f"On-camera words outside every speech segment (counted as deletions): {mask(' '.join(w['w'] for w in orphan))}"]
    L += ["", "## Truth (Whisper medium.en, corrected)", "", "| t (s) | speaker | on camera | word | status |", "|---|---|---|---|---|"]
    for w in words:
        L.append(f"| {w['start']:.2f}-{w['end']:.2f} | {w['speaker']} | {'yes' + (' (low-res)' if w['low_res'] else '') if w['on_camera'] else 'no'} | {mask(w['w'])} | {w['status']} |")
    L += ["", "Status: hit = read correctly, sub = read as another word, del = not read, off = speaker off camera (not in the headline).", "",
          "## Corrections made to Whisper's output", ""] + [f"- {fx}" for fx in fixes] + [""]
    open(os.path.join(out_dir, "score.md"), "w").write("\n".join(L))
    print(f"on-camera accuracy {a_cam * 100:.1f} % ({tot}), strict {a_all * 100:.1f} % ({c_all}), {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
