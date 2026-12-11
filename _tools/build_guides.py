#!/usr/bin/env python3
"""Build the Guides section of ledgize.com.

Each guide is one file in _guides/ : a short header between two "---" lines,
then the article body as HTML. This script turns them into plain HTML pages:

  guides/index.html        the list of guides
  guides/<slug>.html       one page per guide
  guides/feed.xml          an RSS feed of published guides
  sitemap.xml              guide URLs, between the "guides" markers

The header and footer are copied from index.html and privacy.html, so a
change to the site's menu or footer reaches every guide on the next build.

Folders that start with "_" are not published by GitHub Pages, so the
sources in _guides/ and this script stay private.

Usage, from the repository root:
  python3 _tools/build_guides.py              published guides only
  python3 _tools/build_guides.py --drafts     include drafts (preview only)

Header fields for a guide:
  title, description, category, date (YYYY-MM-DD), updated (optional),
  draft (true or false)
The page address comes from the file name: _guides/my-guide.html becomes
/guides/my-guide.html
"""

import datetime as dt
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "_guides")
CHANNEL_SRC = os.path.join(ROOT, "_channels")
CHANNEL_ORDER = ["Shopify", "Amazon", "eBay", "Walmart", "TikTok Shop"]
MAX_DESC = 155  # Google shows about this many characters under a result
OUT = os.path.join(ROOT, "guides")
SITE = "https://www.ledgize.com"
BOOKING = "https://calendar.app.google/x4VN65FmpogkEirC7"
LINKEDIN = "https://www.linkedin.com/in/abdullahi-ali-21b149436"
CATEGORIES = [
    "Payouts & revenue",
    "Inventory & product costs",
    "Ads & margins",
    "Cash flow",
    "Sales tax",
]


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def block(text, start, end):
    i = text.index(start)
    j = text.index(end, i) + len(end)
    return text[i:j]


def absolute_links(fragment):
    """Make relative href/src values start at the site root."""

    def fix(m):
        attr, quote, value = m.group(1), m.group(2), m.group(3)
        if re.match(r"(https?:|mailto:|/|data:)", value):
            return m.group(0)
        if value == "#top":
            return f"{attr}={quote}/"
        if value.startswith("#"):
            return f"{attr}={quote}/{value}"
        return f"{attr}={quote}/{value}"

    return re.sub(r"\b(href|src)=([\"'])([^\"']+)", fix, fragment)


def site_parts():
    index = read("index.html")
    privacy = read("privacy.html")
    header = absolute_links(block(index, '<header class="site-header">', "</header>"))
    header = header.replace('href="/guides/"', 'href="/guides/" aria-current="page"')
    footer = absolute_links(block(privacy, '<footer class="site-footer">', "</footer>"))
    css_version = re.search(r"styles\.css\?v=(\d+)", index).group(1)
    js = re.search(r'<script src="js/script\.js\?v=\d+"></script>', privacy).group(0)
    js = js.replace('src="js/', 'src="/js/')
    analytics = re.search(r"<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->", privacy).group(0)
    return header, footer, css_version, js, analytics


def parse(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        sys.exit(f"{path}: missing the header between --- lines")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    for field in ("title", "description", "category", "date"):
        if not meta.get(field):
            sys.exit(f"{path}: missing '{field}'")
    if meta["category"] not in CATEGORIES:
        sys.exit(f"{path}: category must be one of {CATEGORIES}")
    check_description(path, meta["description"])
    if meta.get("channel") and meta["channel"] not in CHANNEL_ORDER + ["all"]:
        sys.exit(f"{path}: channel must be one of {CHANNEL_ORDER} or 'all'")
    meta["slug"] = os.path.splitext(os.path.basename(path))[0]
    meta["date"] = dt.date.fromisoformat(meta["date"])
    meta["updated"] = dt.date.fromisoformat(meta["updated"]) if meta.get("updated") else meta["date"]
    meta["draft"] = meta.get("draft", "false").lower() == "true"
    meta["body"] = m.group(2).strip()
    words = len(re.sub(r"<[^>]+>", " ", meta["body"]).split())
    meta["minutes"] = max(1, round(words / 220))
    return meta


def check_description(path, desc):
    if len(desc) > MAX_DESC:
        sys.exit(f"{path}: description is {len(desc)} characters; keep it to {MAX_DESC} or fewer")


def channel_pages():
    """The live channel pages, in the fixed channel order, read from _channels/ headers."""
    pages = []
    if not os.path.isdir(CHANNEL_SRC):
        return pages
    for f in sorted(os.listdir(CHANNEL_SRC)):
        if not f.endswith(".html"):
            continue
        m = re.match(r"---\n(.*?)\n---\n", open(os.path.join(CHANNEL_SRC, f), encoding="utf-8").read(), re.S)
        if not m:
            continue
        meta = dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)
        meta = {k.strip(): v.strip() for k, v in meta.items()}
        tagline = meta.get("h1", "").split(",", 1)[-1].strip().rstrip(".")
        pages.append({"channel": meta.get("channel", ""), "slug": f[:-5],
                      "tagline": meta.get("card") or (tagline[:1].upper() + tagline[1:])})
    order = {c: i for i, c in enumerate(CHANNEL_ORDER)}
    return sorted(pages, key=lambda c: order.get(c["channel"], 99))


