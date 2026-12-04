"""Create the three-item submission report from verified final results."""
from pathlib import Path
import json
import math
import shutil
import html
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.graphics.shapes import Drawing, Line, PolyLine, String, Group
from reportlab.graphics import renderPDF, renderSVG
from build_submission import OUT, ROOT, seal
from submission_listening import load_notes, key, coverage


def masking_plot(frame):
    """Plot the existing normalized MATLAB measurements without equations."""
    w,h=468,195; left,right,bottom,top=48,458,33,157
    drawing=Drawing(w,h)
    def x(f): return left+(math.log10(f)-math.log10(20))/(math.log10(24000)-math.log10(20))*(right-left)
    def y(db): return bottom+(max(-130,min(0,db))+130)/130*(top-bottom)
    def label(px,py,text,size=8,anchor='middle'):
        drawing.add(String(px,py,text,fontName='ShortTimes',fontSize=size,textAnchor=anchor))
    label(w/2,182,f"Castanets, frame {frame['frame']}, center {frame['centerTimeSeconds']:.5f} s",10)
    for f in [20,100,1000,10000,24000]:
        drawing.add(Line(x(f),bottom,x(f),top,strokeColor=colors.HexColor('#dddddd'),strokeWidth=.4))
        label(x(f),bottom-12,f'{f:,}')
    for db in [-120,-90,-60,-30,0]:
        drawing.add(Line(left,y(db),right,y(db),strokeColor=colors.HexColor('#dddddd'),strokeWidth=.4))
        label(left-5,y(db)-3,str(db),anchor='end')
    drawing.add(Line(left,bottom,right,bottom,strokeWidth=.5))
    drawing.add(Line(left,bottom,left,top,strokeWidth=.5))
    label((left+right)/2,5,'Frequency (Hz)',9)
    axis=Group(String(0,0,'Level (dB per bin re mean-square 1)',fontName='ShortTimes',fontSize=8,textAnchor='middle'))
    axis.transform=(0,1,-1,0,10,(top+bottom)/2); drawing.add(axis)
    curves=[('spectrumPower','Input spectrum','#8393a8'),('baselineThresholdPower','Baseline','#c64f16'),('improvedThresholdPower','Combined PAM','#007b72')]
    for i,(key,name,color) in enumerate(curves):
        points=[]
        for f,power in zip(frame['frequencyHz'],frame[key]):
            if 20<=f<=24000: points.extend([x(f),y(10*math.log10(max(power,1e-16)))])
        drawing.add(PolyLine(points,strokeColor=colors.HexColor(color),strokeWidth=.6 if i==0 else 1.1))
        lx=left+30+i*130
        drawing.add(Line(lx,168,lx+16,168,strokeColor=colors.HexColor(color),strokeWidth=1.2))
        label(lx+20,165,name,8,anchor='start')
    return drawing


