# VitalSense AI — running and deploying the app (U11)

Owner: Hagar. Engine dependencies come from Ziad (video) and Moustafa (voice) with each
handoff package (`docs/interface_contract.md` §6).

## 1. Local (laptop) — the default for development and the demo

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Open http://localhost:8501. Set `$env:VITALSENSE_DEV = "0"` before starting to hide the
developer controls for a demo.

## 2. Phone on the same Wi-Fi (U06 device tests)

1. Start the app on the laptop as above.
2. On the phone, open the **Network URL** that Streamlit prints (e.g. `http://192.168.x.x:8501`).
   If it does not load, allow Python through Windows Firewall for private networks.
3. **Video:** works over plain HTTP — record with the phone camera app, then upload from the gallery.
4. **Voice:** browsers only allow the microphone on `localhost` or **HTTPS**. Over the
   Network URL, `st.audio_input` will be blocked, so test voice by **uploading** an audio
   file, or use secure hosting (§3).

## 3. Secure test hosting (only if resources and approvals allow)

Hosting sends users' face video and voice to a remote server, so **confirm with Tala and the
instructor before deploying anywhere public** (work plan U10, M11). Never upload dataset media.

Approval: instructor and Tala approved HTTPS hosting on Streamlit Community Cloud (reported by Hagar, 12 Dec 2026).

Option A — Streamlit Community Cloud (free, HTTPS) — the chosen option:
1. Push `feature/streamlit-app` to GitHub (no data, media, `.venv` or secrets — see `.gitignore`).
2. Go to share.streamlit.io, sign in with GitHub, and authorise access to the team repository.
   If the repository does not appear or deployment is refused, the repo owner (Ziad) deploys
   it from his account or adjusts Hagar's access.
3. Create app → repository `ZIAD740/VitalSense-AI`, branch `feature/streamlit-app` (later `main`),
   main file `streamlit_app.py`, Python 3.12 or newer, and a short custom URL such as `vitalsense-team19`.
4. Advanced settings → Secrets: add `VITALSENSE_DEV = "0"`. Top-level secrets become environment
   variables, so this hides the developer controls on the public link.
5. Deploy. Every push to that branch redeploys automatically.
6. An app with no visitors goes to sleep. Open the link a few minutes before a demo so it wakes up in time.
- If OpenCV / FFmpeg are needed by the engines, add a `packages.txt` with the system
  packages Ziad lists (commonly `ffmpeg` and `libgl1`), and use `opencv-python-headless`
  in `requirements.txt`.
- Check the platform's current RAM, CPU and upload limits against a 200 MB video and the
  engine's memory use before relying on it.

Using it like an app on a phone (no APK needed): open the HTTPS link, then
Android Chrome → menu ⋮ → **Add to Home screen**, or iPhone Safari → Share → **Add to Home Screen**.
The icon opens the app full-screen, and in-browser voice recording works because the link is HTTPS.

Option B — laptop + HTTPS tunnel for a supervised demo only: run locally and expose it
through an HTTPS tunnel the team controls. Stop the tunnel after the demo.

## 4. Checklist before every deployment

- [ ] `python -m pytest -q` passes.
- [ ] `.streamlit/config.toml` `maxUploadSize` matches `src/app/media.py` `LIMITS`.
- [ ] Decoder works for MP4, MOV, AVI (video) and WAV, M4A, MP3 (voice) on the target host (V03, A03).
- [ ] `python scripts/benchmark_latency.py --video <sample> --voice <sample>` run on the target host; report saved in `docs/reports/`.
- [ ] Demo banner gone (both engines real) or clearly visible (any mock still in use).
- [ ] `VITALSENSE_DEV=0`.
- [ ] Temp folder (`VITALSENSE_JOB_DIR`, default `%TEMP%\vitalsense_jobs`) empty after a session.
