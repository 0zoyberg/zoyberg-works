"""Step 1: every part with its size, position and what it touches -> parts.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L
P = L.build_parts(); ids = {p['id'] for p in P}
assert len(ids)==len(P)
for p in P:
    for t in p['touches']: assert t in ids,(p['id'],t)
json.dump(dict(unit='cm', parts=P), open(os.path.join(L.HERE,'parts.json'),'w'), indent=1)
from collections import Counter
print('PARTS',len(P),dict(Counter(p['group'] for p in P)))
