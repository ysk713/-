"""国ごとの旅行者向けワクチンの目安（data/vaccines.json）を作る。

- CDC（米国疾病予防管理センター）の国別渡航情報「Vaccines and Medicines」の表（CDC Yellow Book に基づく）。
  米国政府の著作物（パブリックドメイン）なので、推奨文（英語）をそのまま入れる。
- TravelHealthPro（英国 NaTHNaC）の国別ページで、「Most travellers」「Some travellers」に並ぶワクチンの名前だけ。
  説明文は入れず、ページへのリンクを付ける（© Crown Copyright）。

使い方（ふだんの収集では使わない。月に1回くらい手で、または GitHub Actions で実行する）:
  python3 scripts/build_vaccines.py
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (world-health-map; +https://ysk713.github.io/-/world-health-map/)"
CDC_LIST = "https://wwwnc.cdc.gov/travel/destinations/list"
CDC_PAGE = "https://wwwnc.cdc.gov/travel/destinations/traveler/none/{slug}"
THP_LIST = "https://travelhealthpro.org.uk/countries"

# 名前だけでは結びつかない国（国コード → CDC / TravelHealthPro のページ名）
CDC_FIX = {"CI": "ivory-coast", "PS": "israel", "CD": "democratic-republic-of-congo", "CG": "congo", "KR": "south-korea",
           "KP": "north-korea", "TL": "east-timor", "BS": "the-bahamas", "GM": "the-gambia", "CV": "cape-verde",
           "SZ": "eswatini", "MK": "north-macedonia", "FM": "micronesia", "MM": "burma", "LA": "laos"}
THP_FIX = {"CI": "cote-divoire", "CD": "democratic-republic-of-the-congo", "CG": "congo", "KR": "south-korea",
           "KP": "north-korea", "MM": "myanmar-burma", "LA": "laos"}


def get(url: str) -> str:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                print(f"  ! {url}: {e}", file=sys.stderr)
                return ""
            time.sleep(3)
    return ""


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", "", s).replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "", s)


def text(fragment: str) -> list[str]:
    """HTML の断片を段落の文字列のリストにする"""
    fragment = re.sub(r"<script.*?</script>|<style.*?</style>", "", fragment, flags=re.S)
    parts = re.split(r"</p>|<br\s*/?>|</li>", fragment)
    out = []
    for p in parts:
        t = html.unescape(re.sub(r"<[^>]+>", " ", p))
        t = re.sub(r"\s+", " ", t).strip()
        if t:
            out.append(t)
    return out


def level(name: str, paras: list[str]) -> str:
    """推奨の強さ: routine（定期接種の確認）／recommended（勧める）／consider（行き先・過ごし方による）／not（勧めない）／info"""
    tl = " ".join(paras).lower()
    n = name.lower()
    if n.startswith(("routine", "measles", "covid")):
        return "routine"
    if "yellow fever" in n:
        m = re.search(r"cdc recommendations:\s*(.*?)(?:country entry requirements|$)", tl)
        rec = m.group(1) if m else tl
        if "recommended for" in rec:
            return "recommended"
        if "generally not recommended" in rec:
            return "consider"
        return "not" if "not recommended" in rec else "info"
    # 「Recommended for travelers who ...」は過ごし方しだい（長期滞在・農村部など）
    if tl.startswith("consider") or "anticipates" in tl or "required for those traveling" in tl or re.match(r"recommended for (travelers|people|adults) who\b", tl):
        return "consider"
    if re.search(r"generally not recommended|\bnot recommended\b", tl) and not re.search(r"\brecommended for\b", tl):
        return "not"
    if re.search(r"^recommended for|\brecommended for (all |most |unvaccinated )?(travelers|people)", tl):
        return "recommended"
    if re.search(r"may be considered|consider|may get", tl):
        return "consider"
    return "recommended" if "recommended" in tl else "info"


def yf_entry(paras: list[str]) -> str | None:
    """黄熱の入国の決まり: all（全員に証明書）／from_risk（流行国から来る人に）／None"""
    tl = " ".join(paras).lower()
    m = re.search(r"country entry requirements:\s*(.*)", tl)
    seg = m.group(1) if m else ""
    if not re.search(r"\brequired\b", seg.replace("not required", "")):
        return None
    return "from_risk" if "from countries with risk" in seg or "arriving from" in seg else "all"


def cdc_country(slug: str) -> list[dict]:
    page = get(CDC_PAGE.format(slug=slug))
    rows = []
    for m in re.finditer(r'<td class="clinician-disease">(.*?)</td>\s*<td class="clinician-recomendations">(.*?)</td>', page, re.S):
        name = " ".join(text(m.group(1)))
        paras = text(m.group(2))
        if not name or name.lower().startswith(("malaria",)):
            # マラリアはワクチンではなく予防内服なので別に扱う
            if name.lower().startswith("malaria"):
                rows.append({"name": "Malaria", "level": "medicine", "text": paras[0][:400] if paras else ""})
            continue
        row = {"name": name, "level": level(name, paras), "text": " ".join(paras)[:600]}
        if "yellow fever" in name.lower():
            row["entry"] = yf_entry(paras)
        rows.append(row)
    return rows


def thp_country(slug: str) -> dict:
    page = get(f"{THP_LIST}/{slug}")
    heads = [(m.start(), re.sub(r"\s+", " ", m.group(1)).strip()) for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", page, re.S)]
    ends = [pos for pos, t in heads if t in ("All travellers", "Most travellers", "Some travellers", "Malaria", "Other Risks")]
    out = {}
    for key, label in (("most", "Most travellers"), ("some", "Some travellers")):
        start = next((pos for pos, t in heads if t == label), -1)
        if start < 0:
            continue
        end = min([e for e in ends if e > start] or [len(page)])
        names = [re.sub(r"\s+", " ", html.unescape(x)).strip() for x in re.findall(r'<h4 class="accordion-button[^"]*"[^>]*>\s*([^<]+?)\s*<', page[start:end])]
        out[key] = [n for n in names if n]
    return out


def main() -> None:
    countries = json.loads((ROOT / "data/countries.json").read_text())
    by_norm: dict[str, str] = {}
    for c in countries:
        for n in [c["en"], *c.get("aliases_en", [])]:
            by_norm.setdefault(norm(n), c["a2"])

    cdc_list = re.findall(r'href="/travel/destinations/traveler/none/([a-z0-9\-]+)"[^>]*>([^<]+)<', get(CDC_LIST))
    cdc_slug = {a2: s for a2, s in CDC_FIX.items()}
    for slug, name in cdc_list:
        a2 = by_norm.get(norm(name)) or by_norm.get(norm(slug.replace("-", " ")))
        if a2 and a2 not in cdc_slug:
            cdc_slug[a2] = slug
    thp_list = re.findall(r'<option value="https://travelhealthpro.org.uk/countries/([a-z0-9\-]+)">([^<]+)</option>', get(THP_LIST))
    thp_slug = {a2: s for a2, s in THP_FIX.items()}
    for slug, name in thp_list:
        a2 = by_norm.get(norm(html.unescape(name))) or by_norm.get(norm(slug.replace("-", " ")))
        if a2 and a2 not in thp_slug:
            thp_slug[a2] = slug

    out = {}
    targets = [c for c in countries if c["a2"] in cdc_slug or c["a2"] in thp_slug]
    only = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else None
    for i, c in enumerate(targets, 1):
        a2 = c["a2"]
        if only and a2 not in only:
            continue
        print(f"[{i}/{len(targets)}] {a2} {c['en']}", file=sys.stderr)
        entry = {}
        if a2 in cdc_slug:
            entry["cdc"] = {"slug": cdc_slug[a2], "items": cdc_country(cdc_slug[a2])}
            time.sleep(0.6)
        if a2 in thp_slug:
            entry["thp"] = {"slug": thp_slug[a2], **thp_country(thp_slug[a2])}
            time.sleep(0.6)
        out[a2] = entry
    data = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sources": {
            "cdc": "CDC Travelers' Health destination pages (based on CDC Yellow Book), public domain",
            "thp": "TravelHealthPro (NaTHNaC), vaccine names only, © Crown Copyright",
        },
        "countries": out,
    }
    path = ROOT / "data/vaccines.json"
    if only and path.exists():   # 一部の国だけ作り直したときは、前の分と合わせる
        old = json.loads(path.read_text())
        old["countries"].update(out)
        old["generated_at"] = data["generated_at"]
        data = old
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    missing_cdc = [c["a2"] for c in countries if c["a2"] not in cdc_slug]
    missing_thp = [c["a2"] for c in countries if c["a2"] not in thp_slug]
    print(f"wrote {path} ({len(out)} countries). no CDC page: {missing_cdc}\nno THP page: {missing_thp}", file=sys.stderr)


if __name__ == "__main__":
    main()
