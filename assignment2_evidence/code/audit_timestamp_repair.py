"""Compare two timestamp tie policies on contact PPG alone, keeping the first 40 s."""
from zipfile import ZipFile
import numpy as np
import pandas as pd
from compare_video import repair
import evaluate_video as base

r=base.out/"results"
q=pd.read_csv(r/"ground_truth_quality.csv")
q=q[(q.repeated_timestamps+q.backward_timestamps)>0]
inv=pd.read_csv(r/"archive_inventory.csv")
headers=pd.read_csv(r/"video_header_inventory.csv").set_index("subject")
rows=[]
for subject in q.subject:
    row={"subject":subject,"status":"completed"}
    entry=inv[inv.subject.eq(subject)&inv.member.str.endswith(".txt")].iloc[0]
    with ZipFile(base.root/"Data"/entry.archive) as archive, archive.open(entry.member) as handle:
        gt=np.loadtxt(handle)
    t=gt[2]
    ties=np.flatnonzero(np.diff(t)==0)
    row["tie_indices"]=",".join(map(str,ties))
    row["tie_times_s"]=",".join(f"{t[index]:.6f}" for index in ties)
    try:
        repaired=repair(gt)
        row["max_change_ms"]=1000*np.max(abs(repaired[2]-t))
        fs=headers.loc[subject,"fps"]
        grid=np.arange(int(base.hr.DURATION*fs))/fs
        timed=np.interp(grid,repaired[2]-repaired[2,0],gt[0])
        unique,inverse,counts=np.unique(t,return_inverse=True,return_counts=True)
        average=np.bincount(inverse,weights=gt[0])/counts
        collapsed=np.interp(grid,unique-unique[0],average)
        def bpm(signal):
            return base.hr.estimate_hr(base.hr.filter_signal(signal,fs),fs)[0]
        row.update(repaired_bpm=bpm(timed),collapsed_bpm=bpm(collapsed))
        row["difference_bpm"]=row["repaired_bpm"]-row["collapsed_bpm"]
    except ValueError as error:
        row.update(status="rejected",reason=str(error))
    rows.append(row)
report=pd.DataFrame(rows)
report.to_csv(r/"reference_repair_diagnostic.csv",index=False)
print(report.to_string(index=False))
