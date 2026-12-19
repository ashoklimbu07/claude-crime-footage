"""Web dossier for ONE story: find the articles, read them, boil them down to a short fact sheet the researcher
(an AI agent) analyses. Free, stdlib only, no API keys. The agent reads ONLY the .md it prints.

    python tools/research/web_dossier.py "Linda Beall Hot Springs"                    -> dossier for a query
    python tools/research/web_dossier.py "Linda Beall" --slug linda-beall-lake-secrets --url <article> [--url ...]
    options: --max 10 (articles read)   --per-domain 2   --fresh (ignore the 24 h page cache)

1 FIND   Bing News public RSS (direct article links) + every --url (WebSearch results, a script's ## Sources).
         Social/video sites are skipped as text sources. Google News links are NOT followed (they are wrappers).
2 READ   each page politely: robots.txt respected, 1 request/s per site, 15 s timeout, 24 h cache. Text = the
         page's JSON-LD articleBody, else its <p> paragraphs minus boilerplate. JS-only pages (no text) -> "thin".
3 BOIL   sentences scored (names, numbers/dates/times, legal status, attribution, quotes); the same fact across
         outlets is merged (word overlap) and counted -> "confirmed by N outlets". Also: dated timeline lines,
         attributed quotes, legal status (arrested / charged / convicted ...), flags MINOR / ALLEGED / single-source,
         and conflicts (one person, different ages in different outlets).
OUT      research/crime/dossiers/<slug>.md  (<= ~120 lines: sources, status, facts, timeline, quotes, conflicts)
         research/crime/cache/web/<slug>.json (full article texts - never read it, it is for re-runs)
         research/crime/dossiers/<slug>.images.json  PHOTO POOL: per article its og:image + every <img> with alt text +
         the proper names the article mentions - LINKS ONLY, nothing downloaded (the cast isn't known yet: minors /
         families are filtered later). ref_photos.py <slug> reads it first, so the character stage needs no re-fetch
         and fewer WebSearch turns. Never read it yourself.
The agent then does the analysis (researcher-viral skill step 4): what is confirmed (>= 2 reputable outlets), what
is single-source, the legal status wording, the twist-the-angle options, risks. Facts only from the dossier sources.
"""
import argparse
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "research" / "crime" / "cache" / "web"
OUT = ROOT / "research" / "crime" / "dossiers"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
BOT = "CaseFileResearch"                      # name checked against robots.txt rules
SKIP_DOMAINS = ("tiktok.com", "youtube.com", "youtu.be", "facebook.com", "instagram.com", "x.com", "twitter.com",
                "reddit.com", "pinterest.", "news.google.com", "linkedin.com", "threads.net")
BOILER = re.compile(r"cookie|subscribe|newsletter|sign up|all rights reserved|©|advertis|click here|read more|"
                    r"download (the|our) app|follow us|share this|copyright|terms of (use|service)|privacy policy",
                    re.I)
LEGAL = ["arrested", "charged", "accused", "indicted", "booked", "pleaded", "plea", "arraigned", "bond", "convicted",
         "sentenced", "acquitted", "found guilty", "affidavit", "warrant", "autopsy", "cause of death"]
ATTRIB = re.compile(r"\b(police|deputies|officials|investigators|prosecutors|sheriff|authorities|court records|"
                    r"affidavit|according to|said|says|told)\b", re.I)
MONTHS = "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|" \
         "oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
DATE = re.compile(rf"\b({MONTHS})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", re.I)
TIME = re.compile(r"\b\d{1,2}(:\d{2})?\s?(a\.?m\.?|p\.?m\.?)", re.I)
NUM = re.compile(r"\d")
MINOR = re.compile(r"\b(teen(ager)?|child|kid|boy|girl|toddler|infant|baby|minor|juvenile|high school(er)?|"
                   r"(1[0-7]|[1-9])[- ]year[- ]old)\b", re.I)
_last_hit = {}
_robots = {}


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- 1 FIND
def bing_news(q):
    url = "https://www.bing.com/news/search?q=" + urllib.parse.quote(q) + "&format=rss"
    x = fetch(url, raw=True, polite=False)
    out = []
    if not x:
        return out
    try:
        items = ET.fromstring(x).iter("item")
    except ET.ParseError:
        return out
    for it in items:
        link = it.findtext("link", "")
        real = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("url", [link])[0]
        out.append(dict(url=real, title=html.unescape(it.findtext("title", "")), date=it.findtext("pubDate", ""),
                        via="bing-rss"))
    return out


