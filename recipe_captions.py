"""Build Instagram/Facebook/YouTube captions (full recipe; Instagram under 2,200 characters) and calendar rows for recipe reels.

Writes recipes/<date>/caption.txt (Instagram), caption_fb.txt (Facebook), caption_yt.txt (YouTube Shorts description) and
youtube.json (Shorts title ending in #Shorts and 6 to 10 plain search tags).

    python3 recipe_captions.py recipes/recipes_2026-11-11_to_11-24.json        # writes recipes/<date>/caption.txt and appends CSV rows
"""
import csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "wholenesscommunitymarketplace.com"
CTAS = ["Take the free Wholeness Assessment", "Join the community free", "Find a provider on Wholeness Community"]
INTROS = {
    "Breakfast": "Breakfast that keeps you going until lunch.",
    "Lunch": "Lunch worth looking forward to.",
    "Dinner": "Dinner on the table without the stress.",
    "Snack": "A snack that works for you, not against you.",
    "Smoothie": "Five minutes, one blender, done.",
    "Dessert": "Dessert that fits a healthy week.",
}


def caption(r, cta):
    def body(step_text):
        lines = [r["hook"], "", r["benefit"] + ".", "",
                 f"{r['title']}", f"Serves {r['servings']}. Prep {r['prep']}, cook {r['cook']}.", "", "Ingredients:"]
        lines += [f"- {i}" for i in r["ingredients"]]
        lines += ["", "Steps:"]
        lines += [f"{k + 1}. {s}" for k, s in enumerate(step_text)]
        lines += ["", f"{cta} at {SITE} (link in bio).", "", r["hashtags"]]
        return "\n".join(lines)
    text = body(r["steps"])
    if len(text) > 2200:
        text = body(r.get("short_steps") or r.get("vo_steps") or r["steps"])   # shorter steps, every ingredient and amount stays
    assert len(text) <= 2200, (r["slug"], len(text))
    return text


def caption_fb(r, cta):
    """Facebook version (Dec 29, 2026, Sandip): Facebook readers respond to the recipe in the post itself and can click a
    real link, so the text opens like a note to a friend, carries the full steps, ends with the clickable site URL and keeps
    hashtags to three. No character limit on Facebook, so the full steps always fit."""
    fb_cta = {"Take the free Wholeness Assessment": "Want to know which part of your health needs attention first? Take the free Wholeness Assessment at https://wholenesscommunitymarketplace.com",
              "Join the community free": "Join the Wholeness Community free and get a new healthy recipe every day: https://wholenesscommunitymarketplace.com",
              "Find a provider on Wholeness Community": "Need a nutritionist, coach or other practitioner who looks at the whole person? Find one at https://wholenesscommunitymarketplace.com"}[cta]
    meal = r.get("meal", "dish").lower()
    lines = [r["hook"], "",
             f"{r['benefit']}. This {meal} comes together in about {r['prep']} of prep and {r['cook']} of cooking, and the full recipe is right here so you do not have to go anywhere to save it.", "",
             f"{r['title']}", f"Serves {r['servings']}. Prep {r['prep']}, cook {r['cook']}.", "", "What you need:"]
    lines += [f"- {i}" for i in r["ingredients"]]
    lines += ["", "How to make it:"]
    lines += [f"{k + 1}. {s}" for k, s in enumerate(r["steps"])]
    lines += ["", "Save this post, share it with someone who would love it, and tell us in the comments if you make it.", "", fb_cta, "",
              "#wholenesscommunity #healthyrecipes #wholepersonwellness"]
    return "\n".join(lines)


def youtube_title(r):
    """Search-friendly Shorts title under 100 characters: the dish name plus the promise, ending in #Shorts.
    A recipe can pin one with a "youtube_title" field."""
    t = r.get("youtube_title")
    if not t:
        promise = r.get("youtube_promise") or ", ".join(p.strip() for p in r["hook"].split(":", 1)[-1].split(",")[1:4]).strip()
        t = f"{r.get('short_title') or r['title']}, {promise}" if promise else (r.get("short_title") or r["title"])
    t = t.replace(" #Shorts", "")
    if len(t) > 92:
        t = r.get("short_title") or r["title"]
    return (t[:92] + " #Shorts") if len(t) > 92 else (t + " #Shorts")


def youtube_tags(r):
    """6 to 10 plain search tags: the dish, cuisine, meal type and the account's evergreen terms. Optional "youtube_tags" field overrides."""
    if r.get("youtube_tags"):
        return r["youtube_tags"][:10]
    cuisine = r["cuisine"].split(" (")[0].strip().lower()
    meal = r.get("meal", "").lower()
    tags = [(r.get("short_title") or r["title"]).lower(), f"{cuisine} food", f"healthy {meal}", f"easy {meal} recipe",
            "healthy recipes", "better than takeout" if "takeout" in r["hook"].lower() else "easy recipes", "wholeness community"]
    out = []
    for t in tags:
        if t and t not in out: out.append(t)
    return out[:10]


