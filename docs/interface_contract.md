# VitalSense AI — engine ↔ application interface contract

Status: **Voice contract agreed by Moustafa and Hagar for the first integration release (13 December 2026); video-specific details remain subject to Ziad's confirmation.**
Change field names, statuses or error codes only by agreement between producer and consumer.

## 1. Shared input rules

- Each engine receives **one readable local file path** (`str`) to a temporary copy of the
  user's media. The application creates it with a random name; the original filename is
  never passed or trusted.
- The application owns the file lifecycle. Engines must **not** delete, move or rename the
  input file, open windows (`cv2.imshow`, `plt.show`), write next to the input, or depend on
  personal paths or the reference datasets.
- Engines must not import Streamlit. They are plain Python functions callable from tests.
- Engines must not need reference PPG / ground truth at inference time.
- Models are loaded once per process (module-level cache), never trained during a request.

## 2. Functions

```python
from src.video import analyze_video   # owner: Ziad
from src.voice import analyze_voice   # owner: Moustafa

analyze_video(path: str) -> dict
analyze_voice(path: str) -> dict
```

Both must return a `dict` and should not raise for expected input problems; expected
problems are reported through `status` + `error_code`. Unexpected exceptions are caught by
the application and mapped to `PROCESSING_ERROR`.

## 3. Result fields

### Common fields (both engines)

| Field | Type | Required | Notes |
|---|---|---|---|
| `status` | `"success"` \| `"rejected"` \| `"error"` | yes | `rejected` = input understood but not reliable enough to report. `error` = input could not be processed. |
| `quality` | `"acceptable"` \| `"low"` \| `null` | yes | `null` when no analysis happened. |
| `processing_time_s` | `float` | yes | Engine wall-clock time only. |
| `error_code` | `str` \| `null` | yes | `null` on success; one of §4 otherwise. |
| `message` | `str` \| `null` | yes | Short technical reason for logs. **No stack traces or file paths.** The app shows its own user-facing text. |

### Video-only fields

| Field | Type | Notes |
|---|---|---|
| `heart_rate_bpm` | `float` \| `null` | `null` unless `status == "success"`. |
| `algorithm` | `str` | e.g. `"GREEN"`, `"CHROM"`, `"POS"`. |
| `signal` | optional `{"time_s": list[float], "value": list[float]}` | Filtered pulse trace for plotting, if available. |

### Voice-only fields

| Field | Type | Notes |
|---|---|---|
| `expression` | `"Neutral"` \| `"Happy"` \| `"Sad"` \| `"Angry"` \| `null` | `null` unless `status == "success"`. |

No confidence probability is returned or displayed until it is calibrated (work plan A09).

### Examples (illustrative values only)

```json
{"status": "success", "heart_rate_bpm": 78.5, "quality": "acceptable",
 "algorithm": "POS", "processing_time_s": 12.4, "error_code": null, "message": null}
```

```json
{"status": "rejected", "heart_rate_bpm": null, "quality": "low", "algorithm": "POS",
 "processing_time_s": 9.8, "error_code": "LOW_SIGNAL_QUALITY",
 "message": "spectral peak fraction below threshold"}
```

```json
{"status": "success", "expression": "Neutral", "quality": "acceptable",
 "processing_time_s": 0.8, "error_code": null, "message": null}
```

**Never return a fabricated health result when analysis fails.**

## 4. Error codes

| Code | Status | Raised by | Meaning |
|---|---|---|---|
| `INVALID_FILE` | error | app, both engines | Empty, truncated, corrupt or undecodable file. |
| `UNSUPPORTED_FORMAT` | error | app, both engines | Extension / content type not in §5. |
| `TOO_SHORT` | rejected | app, both engines | Duration below minimum. |
| `TOO_LARGE` | error | app only | File larger than the upload limit. |
| `NO_FACE` | rejected | video | No usable face found in enough frames. |
| `LOW_SIGNAL_QUALITY` | rejected | video, voice | Quality gate rejected the signal. |
| `SILENT_AUDIO` | rejected | voice | Recording is silent or nearly silent. |
| `PROCESSING_ERROR` | error | app (wrapper) | Unexpected exception inside an engine. |

`TOO_LARGE` is an addition proposed by Hagar for the app's own upload check; engines never
need to return it.

## 5. Agreed input limits (proposed — confirm after decoder testing)

| | Video | Voice |
|---|---|---|
| Extensions | `.mp4`, `.mov`, `.avi`, `.webm` | `.wav` only |
| Max size | 200 MB | 10 MB |
| Min duration | 40 s (engine checks) | 2 s |
| Max duration | 90 s (engine checks) | 15 s |

The app checks extension, file signature (magic bytes), size and WAV duration. The first
Voice release accepts 16 kHz mono 16-bit PCM WAV only. MP3/M4A are not accepted until
decoder and fixture tests pass. Video duration is checked by the video engine (`TOO_SHORT`).

### 5.1 Live check recordings (added 12 Dec 2026)

The app's **Live check** tab records in the browser and sends the same two calls:

- **Video:** 40 s of face video, no audio track, about 640×480, ~1.5 Mbit/s.
  Chrome/Android sends **WebM (VP8)**; iPhone Safari sends **MP4 (H.264)**.
  Browser recordings often have a **variable frame rate** and WebM files from Chrome may
  carry **no duration or frame count in the header**. The video engine should therefore
  take each frame's timestamp (`cv2.CAP_PROP_POS_MSEC`) instead of assuming
  `frame_index / fps`, and count frames by reading rather than from `CAP_PROP_FRAME_COUNT`.
  Ziad: please confirm OpenCV decodes a WebM sample on your machine.
- **Voice:** recorded right after the video, the person reads the fixed sentence for 5 s.
  The browser converts it to **16 kHz mono 16-bit WAV** before sending, so the voice engine
  always receives `.wav` from this tab.

The person is told to stay silent and still during the video part, because talking moves
the face and spoils the pulse signal.

## 6. Handoff package per engine release

Code + commit ID, library versions, settings, model file or retrieval instructions with
license, smoke test, one permitted sample input, error definitions, timing / benchmark
results. Hagar verifies invocation on her machine before integration is marked complete.