def pick(cands, n, per_domain):
    seen, per, out = set(), {}, []
    for c in cands:
        u = c["url"].split("#")[0]
        host = urllib.parse.urlparse(u).netloc.lower().removeprefix("www.")
        if not host or any(s in host for s in SKIP_DOMAINS):
            continue
        key = host + urllib.parse.urlparse(u).path.rstrip("/")
        if key in seen or per.get(host, 0) >= per_domain:
            continue
        seen.add(key)
        per[host] = per.get(host, 0) + 1
        out.append(dict(c, url=u, host=host))
        if len(out) >= n:
            break
    return out


# ---------------------------------------------------------------- 2 READ
def allowed(url):
    pr = urllib.parse.urlparse(url)
    base = f"{pr.scheme}://{pr.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=10) as r:
                rp.parse(r.read().decode("utf-8", "replace").splitlines())
        except Exception:  # noqa: BLE001 - no robots.txt = no rules
            rp.parse([])
        _robots[base] = rp
    rp = _robots[base]
    return rp.can_fetch(BOT, url) and rp.can_fetch("*", url)


def fetch(url, raw=False, polite=True, fresh=False):
    f = CACHE / f"p_{hashlib.sha1(url.encode()).hexdigest()[:16]}.json"
    if f.exists() and not fresh:
        c = json.loads(f.read_text(encoding="utf-8"))
        if time.time() - c["t"] < 86400:
            return c["v"]
    if polite:
        if not allowed(url):
            log(f"  robots.txt disallows {url[:90]} - skipped")
            return None
        host = urllib.parse.urlparse(url).netloc
        wait = 1.0 - (time.time() - _last_hit.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last_hit[host] = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=15) as r:
            if not raw and "html" not in r.headers.get("Content-Type", "html"):
                return None
            v = r.read(1_500_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception as e:  # noqa: BLE001 - one dead page must not kill the dossier
        log(f"  ! {url[:90]} -> {type(e).__name__}: {str(e)[:70]}")
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"t": time.time(), "v": v}), encoding="utf-8")
    return v


