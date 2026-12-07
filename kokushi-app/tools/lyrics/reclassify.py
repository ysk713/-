"""data/rapgen.json の過去問の組を、正しい分野へ移す（2026-12-07）。
最初の自動の振り分け（gen.py の classify）は、どの分野の言葉にも当たらない問題を「公衆衛生」に入れていたため、
公衆衛生にほかの分野の問題が4割ほど混ざっていた。ほかの分野にも科違いがあった。
1組ずつ見直した結果（tools/lyrics/reclass.json  {分野: {qid: 移す先 or "外す"}}）を当てる。
歌声のファイル名は過去問の番号で決まるので、分野を移しても録り直しは要らない。必修と _hot（メッセージ）は動かさない。
実行: python3 kokushi-app/tools/lyrics/reclassify.py"""
import json, os, collections
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(APP, "data", "rapgen.json")
R = json.load(open(os.path.join(APP, "tools", "lyrics", "reclass.json"), encoding="utf-8"))
d = json.load(open(P, encoding="utf-8"))
moved, cnt = collections.defaultdict(list), collections.Counter()
for sub in list(d):
    if sub in ("必修", "_hot") or sub not in R:
        continue
    keep = []
    for g in d[sub]:
        to = R[sub].get(str(g[0][4])) if g and len(g[0]) > 4 else None
        if not to or to == sub:
            keep.append(g)
        else:
            cnt[(sub, to)] += 1
            if to != "外す":
                moved[to].append(g)
    d[sub] = keep
for to, gs in moved.items():
    have = {json.dumps(g, ensure_ascii=False) for g in d[to]}
    for g in gs:   # 移した先に同じ組がすでにあれば足さない（同じ組が2つの分野から移ってくることがある）
        k = json.dumps(g, ensure_ascii=False)
        if k not in have:
            have.add(k); d[to].append(g)
json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(sum(cnt.values()), "組を動かした（うち外した", sum(v for (a, b), v in cnt.items() if b == "外す"), "組）")
print({k: len(v) for k, v in d.items()})