def build():
    rows=json.loads((OUT/'results'/'measurements.json').read_text())
    notes=load_notes(OUT)
    frame=json.loads((OUT/'figures'/'masking_frame.json').read_text())
    for name,file in [('ShortTimes','times.ttf'),('ShortBold','timesbd.ttf')]:
        pdfmetrics.registerFont(TTFont(name,str(Path('C:/Windows/Fonts')/file)))
    pdfmetrics.registerFontFamily('ShortTimes',normal='ShortTimes',bold='ShortBold')
    title=ParagraphStyle('title',fontName='ShortBold',fontSize=14,leading=17,spaceAfter=8)
    heading=ParagraphStyle('heading',fontName='ShortBold',fontSize=11.5,leading=14,spaceBefore=5,spaceAfter=5)
    bullet=ParagraphStyle('bullet',fontName='ShortTimes',fontSize=10.5,leading=12,
        leftIndent=11,firstLineIndent=0,bulletIndent=0,spaceAfter=3)
    story=[Paragraph('LAC — submission results',title)]
    web=['<h1>LAC — submission results</h1>']
    def section(text):
        story.append(Paragraph(text,heading)); web.append('<h2>'+text+'</h2>')
    def b(text):
        story.append(Paragraph(text,bullet,bulletText='•')); web.append('<ul><li>'+text+'</li></ul>')
    section('1. Audio outputs at multiple bitrates')
    b('18 encoded files and 18 decoded WAVs: harpsichord, castanets and speech; baseline and combined PAM; 64, 96 and 128 kb/s. Playback levels and alignment preserved.')
    b('Source, model and target rate appear in filenames; actual rates appear in results/measurements.csv. Combined PAM includes all four PAM improvements; non-PAM features are off.')
    section('2. Example global masking curve')
    drawing=masking_plot(frame); story.append(drawing)
    renderPDF.drawToFile(drawing,str(OUT/'figures'/'short_masking_curve.pdf'))
    renderSVG.drawToFile(drawing,str(OUT/'figures'/'short_masking_curve.svg'))
    web.append('<img src="figures/short_masking_curve.svg" alt="Input spectrum, baseline and combined global masking curves">')
    b('Normalization: power divided by 1024 before conversion to decibels; digital mean-square 1 is assumed to represent 96 dB SPL.')
    changed=sum(a!=b for a,b in zip(frame['baselineWidths'],frame['improvedWidths']))
    b(f"The combined curve lowers masking thresholds across much of the mid-frequency range. At 96 kb/s, {changed} of 25 band precisions change, redistributing the same bit budget.")
    section('3. Compression and evaluation report')
    b('Below, target and actual rates match. Size and ratio apply to <b>each</b> baseline and combined file. Error comparisons are combined versus baseline.')
    if coverage(OUT)[0]:
        b('Quoted listening notes are from original-versus-combined comparisons. Baseline listening notes are not recorded.')
    assert len(rows)==18
    for i in range(0,18,2):
        base,combined=rows[i:i+2]
        assert base['model']=='baseline' and combined['model']=='tonal_temporal_spreading_mapping'
        outcome='lower overall error' if combined['rmse']<base['rmse'] else 'higher overall error'
        note=notes.get(key(combined),{}).get('audibleArtifacts','').strip()
        observation=f' <i>“{html.escape(note)}”</i>' if note else ''
        b(f"<b>{base['source'].title()}, {base['actualKbps']} kb/s:</b> {base['bytes']:,} bytes; {base['compressionRatio']:.0f}:1; {outcome}.{observation}")
    b('<b>Accounting:</b> headers, side information and padding included; reference: 48 kHz mono, 16-bit PCM, 768 kb/s. No target-rate discrepancies.')
    recorded,_=coverage(OUT)
    if not recorded:
        b('<b>Listening — all 18 conditions:</b> not yet assessed; audible improvement or deterioration remains undetermined.')
    else:
        b('<b>Listening coverage:</b> all nine combined-PAM conditions recorded; the nine baseline conditions remain unassessed. Audible improvement over baseline is undetermined.')
    b('<b>Limitations:</b> measured error does not establish perceived quality. Castanets has higher pre-onset error at 64 and 128 kb/s despite mixed overall results; combined testing cannot isolate individual PAM effects.')
    def footer(c,d):
        c.setFont('ShortTimes',9); c.drawRightString(540,28,str(d.page))
    SimpleDocTemplate(str(OUT/'LAC_short_report.pdf'),pagesize=letter,leftMargin=72,rightMargin=72,
        topMargin=38,bottomMargin=38,title='LAC submission results',author='LAC project').build(story,onFirstPage=footer,onLaterPages=footer)
    (OUT/'LAC_short_report.html').write_text('<!doctype html><meta charset="utf-8"><title>LAC submission results</title><style>body{font:16px Georgia;line-height:1.25;max-width:900px;margin:30px auto}h1{font-size:22px}h2{font-size:18px}ul{margin:5px 0;padding-left:22px}img{width:100%}@media print{li{break-inside:avoid}}</style>'+''.join(web),encoding='utf-8')


if __name__=='__main__':
    build()
    for name in ['build_submission.py','build_short_report.py','submission_listening.py','submission_index.py']:
        shutil.copy2(ROOT/'stages'/name,OUT/'source'/'stages'/name)
    seal()