def channel_cards(pages):
    items = "\n".join(
        f'            <a class="channel-card" href="/channels/{c["slug"]}.html"><span class="channel-card-name">{html.escape(c["channel"])}</span><span class="channel-card-desc">{html.escape(c["tagline"])}</span></a>'
        for c in pages)
    return f'<div class="channel-cards">\n{items}\n          </div>'


def channel_row(pages, label, intro=""):
    if not pages:
        return ""
    intro_html = f'\n          <p class="channel-row-intro">{intro}</p>' if intro else ""
    return f"""<nav class="channel-row" aria-label="{html.escape(label)}">
          <p class="channel-row-label">{html.escape(label)}</p>{intro_html}
          {channel_cards(pages)}
        </nav>"""


def channel_pointer(g):
    """The box at the end of a guide that points to the full channel page(s)."""
    ch = g.get("channel")
    pages = channel_pages()
    if not ch or not pages:
        return ""
    match = [c for c in pages if c["channel"] == ch]
    if match:
        c = match[0]
        name = html.escape(c["channel"])
        return f"""<aside class="channel-pointer">
          <p class="channel-row-label">Bookkeeping by channel</p>
          <p>Selling on {name}? The full <a href="/channels/{c['slug']}.html">{name} bookkeeping guide</a> covers how {name} pays you, where every line of a payout goes, and what to check each month.</p>
        </aside>"""
    return channel_row(pages, "Bookkeeping by channel", "Each channel pays you differently. Read the full guide for yours:")


STATIC_PAGES = ["index.html", "privacy.html", "terms.html", "404.html", "books-check.html", "books-check-thanks.html"]
FOOTER_START, FOOTER_END = "<!-- footer-channels:start -->", "<!-- footer-channels:end -->"


def update_footers():
    """Write the 'Bookkeeping for' channel line into the footer of every static page.
    Guides and channel pages copy the footer from privacy.html, so they follow."""
    pages = channel_pages()
    links = "\n          ".join(f'<a href="/channels/{c["slug"]}.html">{html.escape(c["channel"])}</a>' for c in pages)
    block_html = (f"{FOOTER_START}\n    <div class=\"container footer-channels-wrap\">\n"
                  f"      <p class=\"footer-channels\"><span class=\"footer-channels-label\">Bookkeeping for</span>\n          {links}\n      </p>\n"
                  f"    </div>\n    {FOOTER_END}") if pages else f"{FOOTER_START}\n    {FOOTER_END}"
    for name in STATIC_PAGES:
        path = os.path.join(ROOT, name)
        s = open(path, encoding="utf-8").read()
        if FOOTER_START in s:
            s = re.sub(re.escape(FOOTER_START) + r".*?" + re.escape(FOOTER_END), lambda m: block_html, s, flags=re.S)
        else:
            s, n = re.subn(r"(\n    </div>\n)(  </footer>)", lambda m: m.group(1) + "    " + block_html + "\n" + m.group(2), s, count=1)
            if not n:
                sys.exit(f"{name}: couldn't find the end of the footer")
        open(path, "w", encoding="utf-8").write(s)


def nice_date(d):
    return d.strftime("%B %-d, %Y")


def head(title, description, url, css_version, og_type, extra=""):
    t, d = html.escape(title), html.escape(description)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="color-scheme" content="light dark" />
  <title>{t}</title>
  <meta name="description" content="{d}" />
  <link rel="canonical" href="{url}" />
  <meta property="og:type" content="{og_type}" />
  <meta property="og:site_name" content="Ledgize" />
  <meta property="og:title" content="{t}" />
  <meta property="og:description" content="{d}" />
  <meta property="og:url" content="{url}" />
  <meta property="og:image" content="{SITE}/assets/og-image.png?v=5" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{t}" />
  <meta name="twitter:description" content="{d}" />
  <meta name="twitter:image" content="{SITE}/assets/og-image.png?v=5" />
  <link rel="alternate" type="application/rss+xml" title="Ledgize Guides" href="/guides/feed.xml" />
  <link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
  <link rel="icon" href="/assets/favicon-32.png?v=2" sizes="32x32" type="image/png">
  <link rel="icon" href="/assets/favicon-192.png" sizes="192x192" type="image/png">
  <link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
  <link rel="shortcut icon" href="/favicon.ico?v=2" />
  <link rel="preload" href="/assets/fonts/source-serif4-600.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="preload" href="/assets/fonts/public-sans-400.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="/css/styles.css?v={css_version}" />{extra}
