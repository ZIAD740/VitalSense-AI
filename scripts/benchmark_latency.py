"""Latency benchmark for the app's analysis path (work plan U12, acceptance R5).

Runs the same code path the Streamlit app uses (validate -> temp file -> engine ->
normalise -> delete) N times per mode and reports p50 / p95 / max.

R5 targets: p95 <= 30 s for video and <= 3 s for voice, >= 30 runs per mode.

What this measures: server-side time from "upload received" to "result ready".
It does NOT include upload over the network or browser rendering; add those with
the manual stopwatch column in docs/test_logs/device_compatibility.md.

Usage (from the project root):
    python scripts/benchmark_latency.py --video path/to/face.mp4 --voice path/to/voice.wav
    python scripts/benchmark_latency.py            # synthetic inputs, mock engines only
Options: --runs 30  --out docs/reports
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import platform
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.app import contract as c  # noqa: E402
from src.app import engines, mocks  # noqa: E402

TARGET_P95_S = {c.VIDEO: 30.0, c.VOICE: 3.0}
SYNTHETIC = {
    c.VIDEO: ("synthetic.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 4096),
    c.VOICE: ("synthetic.wav", None),  # filled lazily with a 4 s tone
}


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile (no interpolation), as used for p95 targets."""
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def load_input(kind: str, path: str | None) -> tuple[str, bytes, str]:
    if path:
        p = Path(path)
        return p.name, p.read_bytes(), "file supplied"
    name, data = SYNTHETIC[kind]
    if data is None:
        data = mocks.make_wav(4.0)
    return name, data, "synthetic input"


def bench(kind: str, name: str, data: bytes, runs: int) -> list[dict]:
    rows = []
    for i in range(1, runs + 1):
        result = engines.run(kind, name, data)
        rows.append({
            "mode": kind,
            "run": i,
            "status": result["status"],
            "error_code": result.get("error_code") or "",
            "engine_s": result.get("processing_time_s", 0.0),
            "total_s": result["total_time_s"],
            "media_deleted": result.get("raw_media_deleted"),
        })
    return rows


def summarise(kind: str, rows: list[dict], source: str) -> dict:
    totals = [r["total_s"] for r in rows]
    ok = sum(r["status"] == c.SUCCESS for r in rows)
    p95 = percentile(totals, 95)
    return {
        "mode": kind,
        "engine": "MOCK (placeholder)" if engines.engine_is_mock(kind) else "real",
        "input": source,
        "runs": len(rows),
        "successes": ok,
        "p50_s": round(statistics.median(totals), 3),
        "p95_s": round(p95, 3),
        "max_s": round(max(totals), 3),
        "target_p95_s": TARGET_P95_S[kind],
        "meets_target": p95 <= TARGET_P95_S[kind] and len(rows) >= 30,
        "all_media_deleted": all(r["media_deleted"] for r in rows),
    }


def write_report(out_dir: Path, rows: list[dict], summaries: list[dict]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = out_dir / f"latency_runs_{stamp}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    md = out_dir / f"latency_report_{stamp}.md"
    lines = [
        "# VitalSense AI — latency report (U12 / R5)",
        "",
        f"Date: {dt.datetime.now():%Y-%m-%d %H:%M}  ",
        f"Machine: {platform.platform()} · Python {platform.python_version()} · "
        f"{platform.processor() or 'CPU n/a'}  ",
        "Measured: server-side, upload received → result ready (excludes network upload and rendering).  ",
        f"Raw runs: `{csv_path.name}`",
        "",
        "| Mode | Engine | Input | Runs | Successes | p50 (s) | p95 (s) | Max (s) | Target p95 | Meets R5 | Media deleted every run |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        lines.append(
            f"| {s['mode']} | {s['engine']} | {s['input']} | {s['runs']} | {s['successes']} | "
            f"{s['p50_s']} | {s['p95_s']} | {s['max_s']} | ≤ {s['target_p95_s']} s | "
            f"{'yes' if s['meets_target'] else 'no'} | {'yes' if s['all_media_deleted'] else 'NO'} |")
    if any(s["engine"].startswith("MOCK") for s in summaries):
        lines += ["", "> **Mock engine in use:** these timings test the app layer only. "
                      "They are not evidence for R5 until re-run with the real engines."]
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--video", help="face video file to analyse repeatedly")
    ap.add_argument("--voice", help="voice file to analyse repeatedly")
    ap.add_argument("--runs", type=int, default=30, help="runs per mode (R5 needs >= 30)")
    ap.add_argument("--out", default=str(ROOT / "docs" / "reports"))
    args = ap.parse_args()

    all_rows, summaries = [], []
    for kind, path in ((c.VIDEO, args.video), (c.VOICE, args.voice)):
        name, data, source = load_input(kind, path)
        rows = bench(kind, name, data, args.runs)
        all_rows += rows
        summaries.append(summarise(kind, rows, source))
        s = summaries[-1]
        print(f"{kind:5s} [{s['engine']}] runs={s['runs']} ok={s['successes']} "
              f"p50={s['p50_s']}s p95={s['p95_s']}s max={s['max_s']}s "
              f"target<={s['target_p95_s']}s -> {'PASS' if s['meets_target'] else 'FAIL'}"
              + (" (mock engine: app layer only, not R5 evidence)" if s["engine"].startswith("MOCK") else ""))
    report = write_report(Path(args.out), all_rows, summaries)
    print(f"report: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
