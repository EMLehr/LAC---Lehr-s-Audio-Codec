# Submission package

The final comparison is **baseline versus all four PAM improvements together**, as requested. Every non-PAM option is off. All three prepared ten-second excerpts, including final-test speech, are evaluated at CBR 64, 96 and 128 kb/s. Existing PAM parameters were retained without speech-based tuning.

From the project root, run in separate processes:

```text
matlab -batch "lac_setup; stage2_verify_transform; stage13_submission('encode');" -logfile outputs/submission_all_pam_encode.log
matlab -batch "lac_setup; stage13_submission('decode');" -logfile outputs/submission_all_pam_decode.log
matlab -batch "lac_setup; stage13_submission('evaluate'); stage3_verify_codec; stage5_verify_temporal;" -logfile outputs/submission_all_pam_evaluate.log
python stages/build_submission.py
```

The preparation stage must already have produced `outputs/prepared/`. Numerical processing is MATLAB; the optional report/package assembler requires Python 3, ReportLab and Pillow. On Windows it embeds Times New Roman from the system font folder.

Outputs:

- `outputs/submission_all_pam_work/`: raw encoded files, diagnostics, fresh-process decode verification, measurements, frozen settings and masking-curve data.
- `outputs/LAC_submission/`: organized submission with 18 encoded/decoded pairs, prepared reference inputs, PDF and editable HTML report, CSV/JSON results, masking figure, validation records and source code.
- `outputs/LAC_submission.zip`: the same submission in one archive, with integrity hashes.

`LAC_short_report.pdf` and its HTML counterpart provide a one-page, bullet-point version covering only audio outputs, the masking curve and compression/evaluation results, without equations. The original six-page report remains available. Run `python stages/build_short_report.py` to rebuild only the short report and refresh the archive without changing the longer report.

The report contains only the baseline/combined comparison, not individual PAM or non-PAM experiment results. The combined design measures joint effects and does not isolate the assignment's requested single improvement. Nine combined-PAM listening observations have been imported from 12 GUI JSON saves; three duplicate saves were consolidated. All nine baseline listening conditions remain unassessed. No audible preference over baseline is inferred from original-versus-combined notes or objective measurements.

`stages/submission_listening.py` imports explicitly supplied GUI JSON paths, validates their exact configuration and available encoded bytes against the submission, and preserves the original records under `results/listening_notes/`. Import metadata records deduplication and any confirmed attribution when the original side was selected at save time. The canonical `listening_observations.csv` is preserved during report rebuilds and merged into the results and reports. Example: `python stages/submission_listening.py path/to/note.json`, then `python stages/build_submission.py`.

Generated materials remain local under `outputs/` and are not committed to GitHub. The archive excludes AGENTS.md, original full recordings, supplied reference materials and Git history. Prepared SQAM excerpts are included for sound-system testing/evaluation with source/usage links in the package.
