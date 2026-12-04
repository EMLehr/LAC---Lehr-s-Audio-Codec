"""Import GUI listening records by exact codec condition; preserve human notes."""
import argparse
import csv
import hashlib
import html
import json
from pathlib import Path
import shutil

FIELDS=['source','model','targetKbps','actualKbps','status','timeRegion',
        'audibleArtifacts','comparisonNotes','playbackEquipment','noteFiles','attribution']


def key(row):
    return row['source'],row['model'],int(float(row['targetKbps']))


def load_notes(out):
    path=out/'listening_observations.csv'
    if not path.exists(): return {}
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return {key(row):row for row in csv.DictReader(stream)}


def coverage(out):
    notes=load_notes(out)
    recorded=sum(bool(n.get('audibleArtifacts','').strip()) for n in notes.values())
    baseline=sum(bool(n.get('audibleArtifacts','').strip()) for k,n in notes.items() if k[1]=='baseline')
    return recorded,baseline


def merge_measurements(rows,out):
    notes=load_notes(out)
    for row in rows:
        note=notes.get(key(row),{})
        row['listening']=note.get('audibleArtifacts','').strip() or 'Not yet assessed'
    (out/'results'/'measurements.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    with (out/'results'/'measurements.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    return rows


def worksheet(out,rows):
    notes=load_notes(out)
    body='<h1>Listening observations</h1><p>Saved observations are preserved below. Blank conditions remain unassessed.</p>'
    for row in rows:
        note=notes.get(key(row),{}); model='Baseline' if row['model']=='baseline' else 'Combined PAM'
        body+=f'<h2>{html.escape(row["source"].title())}, {model}, {row["actualKbps"]} kb/s</h2>'
        body+='<p>Time region: '+html.escape(note.get('timeRegion',''))+'; equipment: '+html.escape(note.get('playbackEquipment','') or 'Not recorded')+'</p>'
        body+='<p contenteditable="true" class="entry">'+html.escape(note.get('audibleArtifacts','') or 'Not yet assessed')+'</p>'
    (out/'listening_worksheet.html').write_text('<!doctype html><meta charset="utf-8"><style>body{font:18px Georgia;max-width:850px;margin:40px auto}h2{font-size:20px}.entry{border:1px solid #aaa;min-height:60px;padding:12px}@media print{h2{break-after:avoid}.entry{break-inside:avoid}}</style>'+body,encoding='utf-8')


def import_notes(out,paths,confirmed=()):
    rows=json.loads((out/'results'/'measurements.json').read_text())
    conditions={key(row):row for row in rows}; notes=load_notes(out)
    grouped={}; records=[]
    for path in paths:
        data=json.loads(path.read_text(encoding='utf-8-sig'))
        text=' '.join(data['notes']).strip()
        assert text and 'AUTOMATED' not in text, f'Not a human observation: {path}'
        sides=[s for s in ['A','B'] if not data[s]['original']]
        assert len(sides)==1, f'Attribution needs clarification: {path}'
        side=sides[0]; entry=data[side]; cfg=entry['config']
        condition=(data['source'],entry['model'],int(cfg['targetKbps']))
        assert condition in conditions, f'Outside submission conditions: {path}'
        row=conditions[condition]; stem=Path(row['encodedFile']).stem
        stats=json.loads((out/'results'/(stem+'.json')).read_text())
        assert cfg==stats['config'], f'Configuration mismatch: {path}'
        assert entry['actualKbps']==row['actualKbps'] and entry['bytes']==row['bytes']
        if data['activeSide']!=side:
            assert path.name in confirmed, f'Original was active; confirm encoded-note attribution: {path}'
        cache=Path(entry['path']); verified=False
        if cache.is_file():
            assert cache.read_bytes()==(out/row['encodedFile']).read_bytes(), f'Listened binary differs: {path}'
            verified=True
        region=f"{data['startSeconds']:g}–{data['endSeconds']:g} s"
        record={'file':path.name,'source':condition[0],'model':condition[1],'targetKbps':condition[2],
            'note':text,'region':region,'activeSideAtSave':data['activeSide'],
            'encodedSide':side,'attribution':'User confirmed combined-PAM attribution after save' if path.name in confirmed else 'Encoded side active; original comparison',
            'listenedBinaryMatchesSubmission':verified,
            'binaryVerification':'Byte-identical' if verified else 'Cache file unavailable; configuration, rate and byte count match',
            'commonPlaybackGain':data['commonPlaybackGain'],
            'timeUTC':data['timeUTC'],'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        records.append(record); grouped.setdefault(condition,[]).append(record)
        dest=out/'results'/'listening_notes'/path.name; dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,dest)
    for condition,items in grouped.items():
        unique=list(dict.fromkeys(r['note'] for r in items))
        row=conditions[condition]; note=notes.setdefault(condition,{k:row[k] for k in FIELDS[:4]})
        existing=note.get('audibleArtifacts','').strip()
        assert not existing or existing==' / '.join(unique), f'Existing different note requires reconciliation: {condition}'
        note.update(status='Recorded',timeRegion='; '.join(dict.fromkeys(r['region'] for r in items)),
            audibleArtifacts=' / '.join(unique),comparisonNotes='Original versus combined PAM; no baseline comparison recorded',
            playbackEquipment=note.get('playbackEquipment',''),noteFiles='; '.join(r['file'] for r in items),
            attribution='; '.join(dict.fromkeys(r['attribution'] for r in items)))
    target=out/'listening_observations.csv'
    with target.open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=FIELDS); writer.writeheader()
        for row in rows:
            writer.writerow(notes.get(key(row),{k:row[k] for k in FIELDS[:4]}|{'status':'Not yet assessed'}))
    (out/'results'/'listening_import.json').write_text(json.dumps({'records':records,'recordsImported':len(records),
        'uniqueConditions':len(grouped),'duplicateSaves':len(records)-len(grouped),
        'clarification':'Speech 128 kb/s: user confirmed the note describes combined PAM despite Original being selected at save.' if confirmed else ''},indent=2),encoding='utf-8')
    merge_measurements(rows,out); worksheet(out,rows)
    print(f'Imported {len(records)} records into {len(grouped)} conditions; duplicate saves consolidated.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('notes',nargs='+',type=Path)
    parser.add_argument('--confirm-encoded-note',action='append',default=[])
    args=parser.parse_args()
    out=Path(__file__).resolve().parents[1]/'outputs'/'LAC_submission'
    import_notes(out,args.notes,args.confirm_encoded_note)
