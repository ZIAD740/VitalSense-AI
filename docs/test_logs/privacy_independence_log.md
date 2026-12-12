# Privacy and workflow-independence test log (U10, R4, R6/R7, R9)

## A. Automated evidence — `python -m pytest -q`

| Acceptance item | Test(s) in `tests/` | What it proves |
|---|---|---|
| R4 independence (4 cases) | `test_workflow_independence[*]` | video only, voice only, video fails + voice succeeds, voice fails + video succeeds |
| R7 deletion after success | `test_success_paths_and_deletion` | temp media gone, `raw_media_deleted = True` |
| R7 deletion after failure / crash | `test_every_video_failure_scenario`, `test_every_voice_failure_scenario` | no file left for every error code, including engine crash |
| R7 interrupted jobs | `test_sweep_removes_stale_files` | files older than 5 min removed (limit 10 min) |
| R9 malformed / short / silent | `test_bad_inputs_return_actionable_codes[*]` | each gives a specific error code, never a value |
| Upload name never trusted | `test_temp_names_never_use_upload_name` | random temp names inside the job folder only |
| No crash reaches the user | `test_crash_message_hides_internals`, `test_write_failure_becomes_processing_error` | no stack traces or paths in results |
| R10 history | `test_history_*` | only time, workflow, result, quality, status are kept |

Run date: ______  Result: ___ passed / ___ failed  Commit: ______

## B. Manual checks in the browser

| # | Check | How | Expected | Result | Tester / date |
|---|---|---|---|---|---|
| 1 | No recording before consent (R6) | Open Voice tab | No recorder shown until the consent box is ticked | | |
| 2 | Mic permission denied | Tick consent, deny browser prompt | Upload option still works; no crash | | |
| 3 | Mic permission revoked mid-session | Revoke in browser settings, record again | Clear failure, upload still works | | |
| 4 | Cancel during analysis | Start analysis, close tab / press Stop | Temp folder empty within 10 min (R7) | | |
| 5 | Upload widget cleared after analysis | Analyse a file | Uploader resets; preview gone | | |
| 6 | Video fails, voice result kept (R4) | Force video failure, then analyse voice | Both cards visible, voice result unchanged | | |
| 7 | Original gallery file untouched (U10) | Check phone gallery after upload | Video still in gallery | | |
| 8 | Two browsers at once | Analyse in two separate browser sessions | Each sees only its own results | | |
| 9 | Clear history (R10) | Press "Clear history" | History table disappears | | |
| 10 | Temp folder empty | After all tests, open `%TEMP%\vitalsense_jobs` | Folder empty | | |
