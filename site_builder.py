"""
Builds the Daily Finds UK website (served free by GitHub Pages from the docs/ folder).

The bot calls add_deals() after posting, then build_site(). Pages:
  docs/index.html    today's deals: the "link in bio" page for Instagram/YouTube
  docs/about.html    who we are + affiliate disclosure
  docs/privacy.html  privacy policy (needed by Pinterest, Meta and Google apps)
  docs/terms.html    terms of use (needed for the YouTube API audit)
Every deal gets a short number (e.g. #124) so a Reel can say "deal #124, link in bio"
and viewers can type that number into the site's search box.
"""

import datetime
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
DOCS = ROOT / "docs"
DEALS_FILE = DOCS / "deals.json"
KEEP = 150          # deals listed on the site
FRESH_DAYS = 14     # older deals drop off (prices change)

SITE_NAME = "Daily Finds UK"
CONTACT = "dailyfindsukme21@gmail.com"
PINTEREST = "https://www.pinterest.com/dailyfinds_uk"
YOUTUBE = "https://www.youtube.com/@dailyfindsukdeals"
INSTAGRAM = "https://www.instagram.com/dailyfinds.ukdeals"
TIKTOK = "https://www.tiktok.com/@dailyfinds.ukdeals"
AMAZON_TAG = "dailyfind039f-21"


def amazon_link():
    """Amazon's Black Friday page in November, its everyday deals page the rest of the year."""
    import datetime
    page = "blackfriday" if datetime.date.today().month == 11 else "deals"
    return f"https://www.amazon.co.uk/{page}?tag={AMAZON_TAG}"

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
         'family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800'
         '&family=Source+Sans+3:wght@400;600;700&display=swap">')

