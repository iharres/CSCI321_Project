"""Small lexical RAG index: weighted exact token matching; no embedding model needed."""
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
STOP=set('a an the what is are about me my of for and or to in on it how can you tell compare set sets lego please find show'.split())
def tokens(s): return set(re.findall(r'[a-z0-9]+',s.lower()))-STOP

def search(query,limit=4):
    q=tokens(query); rows=json.loads((ROOT/'lego_database.json').read_text()); hits=[]
    for r in rows:
        score=12*(r['number'] in q)+4*len(q & tokens(r['name']))+2*len(q & tokens(r['theme']))+len(q & tokens(r['tags']+' '+r['description']))
        if score: hits.append((score,r))
    hits.sort(key=lambda h:(-h[0],h[1]['number']))
    return {'source':'Local hand-curated catalog; descriptive metadata only, not verified market data', 'matches':[dict(r,match_score=s) for s,r in hits[:limit]]}
