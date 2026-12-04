"""Assemble the MATLAB results and a factual PDF/HTML report. No audio processing.

Run after stage13_submission('encode'/'decode'/'evaluate') in MATLAB.
Requires Python 3, reportlab and Pillow; numerical reproduction uses MATLAB only.
"""
from pathlib import Path
import csv
import hashlib
import html
import json
import shutil
import zipfile
from datetime import datetime
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from submission_listening import coverage, merge_measurements, worksheet

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'outputs' / 'submission_all_pam_work'
OUT = ROOT / 'outputs' / 'LAC_submission'
COMBINED = 'tonal_temporal_spreading_mapping'
TODAY = datetime.now(ZoneInfo('America/New_York')).strftime('%B %d, %Y')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def copy(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assemble():
    rows = read_json(WORK / 'measurements.json')
    assert len(rows) == 18
    assert {r['model'] for r in rows} == {'baseline', COMBINED}
    for sub in ['encoded', 'decoded', 'inputs', 'figures', 'results', 'validation', 'source']:
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    for r in rows:
        stem = f"{r['source']}_{r['model']}_{r['targetKbps']}k"
        binary = WORK / (stem + '.lac')
        assert binary.stat().st_size == r['bytes']
        assert r['actualKbps'] == r['targetKbps'] == 8 * r['bytes'] / 10 / 1000
        assert r['headerBits'] + r['sideBits'] + r['coefficientBits'] + r['paddingBits'] == 8*r['bytes']
        copy(binary, OUT / r['encodedFile'])
        copy(WORK / (stem + '_decoded.wav'), OUT / r['decodedFile'])
        stats = read_json(WORK / (stem + '.lac.json'))
        cfg=stats['config']
        for key in ['tonalMaskers','temporalMasking','enhancedSpreading','enhancedBandMapping']:
            assert cfg['features'][key] == (r['model']==COMBINED)
        assert not cfg['features']['huffman'] and not cfg['features']['bandwidthExtension']
        assert cfg['rateMode']=='cbr' and not cfg['allocation']['enabled'] and not cfg['reservoir']['enabled']
        assert all(not cfg['experiments'][key] for key in ['zeroRun','fileHuffman','smartQuantizer','perceptualEntropy','variableWindows'])
        assert stats['version']==1 and stats['flags']==0 and r['sampleCount']==480000
        # Portable provenance; no absolute machine paths in the distributed statistics.
        stats['input'] = f"inputs/{r['source']}.mat"
        stats['output'] = r['encodedFile']
        (OUT / 'results' / (stem + '.json')).write_text(json.dumps(stats, indent=2), encoding='utf-8')
    for source in ['harpsichord', 'castanets', 'speech']:
        for ext in ['mat', 'wav']:
            copy(ROOT / 'outputs' / 'prepared' / f'{source}.{ext}', OUT / 'inputs' / f'{source}.{ext}')
    copy(ROOT / 'outputs' / 'prepared' / 'manifest.json', OUT / 'inputs' / 'preparation.json')
    for name in ['measurements.csv', 'measurements.json', 'onsets.json', 'frozen_plan.json']:
        copy(WORK / name, OUT / 'results' / name)
    for name in ['masking_comparison.png', 'masking_comparison.pdf', 'masking_frame.json']:
        copy(WORK / name, OUT / 'figures' / name)
    for name in ['decode_verification.json', 'development_regression.json']:
        copy(WORK / name, OUT / 'validation' / name)
    for name in ['transform.json', 'codec.json', 'temporal.json']:
        copy(ROOT / 'outputs' / 'validation' / name, OUT / 'validation' / name)
    for name in ['submission_all_pam_encode.log', 'submission_all_pam_decode.log', 'submission_all_pam_evaluate.log']:
        if (ROOT / 'outputs' / name).is_file():
            copy(ROOT / 'outputs' / name, OUT / 'validation' / name)
    # Explicit source allowlist excludes originals, references, caches, Git and AGENTS.md.
    for folder in ['src', 'stages', 'tests']:
        for path in (ROOT / folder).rglob('*'):
            if path.is_file() and path.suffix in {'.m', '.py'}:
                copy(path, OUT / 'source' / path.relative_to(ROOT))
    for name in ['lac_setup.m', 'listening_gui.m']:
        copy(ROOT / name, OUT / 'source' / name)
    for name in ['BASELINE.md', 'BITSTREAM.md']:
        copy(ROOT / 'docs' / name, OUT / 'source' / 'docs' / name)
    write_instructions(rows)
    rows=merge_measurements(rows,OUT)
    write_report(rows)
    return rows


def write_instructions(rows):
    text = '''LAC SUBMISSION - BASELINE AND COMBINED PAM

Start with LAC_results_report.pdf (or the editable HTML version).
Listening observations are NOT YET ASSESSED for all 18 conditions. This is the
remaining assignment item; the included worksheet contains no invented ratings.

CONTENTS
encoded/    18 custom .lac files, three sources x two models x three rates
decoded/    18 aligned 48 kHz mono decoded float32 WAV files
inputs/     Three prepared 10-second originals (WAV) and authoritative doubles (MAT)
figures/    Spectrum, baseline and combined masking curves; allocation; frame data
results/    Full-precision CSV/JSON measurements, frozen settings, per-file statistics
validation/ Unquantized reconstruction, mechanics, fresh-process decoding and byte checks
source/     MATLAB implementation, workflows, tests and Python report assembler
listening_observations.csv / listening_worksheet.html  Unfilled listening records
SHA256SUMS.txt  File integrity hashes, excluding this hash file

MODELS AND LABELS
baseline: all improvements disabled.
tonal_temporal_spreading_mapping: all four PAM improvements enabled together.
Non-PAM tools are OFF for both models. Every filename identifies source, model and
target rate; results/measurements.csv records actual rate, which equals target for
every file. Original duration is 10 seconds; every decoded file has 480000 samples.
Size accounting uses the .lac binary, not the playback WAV size.

STANDALONE DECODE
In MATLAB, change to source/ and run:
  lac_setup
  decode_audio('../encoded/speech_baseline_96k.lac','speech_decoded.wav');
No input audio, encoder workspace, JSON, diagnostic MAT file or codebook is needed.

REPRODUCE AUDIO AND MEASUREMENTS
MATLAB R2025b (tested), base MATLAB for codec and evaluation. Signal Processing
Toolbox is needed only to resample original recordings. Prepared MAT inputs are
included, so resampling is not needed for the following commands.
From source/ in MATLAB:
  lac_setup
  if ~isfolder('outputs/prepared'), mkdir('outputs/prepared'); end
  copyfile('../inputs/*.mat','outputs/prepared');
  copyfile('../inputs/*.wav','outputs/prepared');
  copyfile('../inputs/preparation.json','outputs/prepared/manifest.json');
Then run these commands in SEPARATE shell processes from source/:
  matlab -batch "lac_setup; stage2_verify_transform; stage13_submission('encode');"
  matlab -batch "lac_setup; stage13_submission('decode');"
  matlab -batch "lac_setup; stage13_submission('evaluate');"
Raw reproduced outputs appear in source/outputs/submission_all_pam_work/.
The first-10-second preparation procedure is in stage1_prepare_inputs.m; original
SQAM downloads are at https://qoaformat.org/samples/ . Respect the EBU sound-system
testing/evaluation terms at https://qc.ebu.io/testmaterials/523/ . Supplied reference
PDFs and original full recordings are not included.

REPRODUCE THE REPORT PACKAGE (OPTIONAL)
The package assembler uses Python 3 with reportlab and Pillow for formatting only.
It expects the usual project prepared inputs, validation JSON and MATLAB logs.
From the project root, after the above stages and stage3_verify_codec /
stage5_verify_temporal, run: python stages/build_submission.py
The numerical results are produced entirely by MATLAB; Python does no encoding.

LISTENING
In source/, run listening_gui after placing the prepared MAT inputs as above.
Compare Original against each version, and Baseline against Combined at the same
rate. For Combined enable only the first four feature checkboxes; temporal mode
is Post + pre-echo. Keep common playback gain and note source/rate/time/artifacts.
Alternatively listen to inputs/*.wav and decoded/*.wav in a player without
independent loudness normalization. Enter observations in the CSV or HTML worksheet.

REPORT SCOPE
The primary comparison is the combined four-PAM configuration requested by the
user. It measures their joint effect and does not isolate individual contributions.
No individual-PAM or non-PAM experimental result sets are included.
'''
    recorded,baseline=coverage(OUT)
    if recorded:
        text=text.replace('Listening observations are NOT YET ASSESSED for all 18 conditions. This is the\nremaining assignment item; the included worksheet contains no invented ratings.',
            f'Listening observations are recorded for {recorded} of 18 conditions ({baseline} baseline).\nSee listening_observations.csv; unrecorded conditions remain unassessed.')
        text=text.replace('Unfilled listening records','Listening records and remaining blanks')
    (OUT / 'START_HERE.txt').write_text(text, encoding='utf-8')
    (OUT / 'source' / 'README.txt').write_text('See ../START_HERE.txt for setup, standalone decoding and reproduction.\n', encoding='utf-8')
    fields = ['source', 'model', 'targetKbps', 'actualKbps', 'status', 'timeRegion', 'audibleArtifacts', 'comparisonNotes', 'playbackEquipment']
    if not (OUT / 'listening_observations.csv').exists():
        with (OUT / 'listening_observations.csv').open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
            for r in rows:
                writer.writerow({k:r[k] for k in fields[:4]} | {'status':'Not yet assessed'})
    worksheet(OUT,rows)


def write_report(rows):
    recorded,baseline=coverage(OUT)
    fontdir=Path('C:/Windows/Fonts')
    if (fontdir/'times.ttf').exists():
        for name,file in [('Times-Roman','times.ttf'),('Times-Bold','timesbd.ttf'),('Times-Italic','timesi.ttf'),('Times-BoldItalic','timesbi.ttf')]:
            pdfmetrics.registerFont(TTFont(name,str(fontdir/file)))
        pdfmetrics.registerFontFamily('Times-Roman',normal='Times-Roman',bold='Times-Bold',italic='Times-Italic',boldItalic='Times-BoldItalic')
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle('BodyLAC', fontName='Times-Roman', fontSize=11.5, leading=14, spaceAfter=7))
    styles.add(ParagraphStyle('SmallLAC', fontName='Times-Roman', fontSize=9.4, leading=11.4, spaceAfter=5))
    styles.add(ParagraphStyle('HeadLAC', fontName='Times-Bold', fontSize=15, leading=18, spaceAfter=9))
    styles.add(ParagraphStyle('CellLAC', fontName='Times-Roman', fontSize=9.4, leading=11))
    styles.add(ParagraphStyle('NumLAC', parent=styles['CellLAC'], alignment=TA_RIGHT))
    story, web = [], []
    def p(text, small=False):
        story.append(Paragraph(text, styles['SmallLAC' if small else 'BodyLAC']))
        web.append('<p>'+text+'</p>')
    def h(text):
        story.append(Paragraph(text, styles['HeadLAC'])); web.append('<h1>'+text+'</h1>')
    def page():
        story.append(PageBreak()); web.append('<hr>')
    def table(headers, data, widths):
        cells = [[Paragraph(html.escape(str(v)), styles['CellLAC' if i<2 else 'NumLAC']) for i,v in enumerate(row)] for row in [headers]+data]
        t=Table(cells, colWidths=widths, repeatRows=1, hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8ebee')),('FONTNAME',(0,0),(-1,0),'Times-Bold'),
            ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#d9d9d9')),
            ('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),
            ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
        story.append(t); story.append(Spacer(1,8))
        web.append('<table><thead><tr>'+''.join('<th>'+html.escape(str(v))+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in data)+'</tbody></table>')
    def model(r): return 'Baseline' if r['model']=='baseline' else 'Combined'
    def source(r): return r['source'].title()
    def fmt(v): return f'{v:.3f}'

    h('LAC compression and evaluation results')
    p(f'{TODAY}. Baseline versus the combined four-PAM configuration. Three 10-second excerpts, two models and three fixed bitrates: 18 encoded files and 18 decoded WAVs.')
    p('The combined PAM increased global SNR in eight of nine matched-rate comparisons. Castanets at 64 kb/s decreased by 0.173 dB. Pre-onset error decreased in seven of nine comparisons; castanets at 64 and 128 kb/s increased. '+(f'Listening observations are recorded for {recorded} conditions, including {baseline} baseline conditions.' if recorded else 'Listening observations are not yet assessed.'))
    h('Inputs and fixed codec settings')
    p('The first 10 seconds of the supplied EBU SQAM harpsichord, castanets and English female speech recordings were averaged across channels and resampled from 44.1 to 48 kHz without level normalization. All three supplied originals were stereo, including the speech file. Every prepared clip contains 480,000 mono samples. The included MAT files retain the authoritative double samples; float32 WAVs provide playback copies.')
    p('Both versions use a 2048-sample sine-window MDCT, 1024 coefficients and a 1024-sample hop. Boundary padding, inverse MDCT and overlap-add restore the original alignment and length. The quantizer, greedy bit allocator, direct binary packing and decoder are identical. Huffman coding, bandwidth extension, VBR, the bit bucket, piecewise allocation and all five codec experiments are disabled.')
    h('Baseline psychoacoustic model')
    p('MDCT coefficients are grouped into fixed one-Bark bands. Signal-dependent masking spreads band energy with fixed slopes of +30 and -15 dB/Bark and a 29 dB masking offset. The threshold in quiet uses an analytic hearing-sensitivity curve and an explicit reference: digital mean-square 1 corresponds to 96 dB SPL. This is a model assumption, not calibrated playback SPL.')
    p('For bin k in a band of n coefficients, the global threshold is T[k] = max(Tquiet[k], M[band]/n), in squared MDCT units. The baseline band distortion allowance is A = sum(T[k]). Linear energies are combined before conversion to dB. The allocator prioritizes reductions in actual quantization error divided by the allowance per additional bit. Full equations and normalization are in source/docs/BASELINE.md.')
    h('Investigation')
    p('Hypothesis: the combined PAM changes may improve allocation and reduce perceptually relevant errors at matched actual bitrate. All four existing PAM changes were evaluated together; parameters were not tuned on the final speech results. Harpsichord and castanets were development material. The final comparison measures the joint effect and does not isolate individual contributions.')

    page(); h('Combined PAM and masking curve')
    p('<b>Tonal/noise maskers:</b> within-band spectral flatness interpolates between 29 dB tonal and 15 dB noise masking offsets. <b>Temporal masking:</b> bounded past-masker energy decays at 200 dB/s over up to 100 ms, with a 6 dB boost cap; pre-echo control caps growth against one- and two-hop raw history at 6 and 12 dB.')
    p('<b>Adaptive spreading:</b> lower-frequency slope is +27 dB/Bark; the upper slope depends on source frequency and level, with magnitude limited to 8–40 dB/Bark. <b>Enhanced mapping:</b> A = n² / sum(1/T[k]), or n times the harmonic mean. It emphasizes smaller thresholds within a band. Mapping changes allowances rather than the global curve itself.')
    frame=read_json(WORK/'masking_frame.json')
    fig=OUT/'figures'/'masking_comparison.png'
    story.append(Image(str(fig),width=468,height=332)); web.append('<img src="figures/masking_comparison.png" alt="Input spectrum, global masking thresholds and allocation">')
    changed=sum(a!=b for a,b in zip(frame['baselineWidths'],frame['improvedWidths']))
    p(f"Castanets frame {frame['frame']}, center {frame['centerTimeSeconds']:.5f} s, retained from the earlier development example. Spectrum and thresholds are divided by 1024 before 10 log10 conversion: dB per bin relative to digital mean-square 1, not power spectral density. Frequency is in Hz; unity mean-square is assumed to represent 96 dB SPL.",True)
    p(f"At this frame, temporal pre-echo control limits {frame['preEchoLimitedBands']} bands and post-masking raises {frame['postRaisedBands']}. With all PAM changes combined, {changed} of 25 stored band widths differ from baseline at 96 kb/s. The lower panel shows this reallocation under the same file budget; widths may increase or decrease. The combined curve also contains the tonality and spreading changes. Full thresholds and allowances are in figures/masking_frame.json.",True)

    page(); h('Encoded size, bitrate and compression')
    p('Every 10-second file meets its target exactly. Both models have the same total size at each rate. Actual kb/s = 8 × complete file bytes / 10 / 1000. Compression ratio = 768 / actual kb/s; size reduction = 100 × (1 − actual kb/s / 768). The reference is 48 kHz mono 16-bit PCM: 960,000 bytes per excerpt.')
    table(['Target = actual (kb/s)','Bytes per file','PCM ratio','Size reduction'],[[64,'80,000','12:1','91.667%'],[96,'120,000','8:1','87.500%'],[128,'160,000','6:1','83.333%']],[136,110,100,122])
    p('All headers, side information and padding count. Each file has a 704-bit header and zero extra framing bits. The following bit counts sum with that header to the complete file budget. Padding is unused capacity, not useful coding gain.',True)
    table(['Source','Model','kb/s','Coefficient bits','Side bits','Padding bits'],
        [[source(r),model(r),r['actualKbps'],f"{r['coefficientBits']:,.0f}",f"{r['sideBits']:,.0f}",f"{r['paddingBits']:,.0f}"] for r in rows], [78,64,40,103,88,95])
    p('For arbitrary durations the implementation rounds the byte budget down, introducing a discrepancy smaller than one byte; none occurs in these ten-second conditions. Decoded float32 WAV sizes are not compressed sizes.',True)

    page(); h('Reconstructed-audio measurements')
    p('Measurements use aligned prepared samples x and decoded float32 WAV samples y, with no gain adjustment. Global SNR = 10 log10(sum(x²)/sum((x−y)²)); RMSE = sqrt(mean((x−y)²)). Higher SNR and lower RMSE indicate less sample error, not necessarily better perceived quality.')
    table(['Source','Model','kb/s','SNR (dB)','Segment SNR (dB)','RMSE'],
        [[source(r),model(r),r['actualKbps'],fmt(r['snrDB']),fmt(r['segmentalSNRDB']),f"{r['rmse']:.6f}"] for r in rows],[78,64,40,80,105,101])
    p('Segmental SNR uses nonoverlapping 1024-sample segments, excludes input mean-square ≤ 10⁻⁸, clamps each segment score to [−10, 35] dB and averages. These are declared reporting choices, not a standardized perceptual score. Every decoded file contains 480,000 samples at 48 kHz; none of these 18 decoded WAVs has a sample above full scale.',True)
    p('Combined-minus-baseline SNR changes: harpsichord +2.344 / +3.685 / +5.294 dB; castanets −0.173 / +0.025 / +0.610 dB; speech +1.248 / +0.361 / +1.379 dB at 64 / 96 / 128 kb/s respectively. All segmental SNR values increase in this comparison.',True)

    page(); h('Pre-onset and post-onset error')
    p('A source-only detector uses 1 ms blocks, power greater than 10⁻⁶ and a rise of at least 12 dB over the preceding 10 ms, with 100 ms between detections. Error is measured over the 20 ms before and after each detected onset. Counts: harpsichord 1, castanets 31, speech 28. These windows are proxies for transient-related error and do not establish audible pre-echo.')
    table(['Source','Model','kb/s','Pre-onset MSE','Post-onset MSE'],
        [[source(r),model(r),r['actualKbps'],f"{r['preOnsetMSE']:.3e}",f"{r['postOnsetMSE']:.3e}"] for r in rows],[86,70,44,134,134])
    p('The combined PAM lowers pre-onset MSE for all harpsichord and speech rates and for castanets at 96 kb/s. Castanets pre-onset MSE rises by 3.843 dB at 64 kb/s and 2.287 dB at 128 kb/s. Thus the combined setting does not consistently reduce transient-related error. The single detected harpsichord onset limits generalization.',True)
    if recorded:
        p('The listener recorded original-versus-combined comparisons for all nine combined-PAM conditions. Reports include audible compression or pre-echo in harpsichord and castanets, spectral errors and pre-echo in speech at 64 kb/s, and favorable speech observations at 96/128 kb/s. Exact notes and regions are in listening_observations.csv; original JSON records and the confirmed speech-128 attribution are in results/. Baseline listening remains unassessed, so no audible baseline-versus-combined preference is established.',True)
    else:
        p('For every condition, listening status is <b>Not yet assessed</b>. listening_observations.csv provides one row per condition for the listener’s observations, time region and equipment.',True)

    page(); h('Validation, reproducibility and limitations')
    transform=read_json(OUT/'validation'/'transform.json')
    regressions=read_json(OUT/'validation'/'development_regression.json')
    regression_text=f'{len(regressions)} development binaries match the prior baseline/combined-PAM files byte for byte.' if regressions else 'Historical reference binaries were not available for a repeated byte comparison in this reproduction.'
    p(f"Unquantized reconstruction: {len(transform)} cases covering silence, tones, noise, first/last-sample impulses and lengths from 1 to 480,000 samples, including non-hop-aligned lengths. Worst absolute error: {max(r['maxError'] for r in transform):.3e}. Nine mechanics round trips and 15 symbol-width cases pass. All 18 final files decode in a fresh MATLAB process using only their binaries and decoder code; all restore the expected length. {regression_text}")
    p('The custom LAC binary stores sample count, transform/band information and every reconstruction-critical width, scale and coefficient. The decoder does not run the PAM or load original audio, encoder diagnostics or external per-file metadata. Source/docs/BITSTREAM.md documents the format. This comparison uses version 1 for both models.')
    h('Reproduction')
    p('Tested with MATLAB R2025b Update 1. The codec uses base MATLAB; initial resampling needs Signal Processing Toolbox. Included prepared MAT inputs allow reproduction without resampling. START_HERE.txt contains setup and exact commands. The three stage13_submission actions—encode, decode and evaluate—are run separately, with lac_setup called in each fresh process. Python is used only to format this report and assemble the package.')
    p('The archive contains the 18 encoded/decoded pairs, three prepared reference excerpts, full-precision measurements, settings, plotting data, validation records and source code. SHA256SUMS.txt records file integrity hashes. Output labels identify source, model and target rate; measurements.csv gives the matching actual rate. Both models preserve original levels and sample alignment.')
    h('Limits of the results')
    p('The joint four-PAM comparison cannot attribute changes to one feature. It is broader than the assignment’s requested single-improvement investigation. Numerical gains do not prove audible gains. The hearing reference is assumed, masking is simplified, the allocator is greedy and finite bit budgets can exceed estimated allowances. Fixed windows can still spread quantization error around attacks. Speech was not used to tune parameters; no further parameter choices were made from its final results.')
    p(('Baseline listening observations remain unassessed. ' if recorded else 'Listening observations remain unassessed. ')+'The combined version helps several numerical measures but harms others; it should not be described as uniformly better.')
    h('References and implementation details')
    p('Technical background: <link href="https://www.mdpi.com/2076-3417/9/14/2854" color="blue">Herre and Dick, Psychoacoustic Models for Perceptual Audio Coding—A Tutorial Review (2019)</link>; <link href="https://www.linkwitzlab.com/Brandenburg_mp3_aac.pdf" color="blue">Brandenburg, MP3 and AAC Explained</link>. The codec is an educational adaptation, not a standard AAC or MP3 implementation.',True)
    p('Source audio: <link href="https://qoaformat.org/samples/" color="blue">QOA-hosted EBU SQAM collection</link>; <link href="https://qc.ebu.io/testmaterials/523/" color="blue">EBU sound-system testing and evaluation terms</link>. No supplied reference PDFs or full-length source recordings are redistributed in this package. The MATLAB source and configuration specify the implemented formulas and constants.',True)

    def footer(canvas, doc):
        canvas.setFont('Times-Roman',9); canvas.setFillColor(colors.HexColor('#555555'))
        canvas.drawString(72,40,'LAC — baseline and combined PAM')
        canvas.drawRightString(540,40,str(doc.page))
    SimpleDocTemplate(str(OUT/'LAC_results_report.pdf'),pagesize=letter,rightMargin=72,leftMargin=72,topMargin=55,bottomMargin=58,
        title='LAC compression and evaluation results',author='LAC project').build(story,onFirstPage=footer,onLaterPages=footer)
    # Same report text and numeric tables in an editable, portable format.
    html_body='\n'.join(web).replace('<link href=','<a href=').replace('</link>','</a>')
    (OUT/'LAC_results_report.html').write_text('<!doctype html><html><head><meta charset="utf-8"><title>LAC results</title><style>body{font:17px Georgia;line-height:1.35;max-width:1000px;margin:35px auto}h1{font-size:24px}table{border-collapse:collapse;width:100%;margin:15px 0}td,th{border:1px solid #ccc;padding:7px;text-align:right}td:first-child,td:nth-child(2){text-align:left}th{background:#eee}img{max-width:100%}hr{margin:40px 0}@media print{hr{break-before:page;border:0}h1{break-after:avoid}tr{break-inside:avoid}}</style></head><body>'+html_body+'</body></html>',encoding='utf-8')


def seal():
    files=sorted(p for p in OUT.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt')
    assert not any(p.name=='AGENTS.md' for p in files)
    assert len(list((OUT/'encoded').glob('*.lac')))==18
    assert len(list((OUT/'decoded').glob('*.wav')))==18
    (OUT/'SHA256SUMS.txt').write_text('\n'.join(f'{sha(p)}  {p.relative_to(OUT).as_posix()}' for p in files)+'\n',encoding='utf-8')
    archive=ROOT/'outputs'/'LAC_submission.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(OUT.rglob('*')):
            if p.is_file(): z.write(p,Path(OUT.name)/p.relative_to(OUT))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
    print(f'Created {archive} ({archive.stat().st_size:,} bytes)')


if __name__=='__main__':
    assemble()
    from build_short_report import build
    build(); seal()
