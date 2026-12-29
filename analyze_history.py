"""Full-history performance tables for the WCM account, by wellness dimension, format, month, weekday and hour (ET).

Feed it the JSON files that Metricool's getAnalyticsDataByMetrics saves (with _save_result_to_file true). The tool caps a
result at about 25k tokens, so pull the history in chunks of about 20 to 40 days per call and pass every chunk:

    python3 analyze_history.py --igre a.json b.json --fbre c.json d.json [--igpo e.json] [--fbpo f.json]

Metric sets that work: Instagram reels IGRE02,IGRE03,IGRE11,IGRE23,IGRE12,IGRE21,IGRE24 (date, text, reach, views, saves,
shares, avg watch); Facebook reels FBRE02,FBRE05,FBRE11,FBRE10,FBRE07,FBRE13 (date, text, reach, views, actions, avg watch;
Metricool reports 0 reach for Facebook reels, so views are the ranking metric there); Instagram feed posts
IGPO02,IGPO03,IGPO07,IGPO14,IGPO28,IGPO15,IGPO27,IGPO13,IGPO08,IGPO29; Facebook feed posts
FBPO02,FBPO03,FBPO07,FBPO12,FBPO13,FBPO14,FBPO08,FBPO09,FBPO23,FBPO16. Timestamps come back in UTC; hours are shown in ET.
The dimension is guessed from caption keywords, so read it as a guide, not a label.
"""
import argparse, json, re, collections, statistics, sys
from datetime import datetime

def load(files, cols):
    out = {}
    for f in files:
        d = json.load(open(f))
        hdr = d["headers"][0]["columns"]
        for r in d["rows"]:
            row = dict(zip(hdr, r))
            key = (row[cols["date"]], row[cols["text"]][:60])
            out[key] = row
    return list(out.values())

ap = argparse.ArgumentParser()
for k in ("igre", "fbre", "igpo", "fbpo"): ap.add_argument("--" + k, nargs="*", default=[])
args = ap.parse_args()
ig_re = load(args.igre, {"date": "IGRE02", "text": "IGRE03"})
fb_re = load(args.fbre, {"date": "FBRE02", "text": "FBRE05"})
ig_po = load(args.igpo, {"date": "IGPO02", "text": "IGPO03"})
fb_po = load(args.fbpo, {"date": "FBPO02", "text": "FBPO03"})

DIMS = [
 ("Nutrition & Healing", r"recipe|ingredients|serves \d|tbsp|tsp|cup |oven|skillet|smoothie|snack|dessert|breakfast|lunch|dinner|soup|salad|chicken|fruit|yogurt|oats|cook|bake|blend|eat"),
 ("Physical / Movement", r"workout|squat|push-up|pushup|stretch|reps|walk|hike|yoga|strength|exercise|move|cycling|dance|plank|jog|run "),
 ("Stress Relief & Rest", r"sleep|bedtime|rest|breath|exhale|inhale|calm|nap|wind down|grounding|racing|stress|relax|tired"),
 ("Mind & Emotions", r"mood|anxious|anxiety|feel|emotion|brain|mind |thought|worry|inner critic|journal|gratitude|mental"),
 ("Relationships & Support", r"friend|family|partner|text a|call a|relationship|loneliness|lonely|connect|people|boundar|together|gathering|conversation"),
 ("Spirituality & Purpose", r"purpose|gratitude|faith|pray|meaning|intention|values|reflect|one word|resolution|compass|stillness"),
 ("Financial Wellness", r"dollar|\$\d|budget|cheap|save money|savings|cost|afford|price|emergency fund|bill"),
 ("Home & Lifestyle", r"home|kitchen setup|bedroom|desk|tidy|declutter|space|light|clutter|routine|calendar|morning"),
 ("Conditions & Recovery", r"chronic|condition|symptom|medication|doctor|appointment|pharmacy|diagnos|flare|recovery|caregiver|pill|portal|medical id"),
]
def dim(text):
    t = text.lower()
    scores = []
    for name, pat in DIMS:
        n = len(re.findall(pat, t))
        scores.append((n, name))
    scores.sort(reverse=True)
    if scores[0][0] == 0: return "Other"
    # recipes dominate on keywords; if a non-food dim has >=3 hits and the food score comes mostly from generic words, prefer it
    return scores[0][1]

