import datetime
import json
import re
import urllib.request
from collections import Counter


def fetch_thai_latest():
    """Fetch the latest Thai lottery draw from GLO API."""
    now = datetime.datetime.utcnow() + datetime.timedelta(hours=7)
    candidates = []
    for delta_months in (0, 1):
        dt = now - datetime.timedelta(days=delta_months * 28)
        for day in ("16", "01"):
            candidates.append((dt.strftime("%Y"), dt.strftime("%m"), day))

    for year, month, day in candidates:
        payload = json.dumps({"date": day, "month": month, "year": year}).encode("utf-8")
        req = urllib.request.Request(
            "https://www.glo.or.th/api/checking/getLotteryResult",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("status") and data.get("response", {}).get("result"):
                    res = data["response"]["result"]
                    d = res["data"]
                    if d.get("first", {}).get("number"):
                        return {
                            "date": res["date"],
                            "first": d["first"]["number"][0]["value"],
                            "last2": d["last2"]["number"][0]["value"],
                            "last3f": [x["value"] for x in d.get("last3f", {}).get("number", [])],
                            "last3b": [x["value"] for x in d.get("last3b", {}).get("number", [])],
                        }
        except Exception:
            continue
    return None


def fetch_lao_draws():
    """Fetch Lao lottery 4-digit draws from Sanook."""
    req = urllib.request.Request(
        "https://www.sanook.com/news/laolotto/",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return []

    matches = re.findall(r"(?<=>)\s*(\d{4})\s*(?=<)", html)
    seen = set()
    draws = []
    for val in matches:
        if re.match(r"^(202\d|256\d|257\d|1200|0000)$", val):
            continue
        if val not in seen:
            seen.add(val)
            draws.append({
                "draw_index": len(draws) + 1,
                "num4": val,
                "last3": val[1:4],
                "front3": val[0:3],
                "last2": val[2:4],
            })
        if len(draws) >= 40:
            break
    return draws


def top_n(items, n=3):
    return [k for k, _ in Counter(items).most_common(n)]


def main():
    with open("thai_raw.json", "r", encoding="utf-8-sig") as f:
        thai_raw = json.load(f)
    with open("lao_raw.json", "r", encoding="utf-8-sig") as f:
        lao_raw = json.load(f)

    latest_thai = fetch_thai_latest()
    if latest_thai and not any(x.get("date") == latest_thai["date"] for x in thai_raw):
        thai_raw.insert(0, latest_thai)
        with open("thai_raw.json", "w", encoding="utf-8") as f:
            json.dump(thai_raw, f, ensure_ascii=False, indent=2)

    new_lao = fetch_lao_draws()
    if new_lao:
        lao_raw = new_lao
        with open("lao_raw.json", "w", encoding="utf-8") as f:
            json.dump(lao_raw, f, ensure_ascii=False, indent=2)

    now_ict = (datetime.datetime.utcnow() + datetime.timedelta(hours=7)).strftime("%Y-%m-%d %H:%M:%S")
    thai_dates = [x["date"] for x in thai_raw if x.get("date")]
    date_range = f"{min(thai_dates)} ถึง {max(thai_dates)}" if thai_dates else ""

    data = {
        "generated_at": now_ict,
        "thai": {
            "total_draws": len(thai_raw),
            "date_range": date_range,
            "predictions": {
                "front3": top_n([n for x in thai_raw for n in x.get("last3f", [])], 3),
                "back3": top_n([n for x in thai_raw for n in x.get("last3b", [])], 3),
                "back2": top_n([x["last2"] for x in thai_raw if x.get("last2")], 3),
            },
            "recent": thai_raw[:10],
        },
        "lao": {
            "total_draws": len(lao_raw),
            "predictions": {
                "front3": top_n([x["front3"] for x in lao_raw if x.get("front3")], 3),
                "back3": top_n([x["last3"] for x in lao_raw if x.get("last3")], 3),
                "back2": top_n([x["last2"] for x in lao_raw if x.get("last2")], 3),
            },
            "recent": lao_raw[:10],
        },
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Updated data.json at {now_ict} (Thai: {len(thai_raw)}, Lao: {len(lao_raw)})")


if __name__ == "__main__":
    main()
