import datetime
import itertools
import json
import re
import urllib.request


def fetch_thai_latest():
    """Fetch the latest Thai lottery draw from GLO API."""
    now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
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
    """Fetch Lao lottery 4-digit draws with dates from Sanook."""
    req = urllib.request.Request(
        "https://www.sanook.com/news/laolotto/",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return []

    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    pattern = (
        r"(\d{1,2}\s+(?:มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|"
        r"กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม)\s+25\d{2})"
        r"\s+เลขท้าย 4 ตัว\s+(\d{4})"
    )

    seen = set()
    draws = []
    for date_str, val in re.findall(pattern, text):
        key = (date_str, val)
        if key not in seen:
            seen.add(key)
            draws.append({
                "draw_index": len(draws) + 1,
                "date": date_str,
                "num4": val,
                "last3": val[1:4],
                "front3": val[0:3],
                "last2": val[2:4],
            })
    return draws


def predict_next_draw(history, digits, n=3):
    """Predict top-n non-repeating next-draw candidates using positional probability,
    Markov transitions, and overdue gap analysis."""
    clean = [s for s in history if isinstance(s, str) and len(s) == digits and s.isdigit()]
    if not clean:
        return []

    recent_ban = set(clean[:30])
    pos_probs = []

    for p in range(digits):
        # 1. Exponentially decayed positional frequency (newest = index 0)
        freq = {str(d): 0.15 for d in range(10)}
        for idx, num in enumerate(clean):
            freq[num[p]] += 0.94 ** idx

        # 2. First-order Markov transition from latest draw's digit at position p
        latest_digit = clean[0][p]
        trans = {str(d): 0.1 for d in range(10)}
        for idx in range(len(clean) - 1):
            prev_d = clean[idx + 1][p]
            next_d = clean[idx][p]
            if prev_d == latest_digit:
                trans[next_d] += 1.0

        # 3. Overdue gap score (mild boost for digits absent in recent draws)
        gap = {}
        for d in map(str, range(10)):
            dist = next((i for i, num in enumerate(clean) if num[p] == d), len(clean))
            gap[d] = 1.0 + min(dist, 12) * 0.08

        # Normalize each component and combine
        f_sum = sum(freq.values())
        t_sum = sum(trans.values())
        g_sum = sum(gap.values())

        scores = {}
        for d in map(str, range(10)):
            scores[d] = (
                0.50 * (freq[d] / f_sum)
                + 0.30 * (trans[d] / t_sum)
                + 0.20 * (gap[d] / g_sum)
            )
        pos_probs.append(scores)

    # Top 6 digits per position -> candidate combinations ranked by joint probability
    top_per_pos = [
        sorted(probs.keys(), key=lambda d: probs[d], reverse=True)[:6]
        for probs in pos_probs
    ]

    candidates = []
    for combo in itertools.product(*top_per_pos):
        num = "".join(combo)
        if num in recent_ban:
            continue
        # Avoid trivial all-same digits like 000, 111
        if len(set(num)) == 1:
            continue
        prob = 1.0
        for p, ch in enumerate(combo):
            prob *= pos_probs[p][ch]
        candidates.append((prob, num))

    candidates.sort(key=lambda x: x[0], reverse=True)

    # Pick n diversified candidates (avoid repeating same last-2, same first digit, or same last digit)
    picked = []
    used_suffix = set()
    used_first = set()
    used_last = set()
    for _, num in candidates:
        suffix = num[-2:] if digits == 3 else num
        if suffix in used_suffix or num[0] in used_first or num[-1] in used_last:
            continue
        picked.append(num)
        used_suffix.add(suffix)
        used_first.add(num[0])
        used_last.add(num[-1])
        if len(picked) == n:
            break

    # Fallback if diversification was too strict
    if len(picked) < n:
        for _, num in candidates:
            if num not in picked:
                picked.append(num)
                if len(picked) == n:
                    break

    return picked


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
        existing_dates = {x.get("date") for x in lao_raw if x.get("date")}
        merged = list(new_lao)
        for old in lao_raw:
            if old.get("date") and old.get("date") not in {x["date"] for x in merged}:
                merged.append(old)
        for idx, item in enumerate(merged, 1):
            item["draw_index"] = idx
        lao_raw = merged[:60]
        with open("lao_raw.json", "w", encoding="utf-8") as f:
            json.dump(lao_raw, f, ensure_ascii=False, indent=2)

    now_ict = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)).strftime("%Y-%m-%d %H:%M:%S")
    thai_dates = [x["date"] for x in thai_raw if x.get("date")]
    date_range = f"{min(thai_dates)} ถึง {max(thai_dates)}" if thai_dates else ""

    thai_front3_hist = [n for x in thai_raw for n in x.get("last3f", [])]
    thai_back3_hist = [n for x in thai_raw for n in x.get("last3b", [])]
    thai_back2_hist = [x["last2"] for x in thai_raw if x.get("last2")]

    lao_back3_hist = [x["last3"] for x in lao_raw if x.get("last3")]
    lao_back2_hist = [x["last2"] for x in lao_raw if x.get("last2")]

    data = {
        "generated_at": now_ict,
        "thai": {
            "total_draws": len(thai_raw),
            "date_range": date_range,
            "predictions": {
                "front3": predict_next_draw(thai_front3_hist, 3, 3),
                "back3": predict_next_draw(thai_back3_hist, 3, 3),
                "back2": predict_next_draw(thai_back2_hist, 2, 3),
            },
            "recent": thai_raw[:10],
        },
        "lao": {
            "total_draws": len(lao_raw),
            "predictions": {
                "back3": predict_next_draw(lao_back3_hist, 3, 3),
                "back2": predict_next_draw(lao_back2_hist, 2, 3),
            },
            "recent": lao_raw[:10],
        },
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Updated data.json at {now_ict} (Thai: {len(thai_raw)}, Lao: {len(lao_raw)})")


if __name__ == "__main__":
    main()