</head>
<body>

  <a href="#main-content" class="skip-link">Skip to main content</a>

"""


def tail(footer, js, analytics):
    return f"""
  {footer}

  {js}
  {analytics}
</body>
</html>
"""


def cta_box():
    return f"""<aside class="guide-cta">
          <p class="guide-cta-title">Not sure what your own books are hiding?</p>
          <p>The Free Books Health Check is a 30-minute call and a read-only review of your books. Within three business days of access, you get a one-page summary of what we found.</p>
          <div class="guide-cta-actions">
            <a href="{BOOKING}" target="_blank" rel="noopener noreferrer" class="btn btn-on-navy">Book your Free Books Health Check</a>
            <a href="/#sample" class="guide-cta-link">See a sample monthly package</a>
          </div>
          <p class="cta-note">Starts with a <span class="nowrap">30-minute</span> call &middot; No cost, no obligation</p>
          <p class="guide-cta-alt">Not ready for a call? <a href="/books-check.html">Take the 10-minute books check</a> and get written feedback by email.</p>
        </aside>"""


def author_box():
    return f"""<aside class="guide-author">
          <img src="/assets/ali-founder.jpg" alt="Ali, founder of Ledgize" width="400" height="400" loading="lazy" class="guide-author-photo" />
          <div>
            <p class="guide-author-name">Written by Ali</p>
            <p class="guide-author-role">Founder of Ledgize. A2X-certified bookkeeper and QuickBooks Online ProAdvisor, working only with e-commerce sellers on Shopify and the major marketplaces.</p>
            <p class="about-linkedin"><a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer">Connect on LinkedIn</a></p>
          </div>
        </aside>"""


def card(g):
    draft = ' <span class="guide-draft">Draft</span>' if g["draft"] else ""
    return f"""<article class="guide-card">
            <p class="guide-card-cat">{html.escape(g['category'])}{draft}</p>
            <h2 class="guide-card-title"><a href="/guides/{g['slug']}.html">{html.escape(g['title'])}</a></h2>
            <p class="guide-card-desc">{html.escape(g['description'])}</p>
            <p class="guide-card-meta">{nice_date(g['date'])} &#183; {g['minutes']} min read</p>
          </article>"""


def build_post(g, others, parts):
    header, footer, css_version, js, analytics = parts
    url = f"{SITE}/guides/{g['slug']}.html"
    ld = {
        "title": g["title"].replace('"', '\\"'),
        "desc": g["description"].replace('"', '\\"'),
    }
    schema = f"""
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "Article",
    "headline": "{ld['title']}",
    "description": "{ld['desc']}",
    "datePublished": "{g['date'].isoformat()}",
    "dateModified": "{g['updated'].isoformat()}",
    "mainEntityOfPage": "{url}",
    "image": "{SITE}/assets/og-image.png?v=5",
    "author": {{ "@type": "Person", "name": "Ali", "url": "{LINKEDIN}" }},
    "publisher": {{ "@type": "Organization", "name": "Ledgize", "logo": {{ "@type": "ImageObject", "url": "{SITE}/assets/ledgize-logo-full-1200.png" }} }}
  }}
  </script>"""
    if g["draft"]:
        schema += '\n  <meta name="robots" content="noindex" />'
    updated = ""
    if g["updated"] != g["date"]:
        updated = f" &#183; Updated {nice_date(g['updated'])}"
    more = ""
    if others:
        cards = "\n          ".join(card(o) for o in others[:2])
        more = f"""
      <section class="guides-more">
        <div class="container">
          <h2 class="guides-more-title">More guides</h2>
          <div class="guides-grid">
          {cards}
          </div>
        </div>
      </section>"""
    page = head(f"{g['title'].rstrip('.')}: Ledgize Guides", g["description"], url, css_version, "article", schema)
    page += f"""  {header}

  <main id="main-content" tabindex="-1">
    <article class="guide">
      <div class="container guide-inner">
        <nav class="guide-crumbs" aria-label="Breadcrumb"><a href="/guides/">Guides</a> <span aria-hidden="true">/</span> {html.escape(g['category'])}</nav>
        <h1 class="guide-title">{html.escape(g['title'])}</h1>
        <p class="guide-dek">{html.escape(g['description'])}</p>
        <p class="guide-meta"><img src="/assets/ali-founder.jpg" alt="" width="400" height="400" class="guide-meta-photo" /> By Ali &#183; {nice_date(g['date'])}{updated} &#183; {g['minutes']} min read</p>

        <div class="guide-body">
{g['body']}
        </div>

        {channel_pointer(g)}

        <p class="guide-disclaimer">This guide is general information, not tax, legal or accounting advice for your business. For anything about sales tax or filing, check with your CPA.</p>

        {author_box()}

        {cta_box()}
      </div>
    </article>{more}
  </main>
