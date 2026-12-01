O='おこそとのほもよろごぞどぼぽょょ';E='えけせてねへめれげぜでべぺ'
def norm(y):
    out=[]
    for i,c in enumerate(y):
        p=out[-1] if out else ''
        if c=='う' and p and p[-1] in 'おこそとのほもよろごぞどぼぽょゅうくすつぬふむゆるぐずづぶぷ': out.append('ー')
        elif c=='い' and p and p[-1] in E: out.append('ー')
        else: out.append(c)
    return ''.join(out)
