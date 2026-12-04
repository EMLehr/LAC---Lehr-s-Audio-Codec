"""Create the assignment-only, bullet-point report from verified final results."""
from pathlib import Path
import json
import shutil
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image, PageBreak
from build_submission import OUT, ROOT, seal


def build():
    rows=json.loads((OUT/'results'/'measurements.json').read_text())
    frame=json.loads((OUT/'figures'/'masking_frame.json').read_text())
    for name,file in [('ShortTimes','times.ttf'),('ShortBold','timesbd.ttf')]:
        pdfmetrics.registerFont(TTFont(name,str(Path('C:/Windows/Fonts')/file)))
    pdfmetrics.registerFontFamily('ShortTimes',normal='ShortTimes',bold='ShortBold')
    title=ParagraphStyle('title',fontName='ShortBold',fontSize=16,leading=19,spaceAfter=11)
    bullet=ParagraphStyle('bullet',fontName='ShortTimes',fontSize=11,leading=13.2,
        leftIndent=12,firstLineIndent=0,bulletIndent=0,spaceAfter=7)
    story=[Paragraph('LAC — assignment results',title)]
    web=['<h1>LAC — assignment results</h1><ul>']
    def b(text):
        story.append(Paragraph(text,bullet,bulletText='•')); web.append('<li>'+text+'</li>')
    b('<b>Audio:</b> first 10 seconds of EBU SQAM harpsichord, castanets and English female speech; channels averaged and resampled to 48 kHz mono without normalization. Speech was reserved for final testing; existing PAM parameters were not tuned using its results.')
    b('<b>Codec:</b> 2048-sample sine-window MDCT, 1024 coefficients and 1024-sample hop; band-dependent quantization; fixed-bit-budget allocation; custom binary storage and standalone decoding. Padding and overlap-add restore the original length and alignment.')
    b('<b>Unquantized reconstruction:</b> 55 boundary/length cases passed, including first/last-sample impulses and arbitrary lengths; maximum absolute error 3.407 × 10⁻¹³. All 18 final files decoded in a fresh MATLAB process to 480,000 samples.')
    b('<b>Baseline PAM:</b> frequency-dependent hearing threshold, signal-energy masking and fixed asymmetric Bark spreading. The global curve uses T[k] = max(Tquiet[k], M[band]/n); band distortion allowance A = sum(T[k]), using linear energies.')
    b('<b>Combined PAM:</b> tonal/noise masker distinction, temporal masking, adaptive spreading and enhanced band mapping. Hypothesis: these changes improve allocation and reduce perceptually relevant error at matched bitrate. The combined mapping uses A = n² / sum(1/T[k]), emphasizing lower thresholds.')
    b('<b>Controlled comparison:</b> baseline versus all four PAM changes together; identical transform, quantizer, allocator and file format. All non-PAM enhancements are off. Twelve development files remained byte-identical to their previous versions.')
    b('<b>Submitted audio:</b> 18 .lac files and 18 decoded WAVs: three sources × two models × 64/96/128 kb/s. Files and metadata identify source, model, target and actual rate. Playback levels and alignment are preserved.')
    b('<b>Measurements below:</b> rate is target = actual for both models; size and PCM compression ratio apply to each file. SNR is baseline → combined, measured as 10 log10(sum(x²)/sum((x−y)²)) on aligned samples.')
    assert len(rows)==18
    for i in range(0,18,2):
        base,combined=rows[i:i+2]
        assert base['model']=='baseline' and combined['model']=='tonal_temporal_spreading_mapping'
        b(f"<b>{base['source'].title()}, {base['actualKbps']} kb/s:</b> {base['bytes']:,} bytes; {base['compressionRatio']:.0f}:1; SNR {base['snrDB']:.3f} → {combined['snrDB']:.3f} dB.")
    b('<b>Compression accounting:</b> reference is 48 kHz mono 16-bit PCM, 768 kb/s. Actual rate counts every header, side-information and padding bit over the original 10 seconds. No target-rate discrepancy occurs; padding is included, not counted as useful coding gain.')

    story.append(PageBreak()); web.append('</ul><div class="pagebreak"></div><ul>')
    b(f"<b>Global masking curve:</b> castanets frame {frame['frame']}, centered at {frame['centerTimeSeconds']:.5f} s. Frequency is in Hz; plotted levels are 10 log10(X²/1024) and 10 log10(T/1024), dB per bin relative to digital mean-square 1, not PSD. Unity mean-square is assumed to correspond to 96 dB SPL.")
    story.append(Image(str(OUT/'figures'/'masking_comparison.png'),width=468,height=332))
    web.append('</ul><img src="figures/masking_comparison.png" alt="Input spectrum, baseline and combined PAM masking curves, and allocation"><ul>')
    changed=sum(a!=b for a,b in zip(frame['baselineWidths'],frame['improvedWidths']))
    b(f"<b>Effect on allocation:</b> at this frame, temporal control limits {frame['preEchoLimitedBands']} bands. Tonality and adaptive spreading also change the curve; harmonic mapping changes band allowances. {changed} of 25 band widths differ at 96 kb/s, redistributing the same bit budget as shown above.")
    b('<b>Measured outcome:</b> combined PAM increases overall SNR in 8/9 comparisons; castanets at 64 kb/s decreases by 0.173 dB. Error over the 20 ms before detected onsets decreases in 7/9 comparisons; castanets at 64 and 128 kb/s increases. Effects are mixed; perceptual improvement is not established.')
    b('<b>Listening observations:</b> not yet assessed for all 18 conditions. This required item remains unfilled; listening_observations.csv contains one entry per condition for actual listener observations.')
    b('<b>Limitations:</b> numerical error does not establish audibility; masking thresholds are estimates and may be exceeded at fixed budgets. Combined testing does not isolate a single improvement. Fixed windows can retain pre-echo; the onset detector finds only one harpsichord onset.')
    b('<b>Reproducible implementation:</b> MATLAB source and dependencies are included. Tested with R2025b Update 1; resampling requires Signal Processing Toolbox, but the supplied prepared inputs do not. From source/, run lac_setup; standalone decoding uses decode_audio(encodedPath, wavPath). Run stage13_submission with encode, decode and evaluate in separate MATLAB processes. START_HERE.txt provides exact setup and reproduction commands.')
    b('<b>Supporting files:</b> encoded/ and decoded/ contain the required audio; results/measurements.csv contains full-precision results; figures/ contains the plot and frame data; validation/ contains reconstruction and standalone-decoding checks; source/ contains the implementation.')
    def footer(c,d):
        c.setFont('ShortTimes',9); c.drawRightString(540,35,str(d.page))
    SimpleDocTemplate(str(OUT/'LAC_short_report.pdf'),pagesize=letter,leftMargin=72,rightMargin=72,
        topMargin=48,bottomMargin=48,title='LAC assignment results',author='LAC project').build(story,onFirstPage=footer,onLaterPages=footer)
    web.append('</ul>')
    (OUT/'LAC_short_report.html').write_text('<!doctype html><meta charset="utf-8"><title>LAC assignment results</title><style>body{font:17px Georgia;line-height:1.3;max-width:900px;margin:35px auto}h1{font-size:24px}li{margin-bottom:10px}img{width:100%}@media print{.pagebreak{break-before:page}li{break-inside:avoid}}</style>'+''.join(web),encoding='utf-8')


if __name__=='__main__':
    build()
    for name in ['build_submission.py','build_short_report.py']:
        shutil.copy2(ROOT/'stages'/name,OUT/'source'/'stages'/name)
    seal()