"""
    page += tail(footer, js, analytics)
    return page


def build_index(guides, parts):
    header, footer, css_version, js, analytics = parts
    url = f"{SITE}/guides/"
    title = "Guides: Ledgize"
    desc = "Plain-English guides for sellers on Shopify, Amazon, eBay, Walmart and TikTok Shop: what goes wrong in the books, why it happens, and what fixed looks like."
    cards = "\n          ".join(card(g) for g in guides) or '<p class="guides-empty">The first guides are on their way.</p>'
    page = head(title, desc, url, css_version, "website")
    page += f"""  {header}

  <main id="main-content" tabindex="-1">
    <section class="section guides-hero">
      <div class="container">
        <div class="kicker center">
          <span class="kicker-label">Guides</span>
        </div>
        <h1 class="section-title center">Plain-English fixes for the money problems sellers run into.</h1>
        <p class="section-lead center">Short guides for sellers on Shopify, Amazon, eBay, Walmart and TikTok Shop: what goes wrong in the books, why it happens, and what fixed looks like. Free to read, written by Ali, founder of Ledgize.</p>
        {channel_row(channel_pages(), "Start with your channel")}
        <div class="guides-grid guides-grid-index">
          {cards}
        </div>
        <div class="guides-index-cta">
          {cta_box()}
        </div>
      </div>
    </section>
  </main>
"""
    page += tail(footer, js, analytics)
    return page


def build_feed(guides):
    items = []
    for g in guides:
        link = f"{SITE}/guides/{g['slug']}.html"
        pub = dt.datetime.combine(g["date"], dt.time(12)).strftime("%a, %d %b %Y %H:%M:%S +0000")
        items.append(f"""    <item>
      <title>{html.escape(g['title'])}</title>
      <link>{link}</link>
      <guid>{link}</guid>
      <pubDate>{pub}</pubDate>
      <description>{html.escape(g['description'])}</description>
    </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Ledgize Guides</title>
    <link>{SITE}/guides/</link>
    <description>Plain-English guides for sellers on Shopify, Amazon, eBay, Walmart and TikTok Shop.</description>
{chr(10).join(items)}
  </channel>
</rss>
"""


def update_sitemap(guides):
    path = os.path.join(ROOT, "sitemap.xml")
    s = open(path, encoding="utf-8").read()
    start, end = "  <!-- guides:start -->", "  <!-- guides:end -->"
    if start not in s:
        s = s.replace("</urlset>", f"{start}\n{end}\n</urlset>")
    entries = []
    if guides:
        newest = max(g["updated"] for g in guides)
        entries.append(f"""  <url>
    <loc>{SITE}/guides/</loc>
    <lastmod>{newest.isoformat()}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""")
        for g in guides:
            entries.append(f"""  <url>
    <loc>{SITE}/guides/{g['slug']}.html</loc>
    <lastmod>{g['updated'].isoformat()}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""")
    inner = "\n".join(entries)
    s = re.sub(re.escape(start) + r".*?" + re.escape(end), start + ("\n" + inner if inner else "") + "\n" + end, s, flags=re.S)
    open(path, "w", encoding="utf-8").write(s)


def main():
    drafts = "--drafts" in sys.argv
    update_footers()
    parts = site_parts()
    all_guides = [parse(os.path.join(SRC, f)) for f in sorted(os.listdir(SRC)) if f.endswith(".html")]
    shown = [g for g in all_guides if drafts or not g["draft"]]
    shown.sort(key=lambda g: (g["date"], g["title"]), reverse=True)
    published = [g for g in shown if not g["draft"]]

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".html") or f == "feed.xml":
            os.remove(os.path.join(OUT, f))
    for g in shown:
        others = [o for o in shown if o is not g]
        with open(os.path.join(OUT, f"{g['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(build_post(g, others, parts))
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_index(shown, parts))
    with open(os.path.join(OUT, "feed.xml"), "w", encoding="utf-8") as f:
        f.write(build_feed(published))
    update_sitemap(published)
    print(f"Built {len(shown)} guide(s) ({len(published)} published, {len(shown) - len(published)} draft).")


if __name__ == "__main__":
    main()
