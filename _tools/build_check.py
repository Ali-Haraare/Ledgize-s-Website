#!/usr/bin/env python3
"""Build the 10-minute books check: /books-check.html and its thank-you page.

Answers are posted straight from the page to Web3Forms, which emails them to
ali@ledgize.com (the site has no server). Ali replies with written feedback
within 1 business day, using the feedback blocks in the review doc
"Ledgize 10-Minute Books Check: questions and feedback".

Usage, from the repository root:
  python3 _tools/build_check.py
"""

import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_guides as bg  # noqa: E402

# Web3Forms access key for ali@ledgize.com. It is public by design: it can only
# send submissions to that inbox. Leave empty to build a preview.
WEB3FORMS_KEY = "a8de0e47-0b96-4236-a67b-c7225e28f6ca"
UPDATED = "2026-12-01"

GROUPS = [
    ("Your sales against your platforms", [
        ("Sales match the platforms",
         "Last month, did the sales in your books for each channel match what that platform reported?",
         "Compare last month's sales in each platform's own report with that channel's sales line in your profit and loss."),
        ("Payouts recorded as their parts",
         "Is each payout recorded as its parts (sales, fees, refunds, sales tax), rather than as one deposit?",
         "Open one recent payout in QuickBooks. One line called sales or income means it's recorded as a deposit."),
    ]),
    ("Your profit and loss", [
        ("Fees on their own lines",
         "Do marketplace fees, payment processing, fulfillment and shipping each have their own line in your profit and loss?",
         "Run last month's profit and loss and look for a separate line for each."),
        ("Sales tax kept out of sales",
         "Is the sales tax you collect kept out of your sales figure?",
         "Look for a sales tax liability account on your balance sheet. If there's none, tax is probably sitting in sales."),
        ("Product cost follows units sold",
         "Does your product cost go up and down with what you sold each month, rather than with what you bought?",
         "Compare product cost in your profit and loss with your supplier payments for the same month. If they match, cost follows purchases."),
        ("Profit by channel",
         "Can you see profit for each sales channel separately, not just for the whole business?",
         "Check whether QuickBooks can run a profit and loss by channel. If not, you only have the total.", True),
    ]),
    ("Your balance sheet", [
        ("Holding accounts near zero",
         "Are your Uncategorized, Ask My Accountant and Undeposited Funds accounts at or near zero?",
         "Open your balance sheet and find those three accounts."),
        ("Clearing accounts return to zero",
         "Do your platform clearing accounts (Amazon, PayPal, Walmart, TikTok Shop) come back close to zero after each payout?",
         "Open each clearing account on your balance sheet and compare this month's balance with last month's.", True),
        ("Inventory value moves",
         "Does the inventory value on your balance sheet change from month to month?",
         "Look at the inventory line on your last three balance sheets.", True),
    ]),
    ("Your reconciliations", [
        ("Reconciled in the last two months",
         "Has every bank and card account been reconciled within the last two months?",
         "In QuickBooks, open Reconcile and check the last reconciled date for each account."),
    ]),
    ("Your cash and timing", [
        ("Cash gap explained",
         "Could you explain why last month's cash changed by a different amount than your profit?",
         "Compare last month's profit with the change in your bank balance. Can you name what makes up the difference?"),
        ("Books finished within 15 days",
         "Were last month's books finished within 15 days of month end?",
         "What's the most recent month you have a finished profit and loss for?"),
    ]),
]
ABOUT = [
    ("Accounting software", ["QuickBooks Online", "Xero", "Spreadsheets", "Other"]),
    ("Who keeps the books", ["Me", "A bookkeeper", "An accountant", "Nobody yet"]),
    ("Monthly sales", ["Under $70k", "$70k to $500k", "Over $500k"]),
]
CHANNELS = ["Shopify", "Amazon", "eBay", "Walmart", "TikTok Shop", "Other"]


