"""Write a local instructor index and self-contained reproduction instructions."""
import html
import json
from submission_listening import load_notes, key, coverage


def write_index(out):
    rows=json.loads((out/'results'/'measurements.json').read_text())
    notes=load_notes(out); count,baseline=coverage(out)
    def link(path,label):
        return f'<a href="{html.escape(path,quote=True)}">{html.escape(label)}</a>'
    missing=[r for r in rows if not notes.get(key(r),{}).get('audibleArtifacts','').strip()]
    status=f'Listening notes: {count}/18 conditions recorded; {baseline}/9 baseline conditions recorded.'
    text='''START HERE — LAC SUBMISSION

Open START_HERE.html in a browser. All links work locally after extracting the ZIP.

1. READ: LAC_short_report.pdf — primary, one-page assignment report.
2. LISTEN / INSPECT: the index links every original and all 18 encoded/decoded pairs.
3. CHECK NUMBERS: results/measurements.csv; listening_observations.csv.
4. REPRODUCE: REPRODUCE.txt; source/DEPENDENCIES.txt; source/.

LAC_results_report.pdf is an optional technical appendix, not a second required report.
'''+status+'\n'
    if missing:
        text+='The listening requirement is incomplete for the conditions listed in the index.\n'
    (out/'START_HERE.txt').write_text(text,encoding='utf-8')
    parts=['<h1>LAC — submission guide</h1>',
        '<p>Baseline versus combined PAM (all four PAM improvements; all other enhancements off).</p>',
        '<p class="primary">'+link('LAC_short_report.pdf','Open the primary one-page report')+'</p>',
        '<p>'+status+(' <strong>Baseline listening observations are still missing.</strong>' if baseline<9 else '')+'</p>',
        '<nav><a href="#audio">1. Audio</a><a href="#curve">2. Masking curve</a><a href="#results">3. Results</a><a href="#code">4. Implementation</a></nav>',
        '<h2 id="audio">1. Audio outputs at multiple bitrates</h2>',
        '<p>All excerpts are 10 seconds, 48 kHz mono. Decoded WAVs preserve playback levels and sample alignment. Target and actual rates are shown below for each model.</p>',
        '<p>Prepared originals: '+ ' · '.join(link(f'inputs/{s}.wav',s.title()+' WAV') for s in ['harpsichord','castanets','speech'])+'</p>',
        '<table><thead><tr><th>Source</th><th>Target kb/s</th><th>Baseline: actual kb/s</th><th>Baseline files</th><th>Combined: actual kb/s</th><th>Combined files</th></tr></thead><tbody>']
    for i in range(0,len(rows),2):
        a,b=rows[i:i+2]
        parts.append(f'<tr><td>{a["source"].title()}</td><td>{a["targetKbps"]}</td><td>{a["actualKbps"]}</td><td>'+link(a['encodedFile'],'Encoded .lac')+'<br>'+link(a['decodedFile'],'Decoded WAV')+f'</td><td>{b["actualKbps"]}</td><td>'+link(b['encodedFile'],'Encoded .lac')+'<br>'+link(b['decodedFile'],'Decoded WAV')+'</td></tr>')
    parts+=['</tbody></table>',
        '<h2 id="curve">2. Example global masking curve</h2>',
        '<p>'+link('figures/short_masking_curve.pdf','Masking curve — PDF')+' · '+link('figures/masking_comparison.pdf','Masking curve and allocation — PDF')+' · '+link('figures/masking_frame.json','Frame data and allowances — JSON')+'</p>',
        '<p>Castanets, frame 406, center 8.63999 s. The primary report labels frequency, level units and normalization and explains the allocation change.</p>',
        '<h2 id="results">3. Compression and evaluation report</h2>',
        '<p>'+link('LAC_short_report.pdf','Primary report')+' · '+link('LAC_short_report.html','HTML version')+' · '+link('results/measurements.csv','All 18 measurement rows — CSV')+' · '+link('results/measurements.json','Measurements — JSON')+'</p>',
        '<p>'+link('listening_observations.csv','Listening observations — CSV')+' · '+link('results/listening_import.json','Listening-note provenance')+' · '+link('LAC_results_report.pdf','Optional detailed technical appendix')+'</p>',
        '<p>Encoded sizes include headers, side information and padding. Compression ratios use 768 kb/s PCM. Every submitted file meets its target exactly. Objective error changes and limitations are reported; no audible baseline-versus-combined preference is established by original-versus-combined listening notes.</p>',
        '<table><thead><tr><th>Source</th><th>Rate kb/s</th><th>Baseline listening</th><th>Combined listening, compared with original</th></tr></thead><tbody>']
    for i in range(0,len(rows),2):
        a,b=rows[i:i+2]
        na=notes.get(key(a),{}).get('audibleArtifacts','') or 'Not yet assessed'
        nb=notes.get(key(b),{}).get('audibleArtifacts','') or 'Not yet assessed'
        parts.append(f'<tr><td>{a["source"].title()}</td><td>{a["targetKbps"]}</td><td>{html.escape(na)}</td><td>{html.escape(nb)}</td></tr>')
    parts+=['</tbody></table>',
        '<h2 id="code">4. Reproducible implementation</h2>',
        '<p>'+link('REPRODUCE.txt','Exact encoding, decoding and reproduction commands')+' · '+link('source/DEPENDENCIES.txt','Dependencies')+' · '+link('source/README.txt','Source entry points')+'</p>',
        '<p>MATLAB performs all encoding, decoding and numerical evaluation. Prepared double-precision inputs are included. Python is optional and used only to format the reports and package.</p>',
        '<p>Verification: '+link('validation/decode_verification.json','18 standalone decodes')+' · '+link('validation/transform.json','Unquantized reconstruction')+' · '+link('SHA256SUMS.txt','File integrity hashes')+'</p>']
    if (out/'validation'/'submission_audit.json').exists():
        parts.append('<p>'+link('validation/submission_audit.json','Submission audit and isolated reproduction checks')+'</p>')
    parts.append('<p>Prepared input provenance: '+link('inputs/preparation.json','Preparation manifest')+'. Source recordings: <a href="https://qoaformat.org/samples/">QOA SQAM collection</a>; <a href="https://qc.ebu.io/testmaterials/523/">EBU testing/evaluation terms</a>.</p>')
    (out/'START_HERE.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>LAC submission guide</title><style>body{font:16px Arial,sans-serif;line-height:1.5;max-width:1100px;margin:36px auto;padding:0 20px;color:#17212b}h1{font-size:28px}h2{margin-top:32px;font-size:22px}a{color:#075b9b}nav{display:flex;gap:25px;flex-wrap:wrap;margin:22px 0}.primary{font-size:20px;font-weight:bold}table{border-collapse:collapse;width:100%;margin:16px 0}th,td{border:1px solid #cdd4dc;text-align:left;padding:9px;vertical-align:top}th{background:#edf2f6}tbody tr:nth-child(even){background:#fafbfc}@media print{nav{display:none}tr{break-inside:avoid}a{color:inherit}}</style></head><body>'+''.join(parts)+'</body></html>',encoding='utf-8')
    (out/'source'/'README.txt').write_text('LAC MATLAB source\n\nOpen ../START_HERE.html for the submission guide and ../REPRODUCE.txt for exact commands.\nDependencies: DEPENDENCIES.txt.\n\nEntry points:\n  lac_setup.m — add project paths for this session\n  src/codec_config.m — all-off baseline defaults\n  src/encode_audio.m — encode prepared 48 kHz mono input\n  src/decode_audio.m — standalone .lac decode\n  stages/stage13_submission.m — reproduce the 18-condition comparison\n  listening_gui.m — optional listening interface\n\nSupporting code: src/+pac/. Other stages/tests are development tools, not required to reproduce the final comparison.\n',encoding='utf-8')
    (out/'source'/'DEPENDENCIES.txt').write_text('MATLAB\n  Tested: R2025b Update 1, Windows.\n  Encoding, decoding and numerical evaluation: base MATLAB.\n  Resampling the full original recordings: Signal Processing Toolbox.\n  Included prepared MAT inputs require no resampling.\n  Listening GUI: Java-enabled MATLAB desktop and an available audio output device.\n  No Audio Toolbox, external codec or downloaded codebook is needed.\n\nOPTIONAL REPORT FORMATTING\n  Python 3.9 or later; ReportLab, Pillow and tzdata.\n  Install: python -m pip install -r requirements-report.txt\n  Report generators currently use Windows Times New Roman font files.\n  Python and these fonts are NOT required to reproduce the audio or numerical results.\n',encoding='utf-8')
    (out/'source'/'requirements-report.txt').write_text('reportlab\nPillow\ntzdata\n',encoding='utf-8')
    (out/'REPRODUCE.txt').write_text('''LAC — REPRODUCTION

Use MATLAB R2025b (tested). See source/DEPENDENCIES.txt.
Extract the whole submission folder before running these commands.

QUICK STANDALONE DECODE
Set MATLAB's Current Folder to the submitted source/ directory:
  lac_setup
  if ~isfolder('outputs'), mkdir('outputs'); end
  decode_audio('../encoded/speech_baseline_96k.lac','outputs/example.wav');
Only the encoded .lac file and decoder source are needed.

ENCODE ONE FILE — BASELINE
From the same source/ directory:
  lac_setup
  if ~isfolder('outputs'), mkdir('outputs'); end
  cfg = codec_config();
  cfg.targetKbps = 96;
  encode_audio('../inputs/speech.mat','outputs/example_baseline.lac',cfg);

ENCODE ONE FILE — COMBINED PAM
Continue with the same cfg, enabling ONLY these four settings:
  cfg.features.tonalMaskers = true;
  cfg.features.temporalMasking = true;
  cfg.features.enhancedSpreading = true;
  cfg.features.enhancedBandMapping = true;
  encode_audio('../inputs/speech.mat','outputs/example_combined.lac',cfg);
The temporal submodes default to Post + pre-echo; all non-PAM settings stay off.

REPRODUCE ALL 18 CONDITIONS
First, in MATLAB with Current Folder set to source/:
  lac_setup
  if ~isfolder('outputs/prepared'), mkdir('outputs/prepared'); end
  copyfile('../inputs/*.mat','outputs/prepared');
  copyfile('../inputs/*.wav','outputs/prepared');
  copyfile('../inputs/preparation.json','outputs/prepared/manifest.json');

Then, in a system terminal with working directory set to source/, run these three
commands separately. Each starts a fresh MATLAB process:
  matlab -batch "lac_setup; stage2_verify_transform; stage13_submission('encode');"
  matlab -batch "lac_setup; stage13_submission('decode');"
  matlab -batch "lac_setup; stage13_submission('evaluate');"
If matlab is not on PATH, use the full path to the MATLAB executable.

Reproduced .lac files, decoded WAVs, measurements and masking plot are written to
source/outputs/submission_all_pam_work/. Compare them with ../encoded/, ../decoded/,
../results/measurements.csv and ../figures/. Listening text is observational data,
not an output of the numerical evaluation. The included CSV retains the actual notes.
Prepared MAT files contain the authoritative double samples; WAVs are float32
playback copies. Do not substitute the WAVs when checking exact encoded bytes.

OPTIONAL REPORT/PACKAGE REBUILD
This requires Python and Windows fonts; it is not necessary for numerical reproduction.
From source/, after the reproduction above:
  matlab -batch "lac_setup; stage3_verify_codec; stage5_verify_temporal;"
  python -m pip install -r requirements-report.txt
Run these setup lines in MATLAB to carry the saved listening records into the rebuild:
  if ~isfolder('outputs/LAC_submission/results'), mkdir('outputs/LAC_submission/results'); end
  copyfile('../listening_observations.csv','outputs/LAC_submission/listening_observations.csv');
  copyfile('../results/listening_notes','outputs/LAC_submission/results/listening_notes');
  copyfile('../results/listening_import.json','outputs/LAC_submission/results/listening_import.json');
Then, in the terminal from source/:
  python stages/build_submission.py
The rebuilt package appears in source/outputs/LAC_submission/ and its sibling ZIP.
Numerical measurements are regenerated; existing human notes are preserved.

OPTIONAL LISTENING GUI
After copying the prepared inputs as above, run listening_gui from source/.
Compare Original with Encoded; for baseline leave every improvement off. For
Combined enable only the four PAM controls, with Post + pre-echo. Use Fixed bitrate
64/96/128 kb/s. Save notes for each condition. The submitted listening CSV currently
contains nine combined-PAM observations; baseline observations are still missing.
''',encoding='utf-8')
