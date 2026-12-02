"""Approximate original-text turn boundaries from unreviewed Whisper word timestamps.

Usage: python3 align_approximate_whisper.py SCRIPT.json WHISPER.json DURATION_SECONDS
Output is a draft candidate report, not verified speaker alignment.
"""
import json,re,difflib,unicodedata,sys
from pathlib import Path

def norm(s):
 s=unicodedata.normalize('NFKC',s).translate(str.maketrans({'ي':'ی','ك':'ک','ة':'ه','ۀ':'ه','أ':'ا','إ':'ا','آ':'ا','ؤ':'و','ئ':'ی'}))
 return ''.join(c for c in s if '\u0621'<=c<='\u06ff' and not unicodedata.combining(c))
script=json.loads(Path(sys.argv[1]).read_text()); a=json.loads(Path(sys.argv[2]).read_text())
original=''; edges=[0]
for turn in script['turns']:
 original+=norm(turn['text_fa']); edges.append(len(original))
observed=''; times=[]
for seg in a['segments']:
 for w in seg.get('words',[]):
  s=norm(w['word']); observed+=s; times.extend([((w['start']+w['end'])/2)]*len(s))
matcher=difflib.SequenceMatcher(None,original,observed,autojunk=False); blocks=matcher.get_matching_blocks(); anchors=[]
for i,j,n in blocks:
 for offset in range(n): anchors.append((i+offset,times[j+offset]))
if not anchors: raise ValueError('No alignment anchors')
duration=float(sys.argv[3]); bounds=[0]
for edge in edges[1:-1]:
 before=next(((i,t) for i,t in reversed(anchors) if i<edge),None); after=next(((i,t) for i,t in anchors if i>=edge),None)
 if before and after:
  i,t=before; j,u=after; boundary=t+(u-t)*(edge-i)/(j-i)
 else: boundary=(before or after)[1]
 bounds.append(boundary)
bounds.append(duration)
if any(a>=b for a,b in zip(bounds,bounds[1:])): raise ValueError(f'Non-increasing {bounds}')
out={'status':'unreviewed_whisper_candidates_not_speaker_boundaries','candidate_seconds':bounds,'method':'unreviewed Whisper tiny character fuzzy alignment; Persian ASR errors expected','alignment_ratio':matcher.ratio()}; print(json.dumps(out,indent=2))
