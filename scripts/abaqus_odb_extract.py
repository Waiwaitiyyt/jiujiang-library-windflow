# Abaqus Python (2.7) - run as:
#   abaqus python scripts/abaqus_odb_extract.py <case_dir> <case_id> [<iteration>]
# Writes <case_dir>/<case_id>_fields.npz with element-centre V, TURBKE, TURBEPS of the
# last frame (or <case_id>_fields_f<iteration>.npz for the frame at that iteration),
# plus <case_id>_history.csv with the surface mass flows.
import os
import sys

import numpy as np
from odbAccess import openOdb

case_dir, case_id = sys.argv[1], sys.argv[2]
odb = openOdb(os.path.join(case_dir, case_id + ".odb"), readOnly=True)
step = odb.steps[odb.steps.keys()[-1]]
if len(sys.argv) > 3:
    want = float(sys.argv[3])
    fr = [f for f in step.frames if abs(f.frameValue - want) < 0.5][0]
    suffix = "_fields_f%04d.npz" % int(want)
else:
    fr = step.frames[-1]
    suffix = "_fields.npz"
out = {"frame_value": np.array([fr.frameValue])}


def bulk(name):
    fo = fr.fieldOutputs[name]
    labels, data = [], []
    for blk in fo.bulkDataBlocks:
        labels.append(np.array(blk.elementLabels))
        data.append(np.array(blk.data))
    return np.concatenate(labels), np.concatenate(data)


lab, v = bulk("V")
out["labels"], out["V"] = lab, v
for name, key in (("TURBKE", "labels_k"), ("TURBEPS", "labels_e")):
    if name in fr.fieldOutputs.keys():
        l2, d2 = bulk(name)
        out[key], out[name] = l2, d2.ravel()
np.savez_compressed(os.path.join(case_dir, case_id + suffix), **out)
if suffix != "_fields.npz":
    print("extracted %d elements, frame %g" % (len(lab), fr.frameValue))
    sys.exit(0)

# history: mass flow through inlet / outlet / top
lines = []
for rn, reg in step.historyRegions.items():
    for on, ho in reg.historyOutputs.items():
        if ho.data:
            lines.append("%s,%s,%g,%g" % (rn.replace(",", ";"), on, ho.data[-1][0], ho.data[-1][1]))
f = open(os.path.join(case_dir, case_id + "_history.csv"), "w")
f.write("region,output,time,value\n" + "\n".join(lines) + "\n")
f.close()
print("extracted %d elements, frame %g, %d history series" % (len(lab), fr.frameValue, len(lines)))
odb.close()
