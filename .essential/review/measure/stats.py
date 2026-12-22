import json
from pathlib import Path
from statistics import median
import sys

def result(file):
    r = json.loads(file.read_text())
    phases = {}
    for e in r['trace']:
        phases.setdefault(e['which'], []).append(e)
    if not all(r['inputs']):
        print(file.stem, "inputs differ", r['line_counts'])
    def final(k):
        return phases[k][-1]['end']
    def pos(a):
        return [int(p[0]) for p in a]
    def travel(k):
        if k not in phases: return None
        seq=phases[k]
        start=final('bottom') if k=='up' else r['initial']
        frames=[start]+[e['end'] for e in seq]
        def stats(i):
            p=[f[i] for f in frames]
            rows=set()
            for row in p:
                rows.update(range(row[1],row[2]+1))
            jumps=[(b[0]-a[0])*(-1 if k=='up' else 1) for a,b in zip(p,p[1:])]
            return [len(rows),r['line_counts'][i]-len(rows),round(max(jumps,default=0)),round(min(jumps,default=0))]
        return [stats(0),stats(1)]
    ds=[t for t in r['trace'] if t['which'] in ('down','up','near','far') and any(p[:7]!=q[:7] for p,q in zip(t['first'],t['end']))]
    first_blank={k:sum(any(s[7] > int(s[0]//s[5]) or s[8] < min(s[6],int((s[0]+s[4]-1)//s[5])+1) for s in e['first']) for e in events) for k,events in phases.items()}
    first_blank={k:v for k,v in first_blank.items() if v}
    raw=[e['ms'] for e in r['trace'] if e['which'] in ('down','up','near','far') and all(p[0]>=0 for p in e['end'])]
    out={'lines':r['line_counts'],'down':travel('down'),'up':travel('up'),'drift':None,'lag':len(ds),'uncovered':first_blank,'doubles':len(r['doubles']),'rest':r['rest'],'ms':round(median(raw),3) if raw else None,'p95':sorted(raw)[int(.95*(len(raw)-1))] if raw else None}
    if 'out' in phases:
        out['drift']=[x-y for x,y in zip(pos(final('out')),pos(final('lead')))]
        out['change']=[pos(final(t)) for t in ('lead','in','out','return')]
    out['settled_rest'] = r.get('settled_rest')
    out['marked_views'] = r.get('doubles',[])[:3]
    if 'jump' in phases:
        out['jump']=[pos(t['first']) for t in phases['jump']]
    if r['mode']=='repeated':
        out['anchor']=[tuple(x[3] for x in e['end']) for e in phases['down'] if abs(e['end'][0][3]-155)<3]
    if r.get('edit_frames'):
        out['edit_max'] = max(r['edit_frames'])
        out['splice'] = r['splice_ms']
        out['startup'] = [round(r['setup_ms'],2),round(r['first_ms'],2)]
    return out

if __name__ == '__main__':
    print(json.dumps({file.stem:result(file) for file in map(Path,sys.argv[1:]) if file.exists()}))
