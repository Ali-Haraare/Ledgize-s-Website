#!/usr/bin/env python3
"""Build the channel pages of ledgize.com (Walmart, TikTok Shop, ...).

Each page is one file in _channels/ : a short header between two "---" lines,
then the body as HTML. Output goes to channels/<slug>.html and the sitemap,
between the "channels" markers. The page shell (header, footer, head) is
shared with the guides, so both stay in step with the homepage.

Usage, from the repository root:
  python3 _tools/build_channels.py

Header fields: title, h1, description, channel, updated (YYYY-MM-DD),
and card (optional: the short line under the channel name on channel cards)

Pages of TOC_MIN_WORDS or more get an "On this page" list, built from the
<h2> headings and placed before the first one. A section headed
"Questions sellers ask" (<h3> question, then <p> answers) is also marked
up as an FAQPage for search engines.
"""

import datetime as dt
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_guides as bg  # noqa: E402

SRC = os.path.join(bg.ROOT, "_channels")
TOC_MIN_WORDS = 1500
FAQ_HEADING = "Questions sellers ask"
OUT = os.path.join(bg.ROOT, "channels")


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
    for field in ("title", "h1", "description", "channel", "updated"):
        if not meta.get(field):
            sys.exit(f"{path}: missing '{field}'")
    bg.check_description(path, meta["description"])
    meta["slug"] = os.path.splitext(os.path.basename(path))[0]
    meta["updated"] = dt.date.fromisoformat(meta["updated"])
    meta["body"] = m.group(2).strip()
    if "—" in meta["body"]:
        sys.exit(f"{path}: contains an em dash")
    return meta


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", html.unescape(re.sub(r"<[^>]+>", "", text)).lower()).strip("-")


def add_toc(body):
    """Give every <h2> an id and, on long pages, put a contents list before the first one."""
    heads = []

    def tag(m):
        label = m.group(1)
        hid = slugify(label)
        heads.append((hid, label))
        return f'<h2 id="{hid}">{label}</h2>'

    body = re.sub(r"<h2>(.*?)</h2>", tag, body)
    if len(text_of(body)) < TOC_MIN_WORDS or len(heads) < 4:
        return body
    items = "\n".join(f'    <li><a href="#{hid}">{label}</a></li>' for hid, label in heads)
    toc = f'<nav class="page-toc" aria-label="On this page">\n  <p class="page-toc-label">On this page</p>\n  <ol>\n{items}\n  </ol>\n</nav>\n'
    i = body.find("<h2 ")
    return body[:i] + toc + body[i:]


def faq_schema(body):
    m = re.search(r"<h2[^>]*>" + re.escape(FAQ_HEADING) + r"</h2>(.*?)(?=<h2|$)", body, re.S)
    if not m:
        return ""
    pairs = re.findall(r"<h3>(.*?)</h3>\s*((?:<p>.*?</p>\s*)+)", m.group(1), re.S)
    if not pairs:
        return ""
    import json
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": " ".join(text_of(q)),
             "acceptedAnswer": {"@type": "Answer", "text": " ".join(text_of(a))}}
            for q, a in pairs
        ],
    }
    return f'\n  <script type="application/ld+json">\n  {json.dumps(data)}\n  </script>'


def build(c, parts):
    header, footer, css_version, js, analytics = parts
    header = header.replace(' aria-current="page"', "")
    url = f"{bg.SITE}/channels/{c['slug']}.html"
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{bg.SITE}/"},
            {"@type": "ListItem", "position": 2, "name": c["title"], "item": url},
        ],
    }
    import json
    body = add_toc(bg.absolute_links(c["body"]))
    extra = f'\n  <script type="application/ld+json">\n  {json.dumps(crumbs)}\n  </script>' + faq_schema(body)
    return bg.head(f"{c['title']}: Ledgize", c["description"], url, css_version, "website", extra) + f"""  {header}

  <main id="main-content" tabindex="-1">
    <article class="guide channel-page">
      <div class="container guide-inner">
        <nav class="guide-crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span aria-hidden="true">/</span> {html.escape(c['channel'])}</nav>
        <h1 class="guide-title">{html.escape(c['h1'])}</h1>
        <p class="guide-dek">{html.escape(c['description'])}</p>
        <p class="guide-meta"><img src="/assets/ali-founder.jpg" alt="" width="400" height="400" class="guide-meta-photo" /> By Ali &#183; Updated {bg.nice_date(c['updated'])}</p>
        <div class="guide-body">
          {body}
        </div>
        {bg.channel_row([o for o in bg.channel_pages() if o["slug"] != c["slug"]], "Sell on more than one channel?")}
        <p class="guide-disclaimer">This page is general information, not tax, legal or accounting advice for your business. For anything about sales tax or filing, check with your CPA.</p>
        {bg.author_box()}
        {bg.cta_box()}
      </div>
    </article>
  </main>
""" + bg.tail(footer, js, analytics)


def update_home(pages):
    """Link each channel name on the homepage to its page, once that page exists."""
    path = os.path.join(bg.ROOT, "index.html")
    s = open(path, encoding="utf-8").read()
    live = {c["channel"]: c["slug"] for c in pages}

    def name(ch, nowrap_class):
        label = f'<span class="nowrap">{ch}</span>' if " " in ch and not nowrap_class else ch
        if ch in live:
            cls = ' class="nowrap"' if " " in ch and nowrap_class else ""
            return f'<a href="/channels/{live[ch]}.html"{cls}>{ch}</a>'
        return label

    items = "\n".join(f"              <li>{name(ch, False)}</li>" for ch in bg.CHANNEL_ORDER)
    s, n1 = re.subn(r'(<ul class="hero-channels-list">\n).*?(\n\s*</ul>)', lambda m: m.group(1) + items + m.group(2), s, count=1, flags=re.S)
    names = [name(ch, True) for ch in bg.CHANNEL_ORDER]
    listed = ", ".join(names[:-1]) + " and " + names[-1]
    s, n2 = re.subn(r'(<p class="stack-scope">Built for ).*?( sellers who use QuickBooks Online\.)', lambda m: m.group(1) + listed + m.group(2), s, count=1, flags=re.S)
    if not (n1 and n2):
        sys.exit("index.html: couldn't find the channel list or the 'Built for' line")
    open(path, "w", encoding="utf-8").write(s)


def update_sitemap(pages):
    path = os.path.join(bg.ROOT, "sitemap.xml")
    s = open(path, encoding="utf-8").read()
    start, end = "  <!-- channels:start -->", "  <!-- channels:end -->"
    if start not in s:
        s = s.replace("</urlset>", f"{start}\n{end}\n</urlset>")
    entries = [f"""  <url>
    <loc>{bg.SITE}/channels/{c['slug']}.html</loc>
    <lastmod>{c['updated'].isoformat()}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""" for c in pages]
    inner = "\n".join(entries)
    s = re.sub(re.escape(start) + r".*?" + re.escape(end), start + ("\n" + inner if inner else "") + "\n" + end, s, flags=re.S)
    open(path, "w", encoding="utf-8").write(s)


def main():
    parts = bg.site_parts()
    pages = [parse(os.path.join(SRC, f)) for f in sorted(os.listdir(SRC)) if f.endswith(".html")]
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".html"):
            os.remove(os.path.join(OUT, f))
    for c in pages:
        with open(os.path.join(OUT, f"{c['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(build(c, parts))
    update_sitemap(pages)
    update_home(pages)
    print(f"Built {len(pages)} channel page(s).")


if __name__ == "__main__":
    main()
