import json,collections
V={}
for r,v in [("あかさたなはまやらわがざだばぱぁゃゎ","a"),("いきしちにひみりぎじぢびぴぃ","i"),("うくすつぬふむゆるぐずづぶぷぅゅゔ","u"),("えけせてねへめれげぜでべぺぇ","e"),("おこそとのほもよろをごぞどぼぽぉょ","o")]:
    for c in r: V[c]=v
def vow(y):
    out=[]
    for c in y:
        if c in V: out.append(V[c])
        elif c=='ー' and out: out.append(out[-1])
        elif c=='ん': out.append('N')
        elif c=='っ': out.append('Q')
    # 小さいゃゅょは前の母音を置き換え
    return ''.join(out)
def vow2(y):
    r=[]
    for i,c in enumerate(y):
        if c in 'ゃゅょぁぃぅぇぉ' and r: r[-1]=V[c]; continue
        if c == 'う' and r and r[-1] in 'ou': r.append(r[-1]); continue  # おう・うう は伸ばす音
        if c == 'い' and r and r[-1] == 'e': r.append('e'); continue  # えい は伸ばす音
        if c in V: r.append(V[c])
        elif c=='ー' and r: r.append(r[-1])
        elif c=='ん': r.append('N')
        elif c=='っ': r.append('Q')
    return ''.join(r)
def rl(a,b):
    a,b=vow2(a),vow2(b);n=0
    while n<min(len(a),len(b)) and a[-1-n]==b[-1-n]: n+=1
    return n
if __name__=='__main__':
    L={x['id']:x for x in json.load(open(S+'/newlines.json'))} if False else None
