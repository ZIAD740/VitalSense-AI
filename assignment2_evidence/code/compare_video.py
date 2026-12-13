"""Paired RGB comparisons with fixed algorithms and a separate reference-repair arm."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import shutil
import tempfile
from zipfile import ZipFile

import numpy as np
import pandas as pd

import evaluate_video as base

r=base.out/"results"
regions=list(base.rgb.REGIONS)

def repair(gt):
    # Preserve sample order. Interpolate timestamp ties over the adjacent strict anchors.
    # Reject backward timestamps or boundary plateaus rather than extrapolating.
    t=gt[2]
    if np.any(np.diff(t)<0) or t[0]==t[1] or t[-1]==t[-2]:
        raise ValueError("Backward or unbracketed reference timestamps")
    unique,first,count=np.unique(t,return_index=True,return_counts=True)
    if np.any(count>2):
        raise ValueError("Reference timestamp tie longer than two samples")
    corrected=gt.copy()
    anchors=count==1
    indices=np.arange(len(t))
    candidate=np.interp(indices,first[anchors],unique[anchors])
    if np.any(np.diff(candidate)<=0):
        raise ValueError("Timestamp repair did not give a strict grid")
    if np.max(abs(candidate-t))>.15:
        raise ValueError("Timestamp correction exceeds 150 ms")
    corrected[2]=candidate
    return corrected

def project(colors,fs,method):
    # colors shape is region, time, RGB. Both methods operate on the same 1.6 s windows.
    window=int(np.ceil(1.6*fs))
    result=np.zeros(colors.shape[1])
    weights=np.zeros_like(result)
    for start in range(len(result)-window+1):
        segment=colors[:,start:start+window,:]
        red,green,blue=(segment/segment.mean(axis=1,keepdims=True)).transpose(2,0,1)
        if method=="POS":
            x,y=green-blue,green+blue-2*red
            polarity=1
        else:
            x,y=3*red-2*green,1.5*red+green-1.5*blue
            polarity=-1
        denom=y.std(axis=1,keepdims=True)
        ratio=np.divide(x.std(axis=1,keepdims=True),denom,out=np.zeros_like(denom),where=denom>1e-12)
        pulse=x+polarity*ratio*y
        taper=np.ones(window) if method=="POS" else np.hanning(window)+1e-8
        result[start:start+window]+=np.mean(pulse-pulse.mean(axis=1,keepdims=True),axis=0)*taper
        weights[start:start+window]+=taper
    return result/weights

def compare(row):
    subject=row.subject
    meta=dict(subject=subject)
    rows=[]
    gt_status="strict"
    correction=0.
    try:
        with ZipFile(base.root/"Data"/row.gt_archive) as archive, archive.open(row.gt_member) as handle:
            gt=np.loadtxt(handle)
        if np.any(np.diff(gt[2])<=0):
            gt_status="repair rejected"
            new=repair(gt)
            correction=float(np.max(abs(new[2]-gt[2])))
            gt=new
            gt_status="repaired"
        local=base.root/"Working_Data"/row.video_member
        if local.exists():
            df=base.decode(local,meta)
        else:
            with tempfile.TemporaryDirectory(prefix="assignment2-comparison-",dir=base.root) as scratch:
                video=base.Path(scratch)/"vid.avi"
                with ZipFile(base.root/"Data"/row.video_archive) as archive, archive.open(row.video_member) as src, video.open("xb") as dst:
                    shutil.copyfileobj(src,dst,4*1024*1024)
                df=base.decode(video,meta)
        t=df.timestamp.to_numpy()
        gt_t=gt[2]-gt[2,0]
        fs=1/np.median(np.diff(t))
        if min(t[-1],gt_t[-1])<base.hr.DURATION:
            raise ValueError("Recording shorter than 40 seconds")
        time=np.arange(int(base.hr.DURATION*fs))/fs
        reference=base.hr.estimate_hr(base.hr.filter_signal(np.interp(time,gt_t,gt[0]),fs),fs)[0]
        colors=[]
        for region in regions:
            values=df[[f"{region}_{c}" for c in "rgb"]].to_numpy()
            if not np.isfinite(values).all():
                raise ValueError("Missing RGB samples")
            colors.append(np.array([np.interp(time,t,v) for v in values.T]).T)
        colors=np.array(colors)
        green=colors[:,:,1]
        for method in ("GREEN","POS","CHROM"):
            try:
                signal=np.mean(green/green.mean(axis=1,keepdims=True)-1,axis=0) if method=="GREEN" else project(colors,fs,method)
                bpm=base.hr.estimate_hr(base.hr.filter_signal(signal,fs),fs)[0]
                rows.append(dict(method=method,status="valid",reference_bpm=reference,estimated_bpm=bpm,error_bpm=bpm-reference))
            except ValueError as error:
                rows.append(dict(method=method,status="failed",reason=str(error)))
    except (ValueError,OSError,RuntimeError,base.cv2.error) as error:
        rows=[dict(method=method,status="failed",reason=str(error)) for method in ("GREEN","POS","CHROM")]
    return [dict(subject=subject,reference_mode=gt_status,max_timestamp_change_s=correction,**record) for record in rows]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=3)
    args=parser.parse_args()
    base.cv2.setNumThreads(1)
    inv=pd.read_csv(r/"archive_inventory.csv")
    gt=inv[inv.member.str.endswith(".txt")][["subject","archive","member"]].rename(columns={"archive":"gt_archive","member":"gt_member"})
    video=inv[inv.member.str.endswith(".avi")][["subject","archive","member"]].rename(columns={"archive":"video_archive","member":"video_member"})
    cases=gt.merge(video,on="subject",validate="one_to_one")
    rows=[]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending=[pool.submit(compare,row) for row in cases.itertuples()]
        for done in as_completed(pending):
            records=done.result()
            rows.extend(records)
            print(records[0]["subject"],records[0]["reference_mode"],[row["status"] for row in records],flush=True)
            pd.DataFrame(rows).sort_values(["subject","method"]).to_csv(r/"video_comparison.csv",index=False)
    data=pd.DataFrame(rows)
    common=data[data.status.eq("valid")].groupby("subject").method.nunique()
    common=common[common.eq(3)].index
    summary={}
    for cohort, subset in (("all",data),("strict",data[data.reference_mode.eq("strict")]),("repair_arm",data[~data.reference_mode.eq("strict")]),("paired",data[data.subject.isin(common)])):
        summary[cohort]={}
        for method, group in subset.groupby("method"):
            error=group.loc[group.status.eq("valid"),"error_bpm"]
            summary[cohort][method]={"attempted":len(group),"valid":len(error),"coverage":len(error)/len(group),
                "mae":float(error.abs().mean()) if len(error) else None,"rmse":float(np.sqrt(np.mean(error**2))) if len(error) else None}
    (r/"video_comparison_metrics.json").write_text(json.dumps(summary,indent=2))

if __name__=="__main__":
    main()
