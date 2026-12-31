"""曲を増やすときの、曲ごとの過去問の割り当て（new_songs.json {曲のキー: [過去問の番号…]}）を作る（2026-12-30 利用者の希望：必修・公衆衛生は25曲、ほかは20曲）。
まだどの完成曲にも使っていない過去問だけを使う。1曲は24行が目安：2行の組＝4行、4行の症例の組＝8行。
すでに割り当てた曲は変えないので、rapgen.json に歌詞を足してからもう一度実行すると、足りなかった曲の分だけ増える。
実行: python3 kokushi-app/tools/ace/new_songs.py"""
import json, os, random, collections
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.dirname(os.path.dirname(HERE))
GOAL = collections.defaultdict(lambda: 20, {"必修": 25, "公衆衛生": 25})
HARD = ["前屈", "リドカイン", "静脈路", "後退"]   # 歌で崩れた言葉（利用者の指摘）。入った組は使わない
R = json.load(open(os.path.join(APP, "data", "rapgen.json"), encoding="utf-8"))
S = json.load(open(os.path.join(APP, "songs", "songs.json"), encoding="utf-8"))["songs"]
P = os.path.join(HERE, "new_songs.json")
plan = json.load(open(P, encoding="utf-8")) if os.path.exists(P) else {}
short = 0
for sub, G in R.items():
    if sub.startswith("_"): continue
    have = {s["take"] for s in S if s["sub"] == sub}
    used = {str(l[2]) for s in S if s["sub"] == sub for l in s["lines"] if l[2]} | {q for k, v in plan.items() if k.split("#")[0] == sub for q in v}
    free = [g for g in G if str(g[0][4]) not in used and len(g) in (2, 4) and not any(w in x[0] for g_ in [g] for x in g_ for w in HARD)]
    random.Random("new-" + sub).shuffle(free)
    two = [str(g[0][4]) for g in free if len(g) == 2]; four = [str(g[0][4]) for g in free if len(g) == 4]
    todo = [t for t in range(1, GOAL[sub] + 1) if t not in have and f"{sub}#{t}" not in plan]
    lack = 0
    for t in todo:
        # 症例の組をなるべく2つ、残りを2行の組にする。2行の組が無い分野は症例だけ3つ
        for nf in (2, 3, 1, 0):
            nt = 6 - 2 * nf
            if len(four) >= nf and len(two) >= nt: break
        else:
            lack += 1; continue
        pick = [four.pop() for _ in range(nf)] + [two.pop() for _ in range(nt)]
        random.Random(f"order-{sub}#{t}").shuffle(pick)
        plan[f"{sub}#{t}"] = pick
    short += lack
    print(sub, "割り当て", len(todo) - lack, "歌詞が足りない", lack, "残り 2行", len(two), "4行", len(four))
json.dump(plan, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("割り当てた曲", len(plan), " 歌詞が足りない曲", short)
