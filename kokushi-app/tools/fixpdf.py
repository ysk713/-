"""PDF の埋め込みフォントの字形名（Adobe-Japan1 の CID を16進で書いた cXXXX）を Unicode 名に直し、
壊れた ToUnicode を外して、pdftotext で数字や外字が正しく出るようにする。
使い方: python fixpdf.py in.pdf out.pdf"""
import sys,re,collections
import pymupdf
CID2U=[l.strip() for l in open('/usr/share/poppler/cidToUnicode/Adobe-Japan1')]
DIG={0x2690+i:'0030'.replace('0',str(i),1) if False else f'{0x30+i:04X}' for i in range(10)}
def uname(cid):
    if cid in DIG: return 'uni'+DIG[cid]
    u=CID2U[cid] if cid<len(CID2U) else '0000'
    return None if u=='0000' else 'uni'+u.upper()
src,dst=sys.argv[1],sys.argv[2]
doc=pymupdf.open(src);stat=collections.Counter();miss=collections.Counter()
for x in range(1,doc.xref_length()):
    try:
        if doc.xref_get_key(x,'Type')!=('name','/Font'):continue
    except Exception: continue
    enc=doc.xref_get_key(x,'Encoding')
    if enc[0]!='xref':continue
    ex=int(enc[1].split()[0]);dif=doc.xref_get_key(ex,'Differences')
    if dif[0]!='array':continue
    def rep(m):
        cid=int(m.group(1),16);n=uname(cid)
        if n: stat['fixed']+=1;return '/'+n
        miss[m.group(0)]+=1;return m.group(0)
    new=re.sub(r'/c([0-9A-Fa-f]{4,5})\b',rep,dif[1])
    if new!=dif[1]:
        doc.xref_set_key(ex,'Differences',new)
        if doc.xref_get_key(x,'ToUnicode')[0]!='null': doc.xref_set_key(x,'ToUnicode','null');stat['tounicode_removed']+=1
doc.save(dst);print(src,dict(stat),dict(miss.most_common(8)))
