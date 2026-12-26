"""
Weekly Top 5. Every Sunday from midday (UK time) the first bot run also:
  1. picks the week's 5 best deals from the website (one per shop and brand,
     at most 2 perfume/skincare), re-checking each price and stock in today's feeds
  2. makes slides (cover + #1..#5) and a fast-cut countdown video with music
  3. posts the video as a YouTube Short (all 5 links in the description),
     an Instagram Reel and a TikTok draft, pins the cover to Pinterest, and
     shows a "Top 5 this week" strip at the top of the website.

  python dealbot.py --top5 --dry-run    make the slides and video only (videos/top5/)
  python dealbot.py --top5              do it now, whatever the day
"""

import base64
import datetime
import json
import os
import re
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

import dealbot
import site_builder
import video_maker as vm
from video_maker import GOLD, WHITE, font, text_w

ROOT = Path(__file__).parent
OUT = ROOT / "videos" / "top5"
TOP5_FILE = site_builder.DOCS / "top5.json"
UK = ZoneInfo("Europe/London")
SITE = "https://dailyfindsuk.github.io"
W, H, FPS = 1080, 1920, 30


# ---------- when ----------

def week_key(day):
    y, w, _ = day.isocalendar()
    return f"{y}-W{w:02d}"


def due(state):
    """Sunday, 11am or later UK time, and not done yet this week."""
    now = datetime.datetime.now(UK)
    return now.weekday() == 6 and now.hour >= 11 and state.get("top5_week") != week_key(now.date())


def christmas(day):
    return (day.month == 11 and day.day >= 10) or (day.month == 12 and day.day <= 24)


# ---------- picking ----------

def fresh_price(deal, rows):
    """Today's price and stock from the feeds. None if gone, out of stock or dearer."""
    pid = deal["id"].split(":", 1)[-1]
    row = rows.get(pid)
    if not row:
        return None
    if str(row.get("in_stock", "1")).strip().lower() in ("0", "false", "no", "out of stock"):
        return None
    now = dealbot.to_float(row.get("search_price") or row.get("store_price"))
    if now <= 0 or now > deal["now"] * 1.03:          # price went up: not a top deal any more
        return None
    rrp, old = dealbot.to_float(row.get("rrp_price")), dealbot.to_float(row.get("product_price_old"))
    was = max(rrp, old, deal["was"] if deal["discount"] else 0)
    discount = round((was - now) / was * 100) if was > now else 0
    return dict(deal, now=now, was=was if discount else now, discount=discount)


def score(d):
    saving = d["was"] - d["now"] if d["discount"] else 0
    return d["discount"] + min(saving, 150) / 3 + (8 if d["discount"] == 0 and d["now"] >= 20 else 0)


def brand_key(d):
    return " ".join(dealbot._plain(d["title"]).split()[:2])


# Only proper deals make the Top 5: real discounts, no bulk trade boxes,
# no cheap cables and accessories, no beds (they don't sell from a countdown).
WEAK_RE = re.compile(r"\b(cable|adapter|adaptor|charger|screen protector|lead|hdmi|usb)\b", re.I)
MIN_DISCOUNT = 25


def qualifies(d):
    t = d.get("title") or ""
    return (d.get("discount", 0) >= MIN_DISCOUNT and not dealbot.TRADE_PACK_RE.search(t)
            and not dealbot.NO_VIDEO_RE.search(t) and not WEAK_RE.search(t)
            and not (site_builder.christmas_over() and site_builder.is_christmassy(d)))


def pick(rows):
    hidden = site_builder.hidden_numbers()
    week = [d for d in dealbot.site_deals(7) if d.get("number") not in hidden]
    fresh = [f for f in (fresh_price(d, rows) for d in week) if f]
    print(f"Top 5: {len(week)} deals this week, {len(fresh)} still in stock at the same price")
    fresh = [d for d in fresh if qualifies(d)]
    print(f"Top 5: {len(fresh)} of those are strong enough (≥{MIN_DISCOUNT}% off, no packs/cables/beds)")
    fresh.sort(key=score, reverse=True)
    top, shops, brands, beauty = [], set(), set(), 0
    for d in fresh:
        b = dealbot.is_beauty(d)
        if d["store"] in shops or brand_key(d) in brands or (b and beauty >= 2):
            continue
        top.append(d)
        shops.add(d["store"])
        brands.add(brand_key(d))
        beauty += b
        if len(top) == 5:
            break
    return top