CSS = """
/* Layout: sticky slim header, filter chips, responsive card grid; price tag motif for discounts. */
:root{
  --bg:#F3F6F4;--surface:#FFFFFF;--fg:#14201C;--muted:#5A6964;--line:#DCE4E0;
  --brand:#0E6B5C;--brand-ink:#FFFFFF;--gold:#F4B23E;--gold-ink:#3A2600;--was:#8A9792;
  --display:"Bricolage Grotesque","Segoe UI",system-ui,sans-serif;
  --body:"Source Sans 3","Segoe UI",system-ui,sans-serif;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#0F1614;--surface:#18211E;--fg:#E7EDEA;--muted:#9AA9A3;--line:#2B3733;
  --brand:#4FC2A9;--brand-ink:#0B1B17;--gold:#F4B23E;--gold-ink:#3A2600;--was:#7D8A85;color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#0F1614;--surface:#18211E;--fg:#E7EDEA;--muted:#9AA9A3;--line:#2B3733;
  --brand:#4FC2A9;--brand-ink:#0B1B17;--gold:#F4B23E;--gold-ink:#3A2600;--was:#7D8A85;color-scheme:dark}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 var(--body)}
a{color:var(--brand)}
.wrap{max-width:1120px;margin:0 auto;padding-inline:16px}
header.top{position:sticky;top:env(safe-area-inset-top,0px);z-index:5;background:var(--bg);
  border-bottom:1px solid var(--line)}
header.top .wrap{display:flex;align-items:center;justify-content:space-between;gap:12px;padding-block:10px}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none;color:var(--fg)}
.brand img{width:36px;height:36px;border-radius:50%}
.brand b{font:800 20px/1 var(--display);letter-spacing:-.01em}
nav.links{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:6px 16px;font-weight:600;font-size:15px}
nav.links a{color:var(--muted);text-decoration:none}
nav.links a:hover,nav.links a:focus-visible{color:var(--fg)}
nav.links a.amz{background:#ff9900;color:#111;padding:2px 12px;border-radius:999px}
nav.links a.amz:hover{background:#ffad33;color:#111}
.hero{padding-block:28px 8px;display:grid;gap:8px}
.hero h1{font:800 clamp(30px,6vw,46px)/1.05 var(--display);margin:0;letter-spacing:-.02em;text-wrap:balance}
.hero p{margin:0;color:var(--muted);max-width:60ch}
.disclose{font-size:14px;color:var(--muted)}
.tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding-block:16px}
.chip{font:600 14px var(--body);border:1px solid var(--line);background:var(--surface);color:var(--fg);
  border-radius:99px;padding:6px 14px;cursor:pointer}
.chip[aria-pressed="true"]{background:var(--brand);color:var(--brand-ink);border-color:var(--brand)}
.chip:focus-visible,.search:focus-visible,.btn:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
.search{flex:1 1 220px;min-width:0;font:16px var(--body);padding:8px 14px;border-radius:99px;
  border:1px solid var(--line);background:var(--surface);color:var(--fg)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:16px;padding-block:4px 40px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;overflow:hidden;
  display:flex;flex-direction:column;min-width:0}
.pic{position:relative;aspect-ratio:1/1;background:#fff;max-width:100%}
.pic img{width:100%;height:100%;object-fit:contain;display:block}
.tag{position:absolute;top:10px;left:10px;background:var(--gold);color:var(--gold-ink);
  font:800 15px/1 var(--display);padding:7px 10px 7px 16px;
  clip-path:polygon(9px 0,100% 0,100% 100%,9px 100%,0 50%)}
.num{position:absolute;top:10px;right:10px;background:rgba(20,32,28,.78);color:#fff;
  font:700 12px/1 var(--body);padding:5px 8px;border-radius:99px;font-variant-numeric:tabular-nums}
.body{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1}
.cat{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.title{font-weight:600;line-height:1.3;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.price{display:flex;align-items:baseline;gap:8px;font-variant-numeric:tabular-nums;margin-top:auto}
.now{font:800 22px/1 var(--display)}
.was{color:var(--was);text-decoration:line-through}
.meta{font-size:13px;color:var(--muted)}
.btn{display:block;text-align:center;background:var(--brand);color:var(--brand-ink);text-decoration:none;
  font-weight:700;padding:10px;border-radius:10px;margin-top:6px}
.top5{display:grid;gap:6px;padding-block:14px 6px}
.top5 h2{font:800 22px var(--display);margin:0}
.t5row{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(160px,1fr);gap:12px;overflow-x:auto;
  padding-bottom:6px;scroll-snap-type:x mandatory}
.t5{position:relative;display:grid;gap:4px;align-content:start;background:var(--surface);border:1px solid var(--line);
  border-radius:14px;padding:10px;color:inherit;text-decoration:none;scroll-snap-align:start}
.t5 img{width:100%;aspect-ratio:1;object-fit:contain;background:#fff;border-radius:10px}
.t5r{position:absolute;top:6px;left:6px;background:var(--brand);color:var(--brand-ink);font-weight:800;
  border-radius:8px;padding:2px 8px}
.t5t{font-size:14px;font-weight:600;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.t5p{font-weight:800}.t5p s{color:var(--was);font-weight:400;font-size:13px}
.t5s{font-size:12px;color:var(--muted)}
.empty{padding:40px 0;color:var(--muted);text-align:center}
.page{max-width:720px;padding-block:28px 56px;display:grid;gap:22px}
.page h1{font:800 clamp(28px,5vw,40px)/1.1 var(--display);margin:0}
.page h2{font:700 20px var(--display);margin:0;color:var(--brand)}
.page section{display:grid;gap:8px;border-top:1px solid var(--line);padding-top:18px}
.page p,.page ul{margin:0}
footer{border-top:1px solid var(--line);padding-block:20px 32px;color:var(--muted);font-size:14px}
footer .wrap{display:flex;flex-wrap:wrap;gap:8px 20px;justify-content:space-between}
@media (max-width:560px){nav.links{gap:12px;font-size:14px}.brand b{font-size:17px}
  .grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.body{padding:10px}.now{font-size:19px}
  .was{font-size:14px}.btn{padding:8px;font-size:14px}.tag{font-size:13px}.title{font-size:14px}}
"""


def esc(s):
    return html.escape(str(s or ""), quote=True)


def head(title, desc):
    return (f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<meta name="p:domain_verify" content="18feadf8bea2bc9e5a139455a8d26a53"/>'
            f'<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">'
            f'<link rel="icon" href="logo.png">{FONTS}<style>{CSS}</style></head><body>'
            f'<header class="top"><div class="wrap">'
            f'<a class="brand" href="index.html"><img src="logo.png" alt=""><b>{SITE_NAME}</b></a>'
            f'<nav class="links"><a href="index.html">Deals</a><a href="about.html">About</a>'
            f'<a href="{YOUTUBE}" rel="noopener" target="_blank">YouTube</a>'
            f'<a href="{TIKTOK}" rel="noopener" target="_blank">TikTok</a>'
            f'<a href="{INSTAGRAM}" rel="noopener" target="_blank">Instagram</a>'
            f'<a href="{PINTEREST}" rel="noopener" target="_blank">Pinterest</a>'
            f'<a href="privacy.html">Privacy</a>'
            # Via our /amazon jump page: on Android it opens the Amazon app directly WITH our tag,
            # so app purchases still count (Amazon's own "Open in app" banner may drop the tag).
            f'<a class="amz" href="amazon/" rel="sponsored noopener">'
            f'Amazon deals 🔥</a></nav></div></header>')


