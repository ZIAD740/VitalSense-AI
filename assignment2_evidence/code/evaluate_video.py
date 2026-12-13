import argparse
import sys, json, shutil, tempfile, re
from pathlib import Path
from zipfile import ZipFile
from collections import defaultdict
from time import perf_counter
from concurrent.futures import ThreadPoolExecutor, as_completed

import cv2
import numpy as np
import pandas as pd
import openpyxl

out = Path(__file__).resolve().parents[1]
root = out.parent
sys.path.insert(0, str(root / "scripts"))
import estimate_heart_rate as hr
import extract_rgb_signals as rgb

def inventory():
    subjects = defaultdict(lambda: defaultdict(list))
    rows = []
    for path in sorted((root / "Data").glob("DATASET_2*.zip")):
        with ZipFile(path) as archive:
            for item in archive.infolist():
                match = re.fullmatch(r"DATASET_2/(subject\d+)/(vid\.avi|ground_truth\.txt)", item.filename)
                if match:
                    subject, name = match.groups()
                    subjects[subject][name].append((path, item.filename))
                    rows.append(dict(subject=subject, archive=path.name, member=item.filename,
                                     size_bytes=item.file_size, crc32=f"{item.CRC:08x}"))
    pd.DataFrame(rows).to_csv(out / "results/archive_inventory.csv", index=False)
    return subjects

def decode(path, meta):
    capture = cv2.VideoCapture(str(path), cv2.CAP_MSMF)
    try:
        if not capture.isOpened():
            raise ValueError("MSMF could not open AVI")
        fps = capture.get(cv2.CAP_PROP_FPS)
        count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        meta.update(fps=fps, reported_frames=count, width=width, height=height)
        if min(fps, count, width, height) <= 0:
            raise ValueError("Invalid video metadata")
        meta["duration_s"] = count / fps
        detector = cv2.FaceDetectorYN.create(str(rgb.MODEL_PATH), "", (width, height), .8, .3, 5000)
        rows, stamps = [], []
        detected = valid = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            stamps.append(capture.get(cv2.CAP_PROP_POS_MSEC) / 1000)
            _, faces = detector.detect(frame)
            row = dict.fromkeys((f"{region}_g" for region in rgb.REGIONS), np.nan)
            if faces is not None and len(faces):
                detected += 1
                try:
                    row.update(rgb.extract_rgb(frame, max(faces, key=lambda face: face[14])))
                    valid += 1
                except ValueError:
                    pass
            row["timestamp"] = len(rows) / fps
            rows.append(row)
        meta.update(decoded_frames=len(rows), valid_samples=valid,
                    face_rate=detected / max(1,len(rows)), roi_rate=valid / max(1,len(rows)))
        if len(stamps) > 1 and np.all(np.diff(stamps) > 0):
            meta["decoder_timestamp_fps"] = (len(stamps)-1)/(stamps[-1]-stamps[0])
        if count != len(rows) or not valid:
            raise ValueError("Decoded frame count mismatch or no valid ROIs")
        return pd.DataFrame(rows)
    finally:
        capture.release()

def evaluate(df, gt, subject):
    t = df.timestamp.to_numpy()
    gt_t = gt[2] - gt[2,0]
    if not np.all(np.diff(t)>0):
        raise ValueError("Non-increasing video timestamps")
    if min(t[-1], gt_t[-1]) < hr.DURATION:
        raise ValueError("Recording shorter than 40 seconds")
    fs = 1/np.median(np.diff(t))
    time = np.arange(int(hr.DURATION * fs))/fs
    ref = hr.filter_signal(np.interp(time, gt_t, gt[0]), fs)
    ref_bpm, _, _ = hr.estimate_hr(ref, fs)
    greens = df[[f"{region}_g" for region in rgb.REGIONS]].to_numpy()
    if not np.isfinite(greens).all():
        raise ValueError("Missing RGB samples under strict original baseline")
    values = np.array([np.interp(time,t,green) for green in greens.T])
    if np.any(values.mean(axis=1)==0):
        raise ValueError("Invalid ROI mean")
    raw = np.mean(values / values.mean(axis=1,keepdims=True) - 1, axis=0)
    filtered = hr.filter_signal(raw,fs)
    bpm, freq, power = hr.estimate_hr(filtered,fs)
    band = (freq>=hr.LOW_FREQ)&(freq<=hr.HIGH_FREQ)
    pd.DataFrame(dict(time_s=time, green=filtered, ppg=ref)).to_csv(out / f"results/{subject}_signals.csv",index=False)
    pd.DataFrame(dict(bpm=freq[band]*60,power=power[band])).to_csv(out / f"results/{subject}_spectrum.csv",index=False)
    return dict(fs=fs, samples=len(time), window_start_s=0, window_end_s=hr.DURATION,
                reference_bpm=ref_bpm, sensor_mean_bpm=gt[1,gt_t<hr.DURATION].mean(),
                estimated_bpm=bpm, error_bpm=bpm-ref_bpm, absolute_error_bpm=abs(bpm-ref_bpm),
                peak_power_fraction=power[band].max()/power[band].sum())