# ---------- slides ----------

def split_title(title):
    """'Dolce & Gabbana Devotion Women 50ml Eau De Parfum' -> two short lines."""
    words = re.sub(r"\s+-\s+.*$", "", title).split()
    line1, line2 = "", ""
    for w in words:
        if not line2 and len(line1 + " " + w) <= 24:
            line1 = (line1 + " " + w).strip()
        elif len(line2 + " " + w) <= 30:
            line2 = (line2 + " " + w).strip()
        else:
            line2 += "…"
            break
    return line1, line2


def header(img, theme):
    d = ImageDraw.Draw(img)
    logo = vm.rounded(Image.open(vm.LOGO).convert("RGBA").resize((84, 84), Image.LANCZOS), 42)
    img.alpha_composite(logo, (70, 110))
    d.text((172, 152), "Daily Finds UK", font=font(44), fill=WHITE, anchor="lm")
    d.rounded_rectangle([890, 122, 1010, 182], 30, fill=theme["deep"])
    d.text((950, 152), "#ad", font=font(36), fill=WHITE, anchor="mm")


def tile(product, size, radius=36):
    t = product.resize((size, size), Image.LANCZOS)
    return vm.rounded(t, radius)


def arrow(d, x, y, size, fill, down=False):
    if down:
        d.polygon([(x - size, y - size // 2), (x + size, y - size // 2), (x, y + size // 2)], fill=fill)
    else:
        d.polygon([(x - size // 2, y - size), (x - size // 2, y + size), (x + size // 2, y)], fill=fill)


def cover(top, products, day, video=False):
    img = vm.background(vm.BRAND)
    header(img, vm.BRAND)
    d = ImageDraw.Draw(img)
    d.text((W // 2, 520), f"TOP {len(top)}", font=font(200), fill=GOLD, anchor="mm")
    sub = ("Christmas gifts", "this week") if christmas(day) else ("deals", "this week")
    d.text((W // 2, 700), sub[0], font=font(90), fill=WHITE, anchor="mm")
    d.text((W // 2, 810), sub[1], font=font(90), fill=WHITE, anchor="mm")
    s = 300
    rows_ = [products[:3], products[3:5]] if len(products) >= 4 else [products[:3]]
    for r, row in enumerate(rows_):
        x0 = (W - (len(row) * 320 - 20)) // 2
        y0 = 950 + r * 340 if len(rows_) > 1 else 1080
        for i, p in enumerate(row):
            img.alpha_composite(tile(p, s), (x0 + i * 320, y0))
    cta = "Counting down to #1" if video else "Swipe for prices"
    f = font(56)
    tw = text_w(d, cta, f)
    d.text((W // 2 - 25, 1700), cta, font=f, fill=GOLD, anchor="mm")
    arrow(d, W // 2 + tw // 2 + 15, 1700, 22, GOLD, down=video)
    d.text((W // 2, 1790), f"Prices checked {day.day} {day:%b} · may change",
           font=font(36, bold=False), fill=vm.SOFT, anchor="mm")
    return img.convert("RGB")


def item_slide(deal, rank, product):
    theme = vm.product_theme(product)
    img = vm.background(theme)
    header(img, theme)
    d = ImageDraw.Draw(img)
    d.text((70, 290), f"#{rank}", font=font(130), fill=GOLD, anchor="lm")
    pill = f"{deal['discount']}% off" if deal["discount"] else "Gift idea"
    f = font(52)
    pw = text_w(d, pill, f) + 60
    d.rounded_rectangle([1010 - pw, 245, 1010, 335], 45, fill=GOLD)
    d.text((1010 - pw // 2, 290), pill, font=f, fill=(58, 38, 0), anchor="mm")
    img.alpha_composite(tile(product, 760, 44), (160, 400))
    l1, l2 = split_title(deal["title"])
    d.text((W // 2, 1260), l1, font=font(62), fill=WHITE, anchor="mm")
    if l2:
        d.text((W // 2, 1340), l2, font=font(44, bold=False), fill=vm.SOFT, anchor="mm")
    price = f"£{deal['now']:.2f}"
    d.text((W // 2, 1480), price, font=font(130), fill=WHITE, anchor="mm")
    if deal["discount"]:
        ref = "RRP " if deal.get("ref") == "RRP" else "was "
        old = f"{ref}£{deal['was']:.2f}"
        fo = font(44, bold=False)
        ow = text_w(d, old, fo)
        d.text((W // 2, 1580), old, font=fo, fill=vm.SOFT, anchor="mm")
        d.line([(W // 2 - ow // 2, 1582), (W // 2 + ow // 2, 1582)], fill=vm.SOFT, width=3)
    d.text((W // 2, 1650), f"at {deal['store']}", font=font(48, bold=False), fill=GOLD, anchor="mm")
    cta = f"Link in bio · search {deal['number']}"
    f = font(50)
    cw = text_w(d, cta, f) + 90
    d.rounded_rectangle([W // 2 - cw // 2, 1700, W // 2 + cw // 2, 1800], 50, fill=WHITE)
    d.text((W // 2, 1750), cta, font=f, fill=theme["deep"], anchor="mm")
    return img.convert("RGB")


def end_slide(n=5):
    img = vm.background(vm.BRAND)
    header(img, vm.BRAND)
    d = ImageDraw.Draw(img)
    d.text((W // 2, 760), "Which one", font=font(100), fill=WHITE, anchor="mm")
    d.text((W // 2, 880), "would you pick?", font=font(100), fill=WHITE, anchor="mm")
    d.text((W // 2, 1080), "Follow for new UK deals", font=font(60), fill=GOLD, anchor="mm")
    d.text((W // 2, 1160), "every day", font=font(60), fill=GOLD, anchor="mm")
    d.text((W // 2, 1400), f"All {n} links: dailyfindsuk.github.io", font=font(44, bold=False),
           fill=vm.SOFT, anchor="mm")
    return img.convert("RGB")


def make_slides(top, day, out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    products = [vm.load_product(d["image"]) for d in top]
    slides = {"cover": cover(top, products, day), "cover_video": cover(top, products, day, video=True),
              "end": end_slide(len(top))}
    for i, (d, p) in enumerate(zip(top, products), 1):
        slides[i] = item_slide(d, i, p)
    paths = {}
    for k, im in slides.items():
        paths[k] = out / f"slide-{k}.jpg"
        im.save(paths[k], quality=92)
    return paths


# ---------- video ----------

def make_video(paths, out_path):
    """Countdown: cover, #5 down to #1, then the end card. Hard cuts with a slow zoom."""
    n = max(k for k in paths if isinstance(k, int))
    order = [("cover_video", 2.0)] + [(i, 2.3) for i in range(n, 0, -1)] + [("end", 1.8)]
    seconds = sum(t for _, t in order)
    from music import music_for_video
    wav = music_for_video(int(seconds) + 1, out_path.with_suffix(".music.wav"), seed=7)
    cmd = [vm.ffmpeg_path(), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-t", f"{seconds:.2f}", "-vf", "scale=1440:2560:flags=lanczos",
           "-af", f"afade=t=out:st={seconds - 1:.2f}:d=1",
           "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", "-c:a", "aac", "-b:a", "128k", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for key, dur in order:
        im = Image.open(paths[key]).convert("RGB")
        n = int(dur * FPS)
        for f in range(n):
            k = 1 + 0.04 * f / n                       # slow push-in
            cw, ch = int(W / k), int(H / k)
            x, y = (W - cw) // 2, (H - ch) // 2
            proc.stdin.write(im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed to make the Top 5 video")
    Path(wav).unlink(missing_ok=True)
    return out_path


# ---------- text ----------

def theme_word(day):
    return "Christmas gifts" if christmas(day) else "UK deals"


def lower_theme(day):
    return "Christmas gifts" if christmas(day) else "UK deals"


def youtube_text(top, day):
    title = f"Top {len(top)} {theme_word(day)} this week ({day.day} {day:%b}) #Shorts"
    lines = []
    for i, d in enumerate(top, 1):
        price = f"£{d['now']:.2f}" + (f" ({d.get('ref', 'was')} £{d['was']:.2f})" if d["discount"] else "")
        lines.append(f"#{i} {d['title']}: {price} at {d['store']}\n"
                     f"{dealbot.with_clickref(d['link'], 'youtube')}")
    desc = (f"#ad Our Top {len(top)} {lower_theme(day)} this week, prices checked {day.day} {day:%b}.\n\n"
            + "\n\n".join(lines)
            + f"\n\nAll our deals: {SITE}\n"
            "Prices can change at any time, so check before you buy. "
            "We may earn a commission if you buy through the links, at no extra cost to you.\n\n"
            "#ukdeals #top5 #dailyfindsuk")
    return title, desc, ["uk deals", "top 5", "christmas gifts", "daily finds uk", "gift ideas"]


def caption(top, day):
    nums = ", ".join(str(d["number"]) for d in top)
    tags = "#christmasgifts #giftideas #ukdeals #top5 #dailyfindsuk" if christmas(day) \
        else "#ukdeals #top5 #dealsuk #bargains #dailyfindsuk"
    return (f"Ad · Top {len(top)} {lower_theme(day)} this week 🎁 Which one would you pick?\n"
            f"👉 Website in our bio, search {nums}.\n"
            "Prices checked today and can change. We may earn a commission.\n\n" + tags)


def save_site(top, day):
    TOP5_FILE.write_text(json.dumps({
        "week": week_key(day), "made": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
        "title": f"Top {len(top)} {lower_theme(day)} this week",
        "items": [{k: d[k] for k in ("number", "title", "store", "now", "was", "ref", "discount", "image", "link")
                   if k in d} for d in top]}, indent=1), encoding="utf-8")


def post_pin(cover_path, top, day, cfg):
    board = next((c["board_id"] for c in cfg["categories"]
                  if c["name"] == ("Christmas Gift Ideas" if christmas(day) else "Gift Ideas")), None)
    if not board:
        return "skipped (no board)"
    names = "; ".join(f"#{i} {d['title'][:40]}" for i, d in enumerate(top, 1))
    body = {"board_id": board,
            "title": f"Top {len(top)} {theme_word(day)} this week: best UK deals ({day.day} {day:%b})"[:100],
            "description": (f"Our {len(top)} best {lower_theme(day)} this week, prices checked {day.day} {day:%b}: "
                            f"{names}. Prices can change. #ad")[:500],
            "link": f"{SITE}/?utm_source=pinterest#top5",
            "alt_text": f"Top {len(top)} {lower_theme(day)} this week",
            "media_source": {"source_type": "image_base64", "content_type": "image/jpeg",
                             "data": base64.b64encode(Path(cover_path).read_bytes()).decode()}}
    return dealbot.pin_request("POST", "/pins", dealbot.pin_token(), json=body).get("id")


# ---------- run ----------

def run(cfg, state, dry_run=False):
    day = datetime.datetime.now(UK).date()
    rows, used = dealbot.awin_all_rows({})
    by_pid = {(r.get("aw_product_id") or r.get("merchant_product_id")): r for r in rows}
    top = pick(by_pid)
    if len(top) < 3:
        print(f"Top 5 skipped: only {len(top)} strong deals this week (need 3).")
        return False
    if len(top) < 5:
        top = top[:3]
        print("Only 3-4 strong deals, so this week is a Top 3.")
    for i, d in enumerate(top, 1):
        print(f"  #{i} {d['title'][:55]}  £{d['now']:.2f}  ({d['discount']}% off, {d['store']})")
    paths = make_slides(top, day)
    video = make_video(paths, OUT / "top5.mp4")
    print(f"Top 5 slides and video saved in {OUT}")
    if dry_run:
        print("\n" + youtube_text(top, day)[1] + "\n\n" + caption(top, day))
        return True
    save_site(top, day)
    site_builder.build_site()
    state["top5_week"] = week_key(day)
    dealbot.save_state(state)          # saved first, so a failed upload can't post it twice
    steps = [
        ("Pinterest pin", lambda: post_pin(paths["cover"], top, day, cfg)),
    ]
    if os.environ.get("YT_REFRESH_TOKEN"):
        import youtube
        t, desc, tags = youtube_text(top, day)
        steps.append(("YouTube Short", lambda: youtube.upload_short(video, t, desc, tags)))
    if os.environ.get("IG_ACCESS_TOKEN"):
        import instagram
        steps.append(("Instagram Reel", lambda: instagram.post_reel(video, caption(top, day))))
    if os.environ.get("TIKTOK_REFRESH_TOKEN"):
        import tiktok
        steps.append(("TikTok", lambda: tiktok.post_video(video, caption(top, day))))
    for name, fn in steps:
        try:
            print(f"Top 5 {name}: {fn()}")
        except Exception as e:
            print(f"Top 5 {name} skipped: {e}")
    return True