def foot():
    year = datetime.date.today().year
    return (f'<footer><div class="wrap"><span>&copy; {year} {SITE_NAME}. '
            f'We may earn a commission from links on this site, at no extra cost to you. '
            f'As an Amazon Associate we earn from qualifying purchases.</span>'
            f'<span><a href="{YOUTUBE}" rel="noopener" target="_blank">YouTube</a> · '
            f'<a href="{TIKTOK}" rel="noopener" target="_blank">TikTok</a> · '
            f'<a href="{INSTAGRAM}" rel="noopener" target="_blank">Instagram</a> · '
            f'<a href="{PINTEREST}" rel="noopener" target="_blank">Pinterest</a> · '
            f'<a href="privacy.html">Privacy</a> · <a href="terms.html">Terms</a> · '
            f'{esc(CONTACT)}</span></div></footer>'
            # Awin Publisher MasterTag: powers the Tracking Optimisation (Bounceless Tracking)
            # plugin, so sales on phones with strict cookie settings are less likely to go missing.
            f'<script src="https://www.dwin2.com/pub.3117788.min.js" async></script>'
            f'</body></html>')


# ---------- deal storage ----------

def load_deals():
    if DEALS_FILE.exists():
        return json.loads(DEALS_FILE.read_text(encoding="utf-8"))
    return {"next_number": 100, "deals": []}


def next_number():
    """The #number the next posted deal will get (shown on its pin image)."""
    return load_deals()["next_number"]


def add_deals(deals):
    """Store newly posted deals. Returns them with their site number attached."""
    data = load_deals()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
    for d in deals:
        if any(x["id"] == d["id"] for x in data["deals"]):
            continue
        if not d.get("number"):
            d["number"] = data["next_number"]
        data["next_number"] = max(data["next_number"], d["number"] + 1)
        data["deals"].insert(0, {
            "number": d["number"], "id": d["id"], "title": d["title"],
            "category": d["category"]["name"], "store": d["store"],
            "now": d["now"], "was": d["was"], "ref": d.get("ref", "was"), "discount": d["discount"],
            "image": d["image"], "link": d["link"], "posted": now,
        })
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=FRESH_DAYS)
    data["deals"] = [x for x in data["deals"]
                     if datetime.datetime.fromisoformat(x["posted"]) >= cutoff][:KEEP]
    DOCS.mkdir(exist_ok=True)
    DEALS_FILE.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return deals


