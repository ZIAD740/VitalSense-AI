"""VitalSense AI — Streamlit application (owner: Hagar).

Run:  streamlit run streamlit_app.py

Two independent workflows (video heart rate, vocal expression), each with its
own session keys, uploader and result card. A failure in one never clears
the other. Raw media is deleted right after analysis and the upload widget is
reset so the browser copy is released too.
"""

from __future__ import annotations

import os

import streamlit as st

from src.app import contract as c
from src.app import engines, history, media, messages, mocks

st.set_page_config(page_title="VitalSense AI", page_icon="💓", layout="centered")

# Remove media left over by an interrupted job (R7) on every rerun.
media.sweep_stale()

DEV_MODE = os.environ.get("VITALSENSE_DEV", "1") == "1"

st.markdown(
    """
    <style>
      .block-container {max-width: 760px; padding-top: 1.5rem;}
      .vs-card {border: 1px solid rgba(20,60,80,.18); border-radius: 14px;
                padding: 1rem 1.2rem; margin: .5rem 0 1rem 0;}
      .vs-value {font-size: 2.4rem; font-weight: 700; color: #16384a; line-height: 1.1;}
      .vs-label {font-size: .85rem; text-transform: uppercase; letter-spacing: .06em;
                 color: #3d6b7a;}
      .vs-muted {color: #5b6b73; font-size: .9rem;}
      .stButton > button {min-height: 3rem; font-size: 1.05rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def _state_defaults() -> None:
    for kind in (c.VIDEO, c.VOICE):
        st.session_state.setdefault(f"{kind}_result", None)
        st.session_state.setdefault(f"{kind}_nonce", 0)
    st.session_state.setdefault("mic_consent", False)
    st.session_state.setdefault("history", [])


_state_defaults()


# ---------- sidebar: scope notice + developer controls ----------
with st.sidebar:
    st.markdown("### About")
    st.caption(
        "VitalSense AI is an academic research prototype. It is **not a medical "
        "device** and does not diagnose any condition. Media is deleted right "
        "after analysis; only the result stays in this browser session."
    )
    scenario = {c.VIDEO: "success", c.VOICE: "success"}
    if DEV_MODE:
        st.markdown("### Developer")
        for kind, options in ((c.VIDEO, mocks.VIDEO_SCENARIOS),
                              (c.VOICE, mocks.VOICE_SCENARIOS)):
            if engines.engine_is_mock(kind):
                scenario[kind] = st.selectbox(
                    f"Mock {kind} outcome", options, key=f"{kind}_scenario")
            else:
                st.caption(f"{kind.title()} engine: real")
    if st.button("Clear all results"):
        for kind in (c.VIDEO, c.VOICE):
            st.session_state[f"{kind}_result"] = None
            st.session_state[f"{kind}_nonce"] += 1
        st.rerun()


# ---------- header ----------
st.title("VitalSense AI")
st.write("Two separate checks using your phone's camera and microphone. "
         "Do them in any order; each result is independent.")

mock_kinds = [k for k in (c.VIDEO, c.VOICE) if engines.engine_is_mock(k)]
if mock_kinds:
    st.warning(
        f"**Demo mode:** the {' and '.join(mock_kinds)} analysis uses a placeholder "
        "engine. Results shown are **not real measurements**.",
        icon="🧪",
    )


def analyze(kind: str, upload) -> None:
    """Run one workflow and store only the derived result."""
    data = upload.getvalue()
    with st.status("Analysing…", expanded=False) as status:
        result = engines.run(kind, upload.name, data, mock_scenario=scenario[kind])
        status.update(label="Done" if result["status"] == c.SUCCESS else "Finished",
                      state="complete" if result["status"] == c.SUCCESS else "error")
    del data
    result.pop("message", None)  # technical detail is for logs, not the session
    st.session_state[f"{kind}_result"] = result
    st.session_state.history = history.add(st.session_state.history, kind, result)
    # New widget key releases the uploaded bytes from the session (privacy).
    st.session_state[f"{kind}_nonce"] += 1
    st.rerun()


def failure_card(kind: str, result: dict, title: str) -> None:
    heading = "Unable to assess" if result["status"] == c.REJECTED else "Couldn't analyse"
    st.markdown(
        f'<div class="vs-card"><div class="vs-label">{title}</div>'
        f'<div class="vs-value" style="font-size:1.6rem">{heading}</div></div>',
        unsafe_allow_html=True,
    )
    st.info(messages.for_result(kind, result), icon="💡")


def video_card(result: dict) -> None:
    if result["status"] != c.SUCCESS:
        failure_card(c.VIDEO, result, "Estimated heart rate")
        return
    st.markdown(
        f'<div class="vs-card"><div class="vs-label">Estimated heart rate</div>'
        f'<div class="vs-value">{result["heart_rate_bpm"]:.0f} <span style="font-size:1.1rem">BPM</span></div>'
        f'<div class="vs-muted">Signal quality: {result.get("quality") or "—"} · '
        f'method: {result.get("algorithm") or "—"}</div></div>',
        unsafe_allow_html=True,
    )
    signal = result.get("signal")
    if signal and signal.get("time_s"):
        st.caption("Pulse signal extracted from the video")
        st.line_chart({"pulse signal": signal["value"]}, height=160, color="#2b7a8c")
    st.caption("An estimate from a camera, which can be affected by light and movement. "
               "It is not a medical measurement.")


def voice_card(result: dict) -> None:
    if result["status"] != c.SUCCESS:
        failure_card(c.VOICE, result, "Vocal expression")
        return
    st.markdown(
        f'<div class="vs-card"><div class="vs-label">Vocal expression</div>'
        f'<div class="vs-value">{result["expression"]}</div>'
        f'<div class="vs-muted">Recording quality: {result.get("quality") or "—"}</div></div>',
        unsafe_allow_html=True,
    )
    st.caption("How the model classified the tone of this one recording "
               "(Neutral, Happy, Sad or Angry). It does not describe your mood or health.")


video_tab, voice_tab = st.tabs(["🎥  Heart rate (video)", "🎙️  Vocal expression (voice)"])

# ---------- video workflow ----------
with video_tab:
    with st.expander("How to record your video", expanded=st.session_state.video_result is None):
        st.markdown(
            "1. Record a **40-second** video of your face with your phone's camera app.\n"
            "2. Face a window or lamp so the light is **even on your face**.\n"
            "3. Rest the phone on a surface, keep your **whole face in frame**, and stay still.\n"
            "4. Upload it below (MP4, MOV or AVI). Your original video is not changed."
        )
    upload = st.file_uploader(
        "Choose a face video", type=["mp4", "mov", "avi"],
        key=f"video_upload_{st.session_state.video_nonce}",
        help="Video is uploaded only for this analysis and deleted afterwards.",
    )
    if upload is not None:
        st.video(upload)
        if st.button("Analyse video", type="primary", use_container_width=True, key="go_video"):
            analyze(c.VIDEO, upload)
    if st.session_state.video_result:
        video_card(st.session_state.video_result)

# ---------- voice workflow ----------
with voice_tab:
    st.markdown("Say this sentence in a natural voice (about 3–5 seconds):")
    st.markdown("> *“Kids are talking by the door.”*")
    st.session_state.mic_consent = st.checkbox(
        "I agree to record a short voice clip for this analysis. It is deleted afterwards.",
        value=st.session_state.mic_consent,
    )
    voice_input = None
    if st.session_state.mic_consent:
        st.caption("Your browser will ask for microphone permission. You can say no and upload a file instead.")
        recorded = st.audio_input("Record", key=f"voice_rec_{st.session_state.voice_nonce}")
        uploaded = st.file_uploader(
            "…or upload an audio file", type=["wav", "m4a", "mp3"],
            key=f"voice_upload_{st.session_state.voice_nonce}",
        )
        voice_input = recorded or uploaded
        if voice_input is not None:
            st.audio(voice_input)
            if st.button("Analyse voice", type="primary", use_container_width=True, key="go_voice"):
                analyze(c.VOICE, voice_input)
    else:
        st.caption("Nothing is recorded until you tick the box above.")
    if st.session_state.voice_result:
        voice_card(st.session_state.voice_result)

# ---------- combined summary ----------
st.divider()
st.subheader("Your results")
col_v, col_a = st.columns(2)
with col_v:
    r = st.session_state.video_result
    st.metric("Heart rate", f'{r["heart_rate_bpm"]:.0f} BPM' if r and r["status"] == c.SUCCESS
              else ("Unable to assess" if r else "Not done"))
with col_a:
    r = st.session_state.voice_result
    st.metric("Vocal expression", r["expression"] if r and r["status"] == c.SUCCESS
              else ("Unable to assess" if r else "Not done"))

# ---------- R10: session history (derived values only) ----------
if st.session_state.history:
    with st.expander(f"Earlier results in this session ({len(st.session_state.history)})"):
        st.caption("Only the time, result and quality are kept — never your video or audio. "
                   "History disappears when you close this page.")
        st.dataframe(st.session_state.history, hide_index=True, use_container_width=True)
        if st.button("Clear history", key="clear_history"):
            st.session_state.history = []
            st.rerun()

if DEV_MODE:
    with st.expander("Developer: raw results (no media)"):
        st.json({k: {kk: vv for kk, vv in (st.session_state[f"{k}_result"] or {}).items()
                     if kk != "signal"} for k in (c.VIDEO, c.VOICE)})