def caption_yt(r, cta):
    """YouTube Shorts description (Dec 30, 2026, Sandip asked for YouTube in everything): the hook in a sentence or two,
    the health benefit, the full recipe, the CTA with the full link (YouTube has no link in bio), a question for the
    comments and 3 hashtags. 5,000 characters max on YouTube, so the full steps always fit."""
    yt_cta = {"Take the free Wholeness Assessment": "Want to know which part of your health needs attention first? Take the free Wholeness Assessment at https://www.wholenesscommunitymarketplace.com",
              "Join the community free": "Join the Wholeness Community free and get a new healthy recipe every day: https://www.wholenesscommunitymarketplace.com",
              "Find a provider on Wholeness Community": "Need a nutritionist, coach or other practitioner who looks at the whole person? Find one at https://www.wholenesscommunitymarketplace.com"}[cta]
    meal = r.get("meal", "dish").lower()
    question = r.get("youtube_question") or f"Would you make this {meal} this week? Tell us in the comments."
    lines = [r["hook"] + ".", "", f"{r['benefit']}.", "",
             f"{r['title']}", f"Serves {r['servings']}. Prep {r['prep']}, cook {r['cook']}.", "", "Ingredients:"]
    lines += [f"- {i}" for i in r["ingredients"]]
    lines += ["", "Steps:"]
    lines += [f"{k + 1}. {s}" for k, s in enumerate(r["steps"])]
    lines += ["", yt_cta, "", question, "", "#healthyrecipes #wholenesscommunity #wholepersonwellness"]
    text = "\n".join(lines)
    assert len(text) <= 5000, (r["slug"], len(text))
    return text


def calendar_rows(recipes, start_day, captions):
    """Rows for wcm_30_day_content_calendar.csv with the existing columns plus Ingredients and Steps."""
    rows = []
    for k, (r, cap) in enumerate(zip(recipes, captions)):
        from datetime import date
        d = date.fromisoformat(r["date"])
        rows.append({
            "Day": str(start_day + k), "Date": r["date"], "Weekday": d.strftime("%a"), "Post time (ET)": "4:00 PM",
            "Dimension": "Nutrition & Healing", "Format": "Reel", "Theme": "Recipe", "Hook": r["hook"],
            "Line 1": r["steps"][0], "Line 2": r["steps"][1], "Line 3": r["steps"][2], "Line 4": r["steps"][3] if len(r["steps"]) > 3 else "",
            "Punchline": r["benefit"], "CTA": cap.split("\n")[-3].split(" at ")[0], "Website": SITE,
            "Stock video search terms": f"{r['title'].lower()} close up, person cooking {r['title'].lower()}, person enjoying {r['title'].lower()}",
            "AI video prompt (Veo / Kling / Runway)": r["cook_prompt"].replace("{person}", r["person"]),
            "Caption": cap, "Hashtags": r["hashtags"],
            "Ingredients": " | ".join(r["ingredients"]), "Steps": " | ".join(r["steps"]),
            "Title": r["title"], "Servings": r["servings"], "Prep": r["prep"], "Cook": r["cook"], "Cuisine": r["cuisine"], "Meal": r["meal"],
        })
    return rows


if __name__ == "__main__":
    recipes = json.load(open(sys.argv[1]))
    caps = []
    for k, r in enumerate(recipes):
        cap = caption(r, CTAS[k % 3])
        caps.append(cap)
        os.makedirs(os.path.join(HERE, "recipes", r["date"]), exist_ok=True)
        open(os.path.join(HERE, "recipes", r["date"], "caption.txt"), "w").write(cap)
        fb = caption_fb(r, CTAS[k % 3])
        open(os.path.join(HERE, "recipes", r["date"], "caption_fb.txt"), "w").write(fb)
        yt = caption_yt(r, CTAS[k % 3])
        open(os.path.join(HERE, "recipes", r["date"], "caption_yt.txt"), "w").write(yt)
        open(os.path.join(HERE, "recipes", r["date"], "youtube.json"), "w").write(json.dumps({"title": youtube_title(r), "tags": youtube_tags(r)}, indent=1))
        print(r["date"], len(cap), "fb", len(fb), "yt", len(yt), "|", youtube_title(r), len(youtube_title(r)))
    csv_path = os.path.join(HERE, "wcm_30_day_content_calendar.csv")
    existing = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    fields = list(existing[0].keys())
    for extra in ["Ingredients", "Steps", "Title", "Servings", "Prep", "Cook", "Cuisine", "Meal"]:
        if extra not in fields: fields.append(extra)
    start_day = max(int(e["Day"]) for e in existing) + 1
    have = {e["Hook"] for e in existing}
    new_rows = [row for row in calendar_rows(recipes, start_day, caps) if row["Hook"] not in have]
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for e in existing: w.writerow({k: e.get(k, "") for k in fields})
        for row in new_rows: w.writerow({k: row.get(k, "") for k in fields})
    print("appended", len(new_rows), "rows starting at day", start_day)