def form():
    n = 0
    out = []
    for gi, (gname, qs) in enumerate(GROUPS):
        out.append(f'<fieldset class="check-group"><legend class="check-group-title">{html.escape(gname)}</legend>')
        for item in qs:
            short, q, how = item[:3]
            na = len(item) > 3 and item[3]
            n += 1
            field = f"Q{n:02d} {short}"
            choices = ("Yes", "No", "Not sure") + (("Doesn't apply",) if na else ())
            opts = "".join(
                f'<label class="check-opt"><input type="radio" name="{html.escape(field)}" value="{v}"{" required" if v == "Yes" else ""} /><span>{v}</span></label>'
                for v in choices)
            out.append(f'''<div class="check-q" role="radiogroup" aria-labelledby="q{n}">
              <p class="check-q-text" id="q{n}"><span class="check-q-num">{n}</span>{html.escape(q)}</p>
              <p class="check-q-how"><strong>How to check:</strong> {html.escape(how)}</p>
              <div class="check-opts">{opts}</div>
            </div>''')
        out.append("</fieldset>")
    about = "".join(
        f'<div class="check-about-q" role="radiogroup" aria-label="{html.escape(label)}"><p class="check-label">{html.escape(label)} <em>(optional)</em></p><div class="check-chans">'
        + "".join(f'<label class="check-chan"><input type="radio" name="{html.escape(label)}" value="{html.escape(o)}" /><span>{html.escape(o)}</span></label>' for o in opts)
        + "</div></div>"
        for label, opts in ABOUT)
    chans = "".join(f'<label class="check-chan"><input type="checkbox" name="Channels" value="{c}" /><span>{c}</span></label>' for c in CHANNELS)
    key = WEB3FORMS_KEY or "WEB3FORMS_KEY_NOT_SET"
    return f'''<form class="check-form" action="https://api.web3forms.com/submit" method="POST">
            <input type="hidden" name="access_key" value="{key}" />
            <input type="hidden" name="subject" value="Books check: new answers" />
            <input type="hidden" name="from_name" value="ledgize.com books check" />
            <input type="hidden" name="redirect" value="{bg.SITE}/books-check-thanks.html" />
            <input type="checkbox" name="botcheck" class="check-hp" tabindex="-1" autocomplete="off" aria-hidden="true" />
            {"".join(out)}
            <fieldset class="check-group check-send check-about"><legend class="check-group-title">About your business</legend>
              <div class="check-about-grid">{about}</div>
              <label class="check-field check-note"><span>Anything you'd like us to look at? <em>(optional)</em></span>
                <textarea name="Note" rows="3" maxlength="500" placeholder="e.g. My Amazon payouts never match my sales."></textarea>
              </label>
              <p class="check-hint">Please don't include passwords or account numbers.</p>
            </fieldset>
            <fieldset class="check-group check-send"><legend class="check-group-title">Where should we send your feedback?</legend>
              <div class="check-why">
                <p class="check-why-title">Why we ask for your email</p>
                <p>Your feedback isn't generated on this page. Ali reads your answers and writes it himself, so it needs somewhere to go. You'll get one email within 1 business day, and we won't use your address for anything else unless you tick the box below.</p>
              </div>
              <div class="check-fields">
                <label class="check-field"><span>Email for your feedback</span><input type="email" name="email" required autocomplete="email" /></label>
                <label class="check-field"><span>First name <em>(optional)</em></span><input type="text" name="name" autocomplete="given-name" /></label>
              </div>
              <p class="check-label">Where do you sell? <em>(optional)</em></p>
              <div class="check-chans">{chans}</div>
              <label class="check-optin"><input type="checkbox" name="Also send new guides" value="Yes" /><span>Also send me new guides by email. About one every 10 days; unsubscribe anytime.</span></label>
              <button type="submit" class="btn btn-primary btn-lg">Send my answers</button>
              <p class="check-limit">Your feedback is based on your answers only. It isn't a review of your books.</p>
            </fieldset>
          </form>'''


def page(title, h1, desc, body, slug, parts, noindex=False):
    header, footer, css_version, js, analytics = parts
    header = header.replace(' aria-current="page"', "")
    url = f"{bg.SITE}/{slug}.html"
    extra = '\n  <meta name="robots" content="noindex" />' if noindex else ""
    return bg.head(title, desc, url, css_version, "website", extra) + f"""  {header}

  <main id="main-content" tabindex="-1">
    <article class="guide check-page">
      <div class="container guide-inner">
        <h1 class="guide-title">{html.escape(h1)}</h1>
        <p class="guide-dek">{desc if noindex else html.escape(desc)}</p>
        {body}
      </div>
    </article>
  </main>
""" + bg.tail(footer, js, analytics)


def main():
    parts = bg.site_parts()
    intro = '''<p class="check-intro">Each question comes with a line on how to check it. Answer what you can, choose "Not sure" for the rest, and Ali will email you written feedback within 1 business day: what each "No" or "Not sure" usually means, and how to fix it.</p>
        '''
    body = intro + form()
    with open(os.path.join(bg.ROOT, "books-check.html"), "w", encoding="utf-8") as f:
        f.write(page("The 10-minute books check: Ledgize",
                     "The 10-minute books check.",
                     "Twelve questions that show whether your e-commerce books can be trusted, with written feedback on your answers by email.",
                     body, "books-check", parts))
    thanks = f'''<div class="check-thanks">
          <p>Ali will read your answers and email your feedback within 1 business day. If it hasn't arrived by then, check your spam folder, or write to <a class="inline-link" href="mailto:ali@ledgize.com">ali@ledgize.com</a>.</p>
          <p>While you wait: the <a class="inline-link" href="/guides/">guides</a> cover the most common problems in more depth, and the <a class="inline-link" href="/#sample">sample monthly package</a> shows what clean books look like.</p>
        </div>'''
    with open(os.path.join(bg.ROOT, "books-check-thanks.html"), "w", encoding="utf-8") as f:
        f.write(page("Thanks, your answers are in: Ledgize", "Thanks, your answers are in.",
                     "Your books check feedback is on its way.", thanks, "books-check-thanks", parts, noindex=True))
    # sitemap entry for the check page only
    path = os.path.join(bg.ROOT, "sitemap.xml")
    s = open(path, encoding="utf-8").read()
    start, end = "  <!-- check:start -->", "  <!-- check:end -->"
    if start not in s:
        s = s.replace("</urlset>", f"{start}\n{end}\n</urlset>")
    entry = f"""  <url>
    <loc>{bg.SITE}/books-check.html</loc>
    <lastmod>{UPDATED}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>"""
    s = re.sub(re.escape(start) + r".*?" + re.escape(end), start + "\n" + entry + "\n" + end, s, flags=re.S)
    open(path, "w", encoding="utf-8").write(s)
    print("Built the books check" + ("" if WEB3FORMS_KEY else " (preview: no Web3Forms key yet)") + ".")


if __name__ == "__main__":
    main()
