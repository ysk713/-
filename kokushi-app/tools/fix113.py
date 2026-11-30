"""ToUnicode で数字が空白（U+0020）にされている PDF を、字形を OCR して数字に直す。使い方: python fix113.py in.pdf out.pdf"""
import sys,re,collections,subprocess,tempfile,os
import pymupdf
src,dst=sys.argv[1],sys.argv[2]
doc=pymupdf.open(src)
fonts=[]  # (fontxref, tuxref, original stream)
for x in range(1,doc.xref_length()):
    try:
        if doc.xref_get_key(x,'Type')!=('name','/Font') or doc.xref_get_key(x,'Subtype')!=('name','/Type0'):continue
    except Exception: continue
    tu=doc.xref_get_key(x,'ToUnicode')
    if tu[0]!='xref':continue
    tx=int(tu[1].split()[0]);s=doc.xref_stream(tx).decode('latin1')
    if '<0020>' in s: fonts.append((x,tx,s))
# 1) 空白にされた字形を、フォントごとに別々の私用領域の文字にする
for i,(x,tx,s) in enumerate(fonts):
    s2=re.sub(r'<([0-9A-Fa-f]{4})>\s*<0020>',lambda m:f'<{m.group(1)}> <{0xE000+i*0x100+int(m.group(1),16)%0x100:04X}>',s)
    doc.update_stream(tx,s2.encode('latin1'))
tmp=dst+'.tmp.pdf';doc.save(tmp)
d2=pymupdf.open(tmp);votes=collections.defaultdict(collections.Counter)
td=tempfile.mkdtemp()
for p in d2:
    for b in p.get_text('rawdict')['blocks']:
        for l in b.get('lines',[]):
            for sp in l['spans']:
                for ch in sp['chars']:
                    o=ord(ch['c'])
                    if 0xE000<=o<0xF000 and len(votes[o])<3 and sum(votes[o].values())<5:
                        r=pymupdf.Rect(ch['bbox']);
                        if r.width<1:continue
                        r=pymupdf.Rect(r.x0-1,r.y0-1,r.x1+1,r.y1+1)
                        f=os.path.join(td,'g.png');p.get_pixmap(clip=r,dpi=500).save(f)
                        t=subprocess.run(['tesseract',f,'-','--psm','10','-c','tessedit_char_whitelist=0123456789'],capture_output=True,text=True).stdout.strip()
                        votes[o][t[:1] if t else ' ']+=1
mapping={o:c.most_common(1)[0][0] for o,c in votes.items()}
# 2) 本当の対応表を書く（読めなかったものは空白のまま）
for i,(x,tx,s) in enumerate(fonts):
    def rep(m):
        o=0xE000+i*0x100+int(m.group(1),16)%0x100;c=mapping.get(o,' ')
        return f'<{m.group(1)}> <{ord(c):04X}>'
    doc.update_stream(tx,re.sub(r'<([0-9A-Fa-f]{4})>\s*<0020>',rep,s).encode('latin1'))
doc.save(dst);os.remove(tmp)
print(src,'fonts',len(fonts),'digits',sum(1 for c in mapping.values() if c.isdigit()),'blank',sum(1 for c in mapping.values() if c==' '))