def fmt(text):
    t = text.lower()
    if re.search(r"ingredients:|serves \d|\d+ (tbsp|tsp|cups?|oz|lb)\b|\(serves|makes about", t): return "recipe"
    return "lifestyle"

def hour(ts):
    h=int(ts[8:10]); off = 4 if ts[:8] < "20261101" else 5
    return (h - off) % 24
def wd(ts): return datetime.strptime(ts[:8], "%Y%m%d").strftime("%a")
def month(ts): return ts[:6]
def n(x):
    try: return float(x)
    except: return 0.0

def summarize(rows, name, reach, views, saves, shares, text, date, extra=None):
    print("\n" + "=" * 100); print(name, "n =", len(rows)); print("=" * 100)
    groups = collections.defaultdict(list)
    for r in rows:
        r["_dim"] = dim(r[text]); r["_fmt"] = fmt(r[text]); r["_h"] = hour(r[date]); r["_wd"] = wd(r[date]); r["_m"] = month(r[date])
    def table(key, label):
        g = collections.defaultdict(list)
        for r in rows: g[r[key]].append(r)
        print(f"\n-- by {label}: count, median reach, mean reach, total saves, total shares, saves+shares per post")
        items = []
        for k, v in g.items():
            rs = [n(r[reach]) for r in v]; sv = sum(n(r[saves]) for r in v) if saves else 0; sh = sum(n(r[shares]) for r in v) if shares else 0
            items.append((statistics.median(rs), k, len(v), statistics.mean(rs), sv, sh, (sv + sh) / len(v)))
        for med, k, c, mean, sv, sh, per in sorted(items, reverse=True):
            print(f"  {str(k):28s} n={c:3d}  med reach {med:6.1f}  mean {mean:6.1f}  saves {int(sv):3d}  shares {int(sh):3d}  s+s/post {per:.2f}")
    table("_dim", "dimension"); table("_fmt", "format"); table("_m", "month"); table("_wd", "weekday"); table("_h", "hour (ET)")
    print(f"\n-- top 15 by reach")
    for r in sorted(rows, key=lambda r: -n(r[reach]))[:15]:
        print(f"  {r[date][:8]} {r[date][8:12]} reach {int(n(r[reach])):4d} views {int(n(r[views])):4d} saves {int(n(r[saves])) if saves else '-':>3} shares {int(n(r[shares])) if shares else '-':>3} [{r['_dim'][:12]}/{r['_fmt']}] {r[text][:80].replace(chr(10),' ')}")
    if saves:
        print(f"\n-- top 10 by saves+shares")
        for r in sorted(rows, key=lambda r: -(n(r[saves]) + n(r[shares])))[:10]:
            print(f"  {r[date][:8]} reach {int(n(r[reach])):4d} saves {int(n(r[saves])):3d} shares {int(n(r[shares])):3d} [{r['_dim'][:12]}/{r['_fmt']}] {r[text][:80].replace(chr(10),' ')}")
    if extra: extra(rows)

if ig_re: summarize(ig_re, "INSTAGRAM REELS", "IGRE11", "IGRE23", "IGRE12", "IGRE21", "IGRE03", "IGRE02")
if fb_re: summarize(fb_re, "FACEBOOK REELS (reach column is views; Metricool reports no reach for FB reels)", "FBRE10", "FBRE10", None, None, "FBRE05", "FBRE02",
          extra=lambda rows: print("\n-- FB reels: actions (FBRE07) top 10:\n" + "\n".join(f"  {r['FBRE02'][:8]} reach {int(n(r['FBRE11'])):4d} views {int(n(r['FBRE10'])):4d} actions {int(n(r['FBRE07'])):3d} avg watch {n(r['FBRE13']):.1f} [{r['_dim'][:12]}] {r['FBRE05'][:70].replace(chr(10),' ')}" for r in sorted(rows, key=lambda r: -n(r['FBRE07']))[:10])))
if ig_po: summarize(ig_po, "INSTAGRAM FEED POSTS", "IGPO14", "IGPO28", "IGPO15", "IGPO27", "IGPO03", "IGPO02")
if fb_po: summarize(fb_po, "FACEBOOK FEED POSTS", "FBPO12", "FBPO16", None, "FBPO14", "FBPO03", "FBPO02",
          extra=lambda rows: print("\n-- FB posts: link clicks total", sum(n(r['FBPO09']) for r in rows), "clicks total", sum(n(r['FBPO23']) for r in rows), "reactions", sum(n(r['FBPO13']) for r in rows)))
