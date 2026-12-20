# Writes data/truth_outer.json and data/orientation.json (plain Python, run in .venv).
# Truth = ANCIENT fabric of the outer ring wall standing today, per bay of our 80-bay model.
import json, math, os
import geom as G

HERE = os.path.dirname(os.path.abspath(__file__))
ROMAN = lambda n: "".join(s * (n // v % (10 if v < 50 else 2) if False else 0) for s, v in []) or None


def numeral(n):
    """Additive numerals as cut on the stone (XXXVIIII, LIIII)."""
    out = ""
    for v, s in ((50, "L"), (10, "X"), (5, "V"), (1, "I")):
        k = n // v
        if s == "X" and n >= 40 and n < 50:      # XL is used on the monument (XLIIII)
            return "XL" + numeral(n - 40)
        out += s * k
        n -= v * k
    return out


def entrance(bay):
    """Model bay -> Roman entrance number. Numbers run counter-clockwise seen from above:
    S axis, I..XVIIII, E axis, XX..XXXVIII, N axis, XXXVIIII..LVII, W axis, LVIII..LXXVI."""
    if bay == 0: return "E axis (unnumbered)"
    if bay == 20: return "N axis (unnumbered)"
    if bay == 40: return "W axis (unnumbered)"
    if bay == 60: return "S axis (unnumbered)"
    if 1 <= bay <= 19: n = bay + 19
    elif 21 <= bay <= 39: n = bay + 18
    elif 41 <= bay <= 59: n = bay + 17
    else: n = bay - 60
    return numeral(n)


MODEL_NORTH_AZ = 19.5        # real compass bearing of the model's +Y axis (minor axis, "north" entrance)
surv = [4 if 4 <= i <= 36 else 0 for i in range(G.NB)]
today = list(surv)
today[37], today[38], today[39] = 3, 2, 1          # Valadier's brick arches (1823-26), NOT ancient
bays = [{"bay": i, "entrance": entrance(i), "azimuth_model_deg": round(G.bay_azimuth(i), 1),
         "azimuth_real_deg": round((G.bay_azimuth(i) + MODEL_NORTH_AZ) % 360, 1),
         "surviving_storeys": surv[i]} for i in range(G.NB)]
truth = {
    "what": "Surviving ANCIENT outer ring wall of the Colosseum today, storeys per bay (0..4: 3 arcades + attic).",
    "surviving_storeys": surv,
    "standing_today_incl_valadier": today,
    "bays": bays,
    "counts": {"bays_standing": sum(1 for v in surv if v), "cells_standing": sum(surv), "cells_fallen": 320 - sum(surv)},
    "sources": [
        {"ref": "Colagrossi, L'Anfiteatro Flavio nei suoi venti secoli di storia (1913), ch. 2", "url": "https://www.gutenberg.org/ebooks/68663.html.images",
         "states": "47 arches fallen, 33 surviving: XXIII..XXXVIII, one unnumbered, XXXVIIII..LIIII; number I is to the right seen from the Caelian (south)."},
        {"ref": "van Stekelenburg, Akroterion 35 (1990), p. 127", "url": "https://akroterion.journals.ac.za/pub/article/view/565/628",
         "states": "Of the 80 ground-floor outer arches only 33 remain."},
        {"ref": "Wikipedia EN, Colosseum", "url": "https://en.wikipedia.org/wiki/Colosseum", "states": "Entrances XXIII to LIIII survive."},
        {"ref": "Coccia, Como, Conforto, Ianniruberto, Historical Static Analysis of the Coliseum, Fig. 6 (plan after Rea, Beste, Lancaster 2002)",
         "url": "https://the-colosseum.net/docs/Coccia%20Como%20Conforto%20-%20Statical%20analysis.pdf",
         "states": "Plan with the four axial entrances: SUD between LXXVI and I, EST between XVIIII and XX, NORD between XXXVIII and XXXVIIII, OVEST between LVII and LVIII."},
        {"ref": "Jokilehto, A History of Architectural Conservation, ch. 8", "url": "https://www.iccrom.org/sites/default/files/ICCROM_05_HistoryofConservation02_en.pdf",
         "states": "Stern's buttress (1806-07) at the east end, Valadier's (1823-26) at the west end."},
        {"ref": "OpenStreetMap relation 1834818 (footprint), ellipse fit", "url": "https://www.openstreetmap.org/relation/1834818",
         "states": "Major axis about 109.5 deg true (ESE-WNW), measured, +-1.5 deg."}],
    "notes": [
        "Bay index: bay i is centred on s = i/80 of the ellipse in build.py, counter-clockwise from the east end of the major axis; bay 0 = E axis, 20 = N axis, 40 = W axis, 60 = S axis.",
        "Mapping: entrance numbers run counter-clockwise seen from above, so XX..XXXVIII = bays 1..19, N axis = bay 20, XXXVIIII..LVII = bays 21..39. Surviving XXIII..LIIII + N axis = bays 4..36 (33 bays, symmetric about the north axis: 16 + 1 + 16).",
        "ASSUMPTION: all 33 surviving bays keep all 4 storeys (3 arcades + attic) to both ends. Based on photo reading (attic complete to the Stern end; at the Valadier end the ancient wall is full height through LIIII), not on a published per-storey count.",
        "ASSUMPTION: Valadier's 19th-century brick arches west of LIIII (3 at ground level, 2 at the second order, 1 at the third: bays 37, 38, 39) are NOT counted as surviving, because they are a reconstruction. The variant that counts them is kept in standing_today_incl_valadier. The exact west limit is +-1 bay (OSM footprint and photo reading disagree).",
        "The two arches next to Stern's buttress (XXIII, XXIIII = bays 4, 5) are walled up with brick on all three orders but the ancient wall stands: counted as surviving.",
        "ASSUMPTION: the model's +Y axis (minor axis, north entrance) points to 19.5 deg true; azimuth_real = azimuth_model + 19.5. The model ellipse is 189 x 156 m with 80 equal-arc bays, so bay centres are within about half a bay of the real ones.",
        "CAVEAT: the loss of the south side is traditionally attributed to the 1349 earthquake (Petrarch; Colagrossi), but van Stekelenburg argues for 1231 and Coccia et al. for deliberate dismantling with earthquakes finishing a weakened wall. The truth table is the wall as it stands today, whatever removed the rest."],
}
os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
json.dump(truth, open(os.path.join(HERE, "data", "truth_outer.json"), "w"), indent=1)
ori = {"model_north_az": MODEL_NORTH_AZ, "major_axis_az": 109.5,
       "epicentres_1349": [
           {"name": "Lazio-Molise (ASMI, Mw 6.80, Io 10)", "lat": 41.55, "lon": 13.94, "az_from_colosseum": 107.4, "dist_km": 126},
           {"name": "Appennino laziale-abruzzese (ASMI, Mw 6.27, Io 9)", "lat": 42.27, "lon": 13.12, "az_from_colosseum": 51.0, "dist_km": 67}],
       "colosseum": {"lat": 41.89017, "lon": 12.49231},
       "source": "INGV ASMI https://emidius.mi.ingv.it/ASMI/event/13490909_0000_000 ; azimuths computed here (flat-earth approximation)"}
json.dump(ori, open(os.path.join(HERE, "data", "orientation.json"), "w"), indent=1)
print("truth:", truth["counts"], "| bays 3..5:", [(b["bay"], b["entrance"], b["surviving_storeys"]) for b in bays[3:6]],
      "| 36..37:", [(b["bay"], b["entrance"], b["surviving_storeys"]) for b in bays[36:38]], "| 61:", bays[61]["entrance"], "| 79:", bays[79]["entrance"])
import scoring
print("baselines:", scoring.baselines(scoring.truth_grid(truth)))
