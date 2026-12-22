"""print a per-step summary of one or more run JSONs"""
import json, sys, numpy as np
for path in sys.argv[1:]:
    d=json.load(open(path)); tr=d["trace"]; t=np.array(tr["t"]); vc=np.array(tr["v_col"]); st=np.array(d["step_times"]); vo=np.array(tr["v_out"])
    zf=np.array(tr["zf"])*1000; zb=np.array(tr["zb"])*1000
    S=lambda a,fn: [round(float(fn(a[(t>=st[i])&(t<st[i+1])])),1) for i in range(len(st)-1)]
    print("==",d["id"],"| cup",d["params"]["cup"]["name"],"fill %.0f%%"%(100*d["fill"]),"f",d["params"].get("step_freq"),"noise",d["params"].get("noise"),"| slosh analytic %.2f Hz"%d["slosh_freq_analytic_hz"])
    print("   in-cup volume start %.1f end %.1f -> spilled %.2f mL | first spill step %d | deficit %+.2f mL | outside peak %.2f mL | particles %s -> %s | wall %.0f s"%(d["col_volume_start_ml"],d["col_volume_end_ml"],d["spilled_ml"],d["first_spill_step"],d["raw_deficit_ml"],d["outside_peak_ml"],d.get("particles_start"),d["particles_end"],d["wall_seconds"]))
    print("   in-cup volume at step ends:",S(vc,lambda a:a[-1]))
    print("   outside max per step:      ",[round(float(vo[(t>=st[i])&(t<st[i+1])].max()),2) for i in range(len(st)-1)])
    print("   surface max per step (rim %.0f mm):"%(d["cup"]["height"]*1000),S(np.maximum(zf,zb),np.max))