class Page(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "aside", "header", "form", "noscript", "figcaption", "button", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth_skip, self.in_p, self.buf = 0, 0, []
        self.paras, self.meta, self.ld, self.in_ld, self.title = [], {}, [], False, ""
        self._in_title = False
        self.imgs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self.in_ld, self.buf = True, []
            return
        if tag in self.SKIP:
            self.depth_skip += 1
        elif tag == "p" and not self.depth_skip:
            self.in_p, self.buf = 1, []
        elif tag == "meta":
            k = a.get("property") or a.get("name")
            if k and a.get("content"):
                self.meta[k.lower()] = a["content"]
        elif tag == "title":
            self._in_title = True
        if tag == "img":
            src = a.get("data-src") or a.get("data-original") or a.get("src") or ""
            alt = re.sub(r"\s+", " ", a.get("alt") or a.get("title") or "").strip()
            if src and not src.startswith("data:") and len(alt) >= 6:
                self.imgs.append((src, alt[:160]))

    def handle_endtag(self, tag):
        if tag == "script" and self.in_ld:
            self.in_ld = False
            self.ld.append("".join(self.buf))
            return
        if tag in self.SKIP and self.depth_skip:
            self.depth_skip -= 1
        elif tag == "p" and self.in_p:
            self.in_p = 0
            t = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            if len(t) >= 40 and not BOILER.search(t):
                self.paras.append(t)
        elif tag == "title":
            self._in_title = False

    def handle_data(self, d):
        if self.in_ld or self.in_p:
            self.buf.append(d)
        elif self._in_title:
            self.title += d


def _ld_article(blobs):
    def walk(o):
        if isinstance(o, list):
            for x in o:
                yield from walk(x)
        elif isinstance(o, dict):
            if "@graph" in o:
                yield from walk(o["@graph"])
            t = o.get("@type")
            t = " ".join(t) if isinstance(t, list) else (t or "")
            if "Article" in t or "Posting" in t:
                yield o
    for b in blobs:
        try:
            for o in walk(json.loads(b)):
                return o
        except Exception:  # noqa: BLE001
            continue
    return {}


def read(c, fresh):
    v = fetch(c["url"], fresh=fresh)
    if not v:
        return None
    pg = Page()
    try:
        pg.feed(v)
    except Exception:  # noqa: BLE001 - broken HTML: keep what we got
        pass
    ld = _ld_article(pg.ld)
    body = html.unescape(re.sub(r"\s+", " ", ld.get("articleBody") or "")).strip()
    if len(body) < 400:
        body = " ".join(pg.paras)
    au = ld.get("author")
    au = au[0] if isinstance(au, list) and au else au
    pub = ld.get("publisher") or {}
    return dict(c, title=html.unescape(ld.get("headline") or pg.meta.get("og:title") or pg.title or c.get("title", "")).strip(),
                outlet=(pub.get("name") if isinstance(pub, dict) else "") or pg.meta.get("og:site_name") or c["host"],
                published=ld.get("datePublished") or pg.meta.get("article:published_time") or c.get("date", ""),
                author=(au.get("name") if isinstance(au, dict) else au) or pg.meta.get("author", ""),
                text=body, thin=len(body) < 500, images=_images(c["url"], pg))


def _images(url, pg):
    """photo pool entry for one page: og/twitter image + <img> with alt text (links only)."""
    og = [pg.meta.get(k) for k in ("og:image", "og:image:url", "twitter:image", "twitter:image:src") if pg.meta.get(k)]
    out, seen = [], set()
    for u, alt, kind in [(u, "", "og") for u in og] + [(u, alt, "img") for u, alt in pg.imgs]:
        u = urllib.parse.urljoin(url, html.unescape(u))
        if u in seen or re.search(r"(logo|icon|sprite|avatar|placeholder|pixel|blank|badge)", u, re.I):
            continue
        seen.add(u)
        out.append(dict(img=u, alt=alt, kind=kind))
    return out[:25]


def write_pool(slug, arts):
    pool = []
    for x in arts:
        if not x.get("images"):
            continue
        names = sorted(set(re.findall(r"\b[A-Z][a-z'\-]+(?: [A-Z]\.)?(?: [A-Z][a-z'\-]+)+", x.get("title", "") + " " + x.get("text", ""))))
        pool.append(dict(page=x["url"], outlet=x.get("outlet", ""), title=x.get("title", ""), names=names[:80],
                         images=x["images"]))
    f = ROOT / "research" / "crime" / "dossiers" / f"{slug}.images.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(pool, indent=1), encoding="utf-8")
    return f, sum(len(p["images"]) for p in pool)


# ---------------------------------------------------------------- 3 BOIL
def sentences(text):
    text = re.sub(r"([a-z0-9][.!?][\"”’]?)([A-Z“\"])", r"\1 \2", text)          # paragraphs glued: "evidence.Toddy"
    text = re.sub(r"\b(Mr|Mrs|Ms|Dr|Sgt|Lt|Det|Gov|Sen|Rep|St|Jr|Sr|No|Ark|Calif|Fla|Ga|Tenn|Tex|Jan|Feb|Mar|Apr|"
                  r"Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.", r"\1<d>", text)
    text = re.sub(r"\b([ap])\.m\.", r"\1<d>m<d>", text)
    out = []
    for s in re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"”’]))\s+(?=[\"“A-Z0-9])", text):
        s = s.replace("<d>", ".").strip()
        if 40 <= len(s) <= 320:
            out.append(s)
    return out


def words(s):
    return {w for w in re.findall(r"[a-z0-9']+", s.lower()) if len(w) > 2} - {
        "the", "and", "was", "for", "that", "with", "his", "her", "she", "him", "has", "had", "have", "said", "says",
        "who", "from", "but", "not", "are", "were", "they", "this", "their", "been", "after", "when", "into", "its"}


def key_terms(q, arts):
    ks = {w.lower() for w in re.findall(r"[A-Z][a-z]+", q)}
    from collections import Counter
    cnt = Counter()
    for a in arts:
        cnt.update(m.lower() for m in re.findall(r"\b[A-Z][a-z]{2,}(?: [A-Z][a-z]{2,})+", a["text"]))
    common = [k for k, n in cnt.most_common(12) if n >= 2]
    return ks, common


def _norm(t):
    t = t.lower().replace("\u2011", "-").replace("\u2013", "-")
    t = re.sub(r"(\d)\s?([ap])\.?\s?m\b\.?", r"\1\2m", t)                      # 2:30 p.m. / 2:30 PM -> 2:30pm
    t = re.sub(rf"\b({MONTHS})\.?\s*(\d{{1,2}})(?:st|nd|rd|th)?\b", lambda m: f"{m.group(1)[:3]} {int(m.group(2))}", t)
    return re.sub(r"\s+", " ", t)


def anchors(s, ks):
    n = _norm(s)
    nums = set(re.findall(rf"\b(?:{MONTHS[:3]}|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec) \d{{1,2}}\b", n))
    nums |= set(re.findall(r"\b\d{1,2}:\d{2}[ap]m\b|\b\d[\d,]*\b", n))
    nums = {x for x in nums if not re.fullmatch(r"20\d\d", x)}                      # a bare year confirms nothing
    dist = [w for w in words(s) if len(w) >= 6 and not any(w in k for k in ks)]
    return nums, dist


