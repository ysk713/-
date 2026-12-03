import os
"""韻の辞書を引く: python rfind.py <読み(ひらがな)> [最低一致数=3] [件数=40]"""
import json,sys
sys.path.insert(0,os.environ.get('KOKUSHI_WORK','work'))
from rhyme import rl
W=json.load(open(os.environ.get('KOKUSHI_WORK','work')+'/rhymedict.json'))['words']
q=sys.argv[1];m=int(sys.argv[2]) if len(sys.argv)>2 else 3;n=int(sys.argv[3]) if len(sys.argv)>3 else 40
r=sorted([(rl(q,p),c,s) for s,p,c in W if rl(q,p)>=m],key=lambda x:(-x[0],-x[1]))[:n]
print(' '.join(f'{s}({k})' for k,c,s in r))