def attempt(subject, files):
    start = perf_counter()
    meta = dict(subject=subject)
    result = dict(subject=subject)
    try:
        if any(len(files[name])!=1 for name in ("ground_truth.txt","vid.avi")):
            raise ValueError("Missing or duplicate archive member")
        gt_zip, gt_name = files["ground_truth.txt"][0]
        with ZipFile(gt_zip) as archive, archive.open(gt_name) as source:
            gt = np.loadtxt(source)
        if gt.ndim!=2 or gt.shape[0]!=3 or not np.isfinite(gt).all():
            raise ValueError("Invalid reference data")
        if not np.all(np.diff(gt[2])>0):
            raise ValueError("Reference timestamps are not strictly increasing")
        span = gt[2,-1]-gt[2,0]
        meta.update(ground_truth_samples=gt.shape[1],ground_truth_span_s=span,ground_truth_fps=(gt.shape[1]-1)/span)
        video_zip, video_name = files["vid.avi"][0]
        with ZipFile(video_zip) as archive:
            meta.update(video_path=video_name,size_bytes=archive.getinfo(video_name).file_size)
            local = root / "Working_Data" / video_name
            if local.is_file():
                df = decode(local,meta)
            else:
                with tempfile.TemporaryDirectory(prefix="assignment2-ubfc-",dir=root) as scratch:
                    path = Path(scratch) / "vid.avi"
                    with archive.open(video_name) as source, path.open("xb") as target:
                        shutil.copyfileobj(source,target, length=4*1024*1024)
                    df = decode(path,meta)
        meta["status"] = "decoded"
        result.update(evaluate(df,gt,subject),status="valid")
    except (ValueError,RuntimeError,OSError,cv2.error) as error:
        if "status" not in meta:
            meta.update(status="failed",reason=str(error))
        result.update(status="failed",reason=str(error))
    result["processing_s"] = perf_counter()-start
    return meta, result

def run():
    cli = argparse.ArgumentParser(description="Evaluate the original GREEN baseline on UBFC DATASET_2.")
    cli.add_argument("--resume",action="store_true",help="Continue from the existing CSV checkpoint.")
    cli.add_argument("--workers",type=int,default=1,help="Concurrent AVI jobs; allow up to 2 GB of temporary storage per worker.")
    args = cli.parse_args()
    if args.workers < 1:
        cli.error("--workers must be positive")
    agreement = openpyxl.load_workbook(root / "Data/Agreement.xlsx", read_only=True, data_only=True)
    for sheet in agreement:
        for row in sheet.values:
            if any(row):
                print(" | ".join(str(value) for value in row if value is not None))
    subjects = inventory()
    print(f"{len(subjects)} unique subjects",flush=True)
    cv2.setNumThreads(2 if args.workers == 1 else 1)
    result_path = out / "results/hr_results.csv"
    meta_path = out / "results/video_metadata.csv"
    resume = args.resume and result_path.is_file() and meta_path.is_file()
    results = pd.read_csv(result_path).to_dict("records") if resume else []
    metadata = pd.read_csv(meta_path).to_dict("records") if resume else []
    finished = {row["subject"] for row in results}
    metadata = [row for row in metadata if row["subject"] in finished]
    workers = 4
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(attempt,subject,files)
                   for subject,files in subjects.items() if subject not in finished]
        for future in as_completed(futures):
            meta, result = future.result()
            metadata.append(meta)
            results.append(result)
            print(result['subject'],result["status"],result.get("reason",result.get("error_bpm")),flush=True)
            pd.DataFrame(metadata).sort_values("subject",key=lambda col: col.str[7:].astype(int)).to_csv(meta_path,index=False)
            frame = pd.DataFrame(results).sort_values("subject",key=lambda col: col.str[7:].astype(int))
            frame.to_csv(result_path,index=False)
            error = np.asarray(frame.loc[frame.status.eq("valid"),"error_bpm"]) if "error_bpm" in frame else np.array([])
            metrics = dict(inventory_subjects=len(subjects),attempted=len(frame),valid=len(error),failed=len(frame)-len(error),
                           coverage=len(error)/len(frame))
            if len(error):
                abs_error = np.abs(error)
                metrics.update(mae=abs_error.mean(),rmse=np.sqrt(np.mean(error**2)),median_absolute_error=np.median(abs_error),
                               bias=error.mean(),error_sd=error.std(ddof=1) if len(error)>1 else None,
                               minimum_error=error.min(),maximum_error=error.max(),
                               within_5_count=int(np.sum(abs_error<=5)),within_10_count=int(np.sum(abs_error<=10)))
            (out / "results/video_metrics.json").write_text(json.dumps(metrics,indent=2))

if __name__=="__main__":
    run()