def score(s, ks):
    lo = s.lower()
    sc = 0
    sc += 2 if any(k in lo for k in ks) else 0
    sc += 2 if (DATE.search(s) or TIME.search(s) or NUM.search(s)) else 0
    sc += 2 if any(w in lo for w in LEGAL) else 0
    sc += 1 if ATTRIB.search(s) else 0
    sc += 1 if re.search(r"[\"“].{12,}[\"”]", s) else 0
    return sc


def boil(q, arts):
    ks, common = key_terms(q, arts)
    groups = []                                   # merged facts: {s, w, outlets:set, score}
    for a in arts:
        for s in sentences(a["text"]):
            sc = score(s, ks)
            if sc < 3:
                continue
            w = words(s)
            g = next((g for g in groups if len(w & g["w"]) / max(1, len(w | g["w"])) >= 0.45), None)
            if g:
                g["outlets"].add(a["outlet"])
                if sc > g["score"] or (sc == g["score"] and len(s) < len(g["s"])):
                    g.update(s=s, score=sc, w=w)
            else:
                groups.append(dict(s=s, w=w, outlets={a["outlet"]}, score=sc))
    # cross-outlet confirmation: a fact counts for another outlet when that article holds the fact's anchors
    # (every number / date / time in it) and most of its distinctive words - different wording still matches
    norm_texts = {a["outlet"]: _norm(a["text"]) for a in arts}
    df = {}                                       # in how many articles a word appears - common words prove nothing
    for t in norm_texts.values():
        for w in set(re.findall(r"[a-z0-9']+", t)):
            df[w] = df.get(w, 0) + 1
    rare = max(1, len(norm_texts) // 2)
    for g in groups:
        nums, dist = anchors(g["s"], ks)
        dist = [w for w in dist if df.get(w, 0) <= rare]
        if len(dist) < 2 and len(nums) < 2:
            continue                              # too little that is specific to match on
        for o, t in norm_texts.items():
            if o in g["outlets"] or not all(re.search(rf"(?<![\w:]){re.escape(n)}(?![\w:])", t) for n in nums):
                continue
            hit = sum(1 for w in dist if re.search(rf"\b{re.escape(w)}", t))
            need = max(1 if nums else 2, -(-6 * len(dist) // 10))                  # exact numbers + 1 rare word
            if len(nums) >= 2 or (dist and hit >= need):                          # all numbers/dates agree
                g["outlets"].add(o)
    groups.sort(key=lambda g: (-len(g["outlets"]), -g["score"]))
    timeline = sorted({(DATE.search(g["s"]).group(0), g["s"], len(g["outlets"])) for g in groups if DATE.search(g["s"])},
                      key=lambda x: _date_key(x[0]))
    quotes = []
    for a in arts:
        for m in re.finditer(r"[\"“]([^\"”]{25,240})[\"”]([^.]{0,80})", a["text"]):
            ctx = a["text"][max(0, m.start() - 80):m.start()] + m.group(2)
            who = re.search(r"\b(said|says|told|wrote|stated)\b", ctx)
            if who:
                quotes.append((m.group(1).strip(), re.sub(r"\s+", " ", ctx).strip()[-110:], a["outlet"]))
    alltext = " ".join(a["text"] for a in arts).lower()
    status = [w for w in LEGAL if w in alltext]
    ages = {}
    for a in arts:
        for m in re.finditer(r"\b([A-Z][a-z]+ [A-Z][a-z]+),? (\d{1,3})\b(?!\s*(?:%|percent|miles|minutes|hours|years ago))",
                             a["text"]):
            ages.setdefault(m.group(1), {}).setdefault(m.group(2), set()).add(a["outlet"])
        for m in re.finditer(r"\b(\d{1,3})-year-old ([A-Z][a-z]+ [A-Z][a-z]+)", a["text"]):
            ages.setdefault(m.group(2), {}).setdefault(m.group(1), set()).add(a["outlet"])
    conflicts = {n: v for n, v in ages.items() if len(v) > 1}
    flags = []
    if MINOR.search(alltext):
        flags.append("MINOR? (child/teen/age < 18 words appear - check who, never show/name a minor)")
    if any(w in status for w in ("charged", "accused", "arrested", "indicted")) and not any(
            w in status for w in ("convicted", "sentenced", "found guilty")):
        flags.append("ALLEGED - charged/arrested, NOT convicted -> 'police say' / 'accused of'")
    return dict(keys=sorted(ks), names=common, facts=groups, timeline=timeline, quotes=quotes, status=status,
                ages={n: {k: sorted(o) for k, o in v.items()} for n, v in ages.items()},
                conflicts=conflicts, flags=flags)


def _date_key(d):
    m = DATE.search(d)
    mo = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(m.group(1)[:3].lower())
    return (mo, int(m.group(2)))


# ---------------------------------------------------------------- OUT
def write_md(q, slug, arts, b):
    L = [f"# Dossier: {q}", f"_built {time.strftime('%Y-%m-%d %H:%M')} by web_dossier.py - {len(arts)} articles read; "
         "facts merged across outlets. Verify anything single-source before scripting._", "", "## Sources"]
    for i, a in enumerate(arts, 1):
        L.append(f"{i}. {a['outlet']} - {a['title'][:90]} - {str(a['published'])[:16]}"
                 f"{' - THIN (JS page, little text)' if a['thin'] else ''}  \n   {a['url']}")
    L += ["", "## Status & flags",
          "- legal words found: " + (", ".join(b["status"]) or "none"),
          *[f"- {f}" for f in b["flags"]],
          "- recurring names: " + (", ".join(b["names"]) or "-")]
    if b["conflicts"]:
        L.append("- CONFLICTS (ages): " + "; ".join(f"{n}: " + " vs ".join(f"{k} ({', '.join(o)})" for k, o in v.items())
                                                   for n, v in b["conflicts"].items()))
    L += ["", "## Facts (merged; [N] = outlets reporting it)"]
    for g in b["facts"][:28]:
        L.append(f"- [{len(g['outlets'])}] {g['s']}  _({', '.join(sorted(g['outlets']))[:80]})_")
    single = sum(1 for g in b["facts"] if len(g["outlets"]) == 1)
    L.append(f"- ({len(b['facts'])} fact lines total, {single} single-source)")
    L += ["", "## Timeline (sentences with a date)"]
    for d, s, n in b["timeline"][:14]:
        L.append(f"- {d}: {s[:220]} [{n}]")
    L += ["", "## Quotes (attributed)"]
    seen = set()
    for qt, ctx, o in b["quotes"]:
        k = qt[:40].lower()
        if k in seen:
            continue
        seen.add(k)
        L.append(f"- \"{qt[:200]}\" - {ctx[-70:]} ({o})")
        if len(seen) >= 8:
            break
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"{slug}.md"
    f.write_text("\n".join(L) + "\n", encoding="utf-8")
    return f


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--slug")
    ap.add_argument("--url", action="append", default=[])
    ap.add_argument("--max", type=int, default=10)
    ap.add_argument("--per-domain", type=int, default=2)
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    slug = a.slug or re.sub(r"[^a-z0-9]+", "-", a.query.lower()).strip("-")[:60]
    cands = [dict(url=u, via="given") for u in a.url] + bing_news(a.query)
    chosen = pick(cands, a.max + 4, a.per_domain)            # a few spares for dead / thin pages
    log(f"found {len(cands)} links -> reading up to {a.max} of {len(chosen)}")
    arts = []
    for c in chosen:
        if sum(1 for x in arts if not x["thin"]) >= a.max:
            break
        r = read(c, a.fresh)
        if r:
            arts.append(r)
            log(f"  {'thin' if r['thin'] else 'ok  '} {len(r['text']):6d} c  {r['outlet'][:28]:28s} {r['title'][:60]}")
    good = [x for x in arts if not x["thin"]]
    if not good:
        raise SystemExit("no readable articles - pass article URLs from WebSearch with --url")
    b = boil(a.query, good)
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / f"{slug}.json").write_text(json.dumps(dict(query=a.query, articles=arts, ages=b["ages"]), indent=1),
                                        encoding="utf-8")
    f = write_md(a.query, slug, arts, b)
    pf, n_img = write_pool(slug, arts)
    multi = sum(1 for g in b["facts"] if len(g["outlets"]) > 1)
    log(f"dossier -> {f.relative_to(ROOT)}  ({len(good)} readable articles, {len(b['facts'])} facts, {multi} multi-outlet,"
        f" flags: {', '.join(x.split(' ')[0] for x in b['flags']) or 'none'}"
        f"{', AGE CONFLICT' if b['conflicts'] else ''})")
    log(f"photo pool -> {pf.relative_to(ROOT)}  ({n_img} image links, nothing downloaded; ref_photos.py uses it)")


if __name__ == "__main__":
    main()
