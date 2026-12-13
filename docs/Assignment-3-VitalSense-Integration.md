# Assignment 3 — VitalSense Application Integration

**Scope:** Final team project integration  
**Status:** Streamlit Voice baseline integrated; final browser/device verification and project sign-off pending

## Objective

Integrate the independent Voice and Video engines into the VitalSense application while
preserving clear ownership, independent failure handling, privacy boundaries and
non-diagnostic wording.

## Team ownership

| Area | Owner |
|---|---|
| Voice decoding, tone features, Voice inference and Voice tests | Moustafa |
| Streamlit UI, upload/capture workflow and temporary-file lifecycle | Hagar |
| Video decoding, face processing, rPPG and Video tests | Ziad |
| Biomedical validation and health-related wording review | Tala |
| Shared result contract | Relevant engine owner plus Hagar |

## Current integration status

- [x] Voice public interface exists: `analyze_voice(path)`.
- [x] Video public interface exists on the Video branch.
- [x] Shared local-file-path contract is documented.
- [x] Hagar's Streamlit branch invokes the real Voice engine.
- [x] Voice and Video result states are designed to remain independent.
- [x] Temporary-file ownership belongs to the application layer.
- [x] Uncalibrated confidence probabilities are excluded.
- [x] Automated application checks were added on Hagar's branch.
- [ ] Record final browser/device verification evidence.
- [ ] Verify deployment environment and dependency installation.
- [ ] Complete privacy and temporary-file deletion sign-off.
- [ ] Complete Tala's biomedical wording review.
- [ ] Complete final team demonstration and report.

## Integration contract

Both engines receive one readable local temporary-file path and return a dictionary.
Expected common fields are:

```text
status
quality
processing_time_s
error_code
message
```

The Voice result additionally returns:

```text
expression
```

The application owns temporary-file creation and deletion. Engines must not delete,
move, rename or write beside the input file. Engine timing must remain separate from
application upload, UI and cleanup timing.

## Required verification

- [ ] Start the Streamlit application on the agreed branch.
- [ ] Test a valid browser-recorded PCM WAV.
- [ ] Test silent audio.
- [ ] Test short audio.
- [ ] Test corrupt audio.
- [ ] Test MP3 and M4A rejection.
- [ ] Confirm temporary files are deleted after success and failure.
- [ ] Confirm Voice failure does not erase a successful Video result.
- [ ] Confirm Video failure does not erase a successful Voice result.
- [ ] Confirm no private paths or stack traces appear in the UI.
- [ ] Confirm no diagnostic or mental-health claims appear in the UI.
- [ ] Record browser, device, operating system, commit and test results.

## Dependencies

- Assignment 1 standalone Voice engine.
- Assignment 2 model decision, if a new model is promoted.
- Hagar's Streamlit application branch.
- Ziad's Video engine branch.
- Tala's biomedical validation and wording review.
- Approved runtime dependencies and model artifacts.

## Acceptance criteria

- [ ] Voice and Video can run independently in the application.
- [ ] Valid inputs produce schema-compatible results.
- [ ] Invalid or unreliable inputs produce honest rejection/error states.
- [ ] Temporary media is removed after all tested paths.
- [ ] Engine and application timing are recorded separately.
- [ ] The application works on the agreed browser/device environment.
- [ ] The final report records limitations and does not overclaim model performance.
- [ ] All owners approve the final integration state.

## Change control

Voice algorithm changes remain on `feature/voice-engine`. Streamlit changes remain on
Hagar's application branch. Shared contract changes require agreement before code is
modified, followed by tests and a documented commit.