def ago(iso):
    then = datetime.datetime.fromisoformat(iso)
    mins = int((datetime.datetime.now(datetime.timezone.utc) - then).total_seconds() // 60)
    if mins < 60:
        return "just now"
    if mins < 60 * 24:
        h = mins // 60
        return f"{h} hour{'s' if h > 1 else ''} ago"
    d = mins // (60 * 24)
    return f"{d} day{'s' if d > 1 else ''} ago"


# ---------- pages ----------

def card(x):
    return (f'<article class="card" data-cat="{esc(x["category"])}" '
            f'data-text="{esc((x["title"] + " " + x["store"]).lower())} #{x["number"]} {x["number"]}" '
            f'id="deal-{x["number"]}">'
            f'<div class="pic"><img src="{esc(x["image"])}" alt="{esc(x["title"])}" loading="lazy">'
            + (f'<span class="tag">-{int(x["discount"])}%</span>' if x["discount"] else '<span class="tag">Gift idea</span>')
            + f'<span class="num">#{x["number"]}</span></div>'
            f'<div class="body"><span class="cat">{esc(x["category"])}</span>'
            f'<span class="title">{esc(x["title"])}</span>'
            f'<div class="price"><span class="now">£{x["now"]:.2f}</span>'
            + (f'<span class="was">{"RRP " if x.get("ref") == "RRP" else ""}£{x["was"]:.2f}</span>' if x["discount"] else '')
            + '</div>'
            f'<span class="meta">{esc(x["store"])} · {ago(x["posted"])}</span>'
            f'<a class="btn" href="{esc(x["link"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'Shop this deal</a></div></article>')


SCRIPT = """
<script>
(function(){
  var chips=[].slice.call(document.querySelectorAll('.chip')),
      cards=[].slice.call(document.querySelectorAll('.card')),
      q=document.getElementById('q'), empty=document.getElementById('empty'), cat='all';
  function apply(){
    var t=(q.value||'').toLowerCase().trim().replace(/^#/,''), shown=0;
    cards.forEach(function(c){
      var ok=(cat==='all'||c.dataset.cat===cat)&&(!t||c.dataset.text.indexOf(t)>-1);
      c.hidden=!ok; if(ok) shown++;
    });
    empty.hidden=shown>0;
  }
  chips.forEach(function(ch){ch.addEventListener('click',function(){
    cat=ch.dataset.cat; chips.forEach(function(o){o.setAttribute('aria-pressed',o===ch)}); apply();
  })});
  q.addEventListener('input',apply);
  // Tag shop links with where the visitor came from, so Awin's Click Reference
  // report shows which platform's visitors buy (site-ig, site-yt, site-tiktok ...).
  var src='site';
  try{
    var u=new URLSearchParams(location.search).get('utm_source')||'', r=document.referrer||'';
    var s=(u+' '+r).toLowerCase();
    if(/(^|[^a-z])ig([^a-z]|$)|instagram/.test(s)) src='site-ig';
    else if(/youtu/.test(s)) src='site-yt';
    else if(/tiktok/.test(s)) src='site-tiktok';
    else if(/pinterest|pin\\.it/.test(s)) src='site-pinterest';
    else if(/facebook|fb\\./.test(s)) src='site-fb';
    else if(/google|bing/.test(s)) src='site-search';
    if(src!=='site') sessionStorage.setItem('dfsrc',src); else src=sessionStorage.getItem('dfsrc')||'site';
  }catch(e){}
  [].slice.call(document.querySelectorAll('a.btn,a.t5')).forEach(function(a){
    if(a.href.indexOf('awin1.com')<0) return;
    try{var x=new URL(a.href); x.searchParams.set('clickref',src); a.href=x.toString();}catch(e){}
  });
  var h=location.hash.replace('#','');
  if(/^deal-\\d+$/.test(h)){q.value=h.replace('deal-','');apply();}
})();
</script>
"""


HIDDEN_FILE = ROOT / "state" / "hidden.txt"


# Christmas products: shown from October to Christmas Eve, then kept off the site,
# the videos and the pins until next autumn. ("Santa Maria Novella" is a perfume brand.)
XMAS_RE = re.compile(
    r"\b(christmas|xmas|advent calendar|advent|festive|santa(?! maria)|reindeer|snowman|snowy|"
    r"stocking|selection box|bauble|baubles|nativity|gingerbread|candy cane|grinch|elf|"
    r"wreath|tinsel|mistletoe|yule)\b", re.I)
XMAS_BOARDS = {"Christmas Gift Ideas": "Gift Ideas", "Christmas Decor": None}


def christmas_over(today=None):
    """25 Dec to 30 Sep: Christmas things look out of date."""
    today = today or datetime.date.today()
    return not (today.month in (10, 11) or (today.month == 12 and today.day <= 24))


def is_christmassy(deal):
    return bool(XMAS_RE.search(deal.get("title") or ""))


def hidden_numbers():
    """Deal numbers listed in state/hidden.txt (one per line) are left off the website."""
    if not HIDDEN_FILE.exists():
        return set()
    return {int(t) for t in HIDDEN_FILE.read_text(encoding="utf-8").replace(",", " ").split()
            if t.strip("#").isdigit() for t in [t.strip("#")]}


TOP5_FILE = DOCS / "top5.json"


def top5_strip():
    """'Top 5 this week' row above the deals, for 8 days after the Sunday it's made."""
    try:
        t = json.loads(TOP5_FILE.read_text(encoding="utf-8"))
        made = datetime.datetime.fromisoformat(t["made"])
    except Exception:
        return ""
    if datetime.datetime.now(datetime.timezone.utc) - made > datetime.timedelta(days=8):
        return ""
    items = "".join(
        f'<a class="t5" href="{esc(x["link"])}" rel="sponsored nofollow noopener" target="_blank">'
        f'<span class="t5r">#{i}</span><img src="{esc(x["image"])}" alt="{esc(x["title"])}" loading="lazy">'
        f'<span class="t5t">{esc(x["title"])}</span>'
        f'<span class="t5p">£{x["now"]:.2f}'
        + (f' <s>£{x["was"]:.2f}</s>' if x.get("discount") else "")
        + f'</span><span class="t5s">{esc(x["store"])} · deal {x["number"]}</span></a>'
        for i, x in enumerate(t["items"], 1))
    return (f'<section class="top5" id="top5"><h2>🏆 {esc(t["title"][:1].upper() + t["title"][1:])}</h2>'
            f'<p class="disclose">Prices checked {made:%d %b} and can change.</p>'
            f'<div class="t5row">{items}</div></section>')


def index_page(data):
    hide = hidden_numbers()
    deals = [x for x in data["deals"] if x.get("number") not in hide]
    if christmas_over():
        # After Christmas: drop Christmas products and decorations, and show the
        # Christmas gift board's other deals (perfume sets etc.) under Gift Ideas.
        deals = [dict(x, category=XMAS_BOARDS.get(x["category"], x["category"])) for x in deals
                 if not is_christmassy(x) and XMAS_BOARDS.get(x["category"], "") is not None]
    cats = []
    for x in deals:
        if x["category"] not in cats:
            cats.append(x["category"])
    chips = ['<button class="chip" type="button" data-cat="all" aria-pressed="true">All deals</button>']
    chips += [f'<button class="chip" type="button" data-cat="{esc(c)}" aria-pressed="false">{esc(c)}</button>'
              for c in cats]
    cards = "".join(card(x) for x in deals)
    updated = datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %Y")
    body = (f'<main class="wrap"><div class="hero"><h1>Today\'s deals</h1>'
            f'<p>Hand-picked discounts from UK shops, checked for real price drops. '
            f'Saw a deal in a video? Type its number in the search box.</p>'
            f'<p class="disclose">Prices were correct when posted and can change. '
            f'Links are affiliate links (#ad). Updated {updated}.</p></div>'
            + top5_strip() +
            f'<div class="tools"><input class="search" id="q" type="search" '
            f'placeholder="Search, or type a deal number" aria-label="Search deals">'
            f'{"".join(chips)}</div>'
            f'<div class="grid">{cards}</div>'
            f'<p class="empty" id="empty" {"hidden" if deals else ""}>'
            f'{"No deals match that search." if deals else "New deals are on their way. Check back soon."}</p>'
            f'</main>')
    return head(f"{SITE_NAME}: today's deals",
                "Hand-picked UK deals with genuine discounts, updated daily.") + body + SCRIPT + foot()


def about_page():
    body = f"""<main class="wrap page">
<h1>About {SITE_NAME}</h1>
<p>{SITE_NAME} shares genuine discounts from UK shops, every day. We look for real price drops,
mostly 25% off or more, on new items from trusted retailers and well-rated sellers.</p>
<section><h2>Where to find us</h2>
<p>Deals are posted to our <a href="{PINTEREST}" target="_blank" rel="noopener">Pinterest boards</a>,
in short videos on <a href="{TIKTOK}" target="_blank" rel="noopener">TikTok</a>,
<a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a> and
<a href="{YOUTUBE}" target="_blank" rel="noopener">YouTube</a>, and on this website.</p></section>
<section><h2>How we make money</h2>
<p>Links to shops are affiliate links. If you buy something after clicking one, the shop pays us a small
commission. You pay the same price. We are a member of the eBay Partner Network, the Awin network and the Amazon Associates Programme.
As an Amazon Associate we earn from qualifying purchases.</p></section>
<section><h2>Prices</h2>
<p>Prices and stock change quickly. Every deal was correct when we posted it, but please check the price
on the shop's page before you buy.</p></section>
<section><h2>Contact</h2><p>{esc(CONTACT)}</p></section>
</main>"""
    return head(f"About {SITE_NAME}", f"Who runs {SITE_NAME} and how the site is funded.") + body + foot()


def privacy_page():
    body = f"""<main class="wrap page">
<h1>Privacy policy</h1>
<p>This policy covers the {SITE_NAME} website, our social media accounts, and the app we use to publish
deals to our own Pinterest, Instagram and YouTube accounts. Last updated 2 November 2026.</p>
<section><h2>Who we are</h2>
<p>{SITE_NAME} is an independent deals curator based in the United Kingdom. Contact: {esc(CONTACT)}.</p></section>
<section><h2>Our publishing app</h2>
<p>Our app uses the Pinterest API, the Instagram Graph API and the YouTube Data API only to publish posts to
our own {SITE_NAME} accounts. It does not access, read or post to anyone else's account, and it does not
collect data about the people who view our posts.</p></section>
<section><h2>YouTube API Services</h2>
<p>Our app uses YouTube API Services to upload short deal videos to our own {SITE_NAME} YouTube channel.
By watching or interacting with our videos you agree to the
<a href="https://www.youtube.com/t/terms">YouTube Terms of Service</a>, and Google's handling of data is
covered by the <a href="https://policies.google.com/privacy">Google Privacy Policy</a>.</p>
<p>The app stores only an authorisation token for our own channel, kept as an encrypted secret. It does not
store, share or use any YouTube data about other users. Access can be withdrawn at any time from the
<a href="https://myaccount.google.com/connections">Google security settings page</a>.</p></section>
<section><h2>Information we collect</h2>
<ul><li>This website has no sign-up, no forms and no analytics tracking. We do not collect personal information.</li>
<li>The website is hosted by GitHub Pages, which may keep standard server logs (such as IP addresses) for security.</li>
<li>Our app keeps a list of products it has already posted. This list contains no personal information.</li></ul></section>
<section><h2>Affiliate links and cookies</h2>
<p>When you click a deal, you go to the shop through the eBay Partner Network or Awin. They and the shop may set
cookies to record that a sale came from us. Their own privacy policies apply to that.</p></section>
<section><h2>Your rights</h2>
<p>Because we do not hold personal data about visitors, there is usually nothing for us to share, correct or delete.
If you have any question, email us and we will reply within 30 days. You can also contact the UK Information
Commissioner's Office (ico.org.uk).</p></section>
</main>"""
    return head(f"Privacy policy | {SITE_NAME}", f"How {SITE_NAME} handles data.") + body + foot()


def terms_page():
    body = f"""<main class="wrap page">
<h1>Terms of use</h1>
<p>These terms cover the {SITE_NAME} website, our social media accounts (including our YouTube channel and
Pinterest boards) and the deal posts and short videos we publish. Last updated 2 November 2026.</p>
<section><h2>What we offer</h2>
<p>We share discounts from UK shops for information only. We are not the seller of any product. When you buy,
your contract is with the shop, and the shop's own terms, delivery and returns policies apply.</p></section>
<section><h2>Prices and accuracy</h2>
<p>Every deal was correct when we posted it, but prices and stock change quickly. Please check the price on the
shop's page before you buy. Reference prices are shown as "RRP" (the recommended retail price given by the shop)
or "was" (the shop's own previous price).</p></section>
<section><h2>Affiliate links</h2>
<p>Links to shops are affiliate links through the eBay Partner Network, Awin and Amazon Associates. If you buy after clicking one,
we may earn a commission at no extra cost to you. Posts that contain affiliate links are marked #ad.</p></section>
<section><h2>YouTube</h2>
<p>Our videos are published on YouTube using YouTube API Services. By watching them you also agree to the
<a href="https://www.youtube.com/t/terms">YouTube Terms of Service</a>. See our
<a href="privacy.html">privacy policy</a> for how we handle data.</p></section>
<section><h2>Liability</h2>
<p>We are not responsible for products, delivery or customer service provided by shops. Nothing in these terms
limits your rights under UK consumer law.</p></section>
<section><h2>Contact</h2><p>{esc(CONTACT)}</p></section>
</main>"""
    return head(f"Terms of use | {SITE_NAME}", f"Terms for using {SITE_NAME}.") + body + foot()


def build_site():
    DOCS.mkdir(exist_ok=True)
    data = load_deals()
    (DOCS / "index.html").write_text(index_page(data), encoding="utf-8")
    (DOCS / "about.html").write_text(about_page(), encoding="utf-8")
    (DOCS / "privacy.html").write_text(privacy_page(), encoding="utf-8")
    (DOCS / "terms.html").write_text(terms_page(), encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    return DOCS / "index.html"


if __name__ == "__main__":
    print("Built", build_site())
