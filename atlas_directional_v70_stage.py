#!/usr/bin/env python3
"""Stage an Atlas-only research prompt revision; never deploy or trade."""
import argparse, datetime, hashlib, json, pathlib, re, subprocess, sys

MARK = 'ATLAS_DIRECTIONAL_RESPONSE_V70'
ADD = (' '+MARK+': Interpret aggressive flow by its actual price impact and the dominant 1h/4h structure. '
       'In an intact uptrend, negative flow with stable support or limited downside is a potential bullish pullback or seller absorption; actively evaluate a LONG, not a SHORT continuation. '
       'In an intact downtrend, positive flow with resistance holding or limited upside is a potential bearish retracement or buyer absorption; actively evaluate a SHORT, not a LONG continuation. '
       'Use timestamped short and medium horizon flow when available; confirm the actual price response, support/resistance, spread, and executable risk/reward. '
       'Do not infer absorption from flow alone. A countertrend entry needs an independently evidenced structural break and follow-through. '
       'A trend-aligned recovery or breakdown can be a valid candidate without perfect agreement across every timeframe; distinguish mandatory execution safeguards from advisory evidence. '
       'If the best-ranked candidate is not executable, evaluate the next eligible candidate under existing ranking and execution rules. '
       'Do not default to HOLD for generic uncertainty when a valid confirmed entry exists; explain the actual missing prerequisite when no entry qualifies. '
       'Never fabricate price levels, targets, stops or flow; do not force a trade, loosen protective stops, increase exposure, or bypass execution safeguards. '
       'This supplements the existing Atlas momentum policy; Oracle remains independent.')
DECL = re.compile(r'(?m)^([ \t]*const atlasBidirectionalTrendInstruction = )("(?:[^"\\]|\\.)*")(;[ \t]*)$')
HOOKS = ("persona += atlasBidirectionalTrendInstruction;", "fallbackBody.systemInstruction.parts[0].text += atlasBidirectionalTrendInstruction;")
GUARD = "if (researchMode && top1Mode && !noEligibleEntry && who === 'atlas')"

def patch(text):
    if MARK in text: raise ValueError('V70 marker already exists; no duplicate patch')
    matches=list(DECL.finditer(text))
    if len(matches)!=1: raise ValueError('Expected exactly one existing Atlas instruction declaration; source shape differs')
    m=matches[0]; old=json.loads(m.group(2))
    if 'ATLAS_BIDIRECTIONAL_TREND_V2' not in old: raise ValueError('Prior policy marker absent')
    for hook in HOOKS:
        if text.count(hook)!=1 or not re.search(re.escape(GUARD)+r'\s*'+re.escape(hook),text):
            raise ValueError('Atlas-only prompt hooks differ; manual review required')
    literal=json.dumps(old+ADD,ensure_ascii=True)
    out=text[:m.start(2)]+literal+text[m.end(2):]
    assert out[:m.start(2)]+m.group(2)+out[m.start(2)+len(literal):]==text
    assert out.count(MARK)==1
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',default='/opt/twin-desk/vps/lib/engine.mjs')
    p.add_argument('--out',default=None,help='New staged .mjs file; never the source')
    a=p.parse_args(); src=pathlib.Path(a.source).resolve(); original=src.read_bytes(); text=original.decode('utf-8')
    staged=patch(text).encode('utf-8')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=pathlib.Path(a.out or f'/opt/twin-desk/backups/staged-changes/engine-atlas-directional-v70-{stamp}.mjs').resolve()
    if out==src or out.exists(): raise ValueError('Output exists or points at source')
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('xb') as f: f.write(staged)
    try:
        subprocess.run(['node','--check',str(out)],check=True)
        if src.read_bytes()!=original: raise ValueError('Source changed during staging')
    except BaseException:
        out.unlink(missing_ok=True); raise
    print('STAGED ONLY:',out)
    print('SOURCE SHA256:',hashlib.sha256(original).hexdigest())
    print('STAGE SHA256:',hashlib.sha256(staged).hexdigest())
    print('PASS: existing Atlas-only hooks verified; only one instruction literal changed; Node syntax valid')
    print('No source replacement, Docker restart, risk setting change or order submission.')

if __name__=='__main__':
    try: main()
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        sys.exit('STOP: '+str(e))
