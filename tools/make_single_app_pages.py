"""make_single_app_pages.py - makes one app's privacy, terms and operator pages from the family templates, the same way
ensure-all-family-legal-pages.ps1 does (Expand-N78PublicLegalTemplate + Convert-N78PublicLegalHtmlForPages), for an app
that isn't in the family catalog (N78-Cosmos\\N78-Kit\\identity\\family-apps.json is not on this PC). Also rebuilds
index.html and, with --baselines, writes the plain-text embedded copies (N78-STD-LEGAL-01 section 3) for the app.

Usage: python tools\\make_single_app_pages.py "<Display name>" <slug> "<one job>" [--baselines <folder>] [--identity <product.identity.json>]
--identity takes the dates and terms version from the product's identity file (privacy_last_updated, terms_effective,
terms_version) instead of the family defaults.
Called by: Claude, by hand. Once per legal change for that app.
"""
import datetime
import html
import json
import os
import re
import sys
import urllib.parse

# ---------------------------------------------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------------------------------------------
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://nivo78.github.io/N78-Public-Legal/pages"
TITLES = {"privacy": "Privacy Policy", "terms": "Terms of Use", "operator": "Operator Responsibility Disclaimer"}


# ---------------------------------------------------------------------------------------------------------------
# main - expands the three templates, writes the pages, the index and (optionally) the baselines.
# Called by: the command line. Once.
# ---------------------------------------------------------------------------------------------------------------
def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    name, slug, job = sys.argv[1], sys.argv[2], sys.argv[3]
    tpl = os.path.join(REPO, "templates")
    extra = {
        "{{TERMS_PRODUCT_BODY_EXTRA}}": read_optional(os.path.join(tpl, "terms-bodies", name + ".html")),
        "{{OPERATOR_BODY_EXTRA}}": read_optional(os.path.join(tpl, "operator-bodies", name + ".html")),
        "{{TERMS_PAYMENTS_PARAGRAPH}}": "<p>When the App is sold, it is sold through the Microsoft Store, which processes the purchase and any trial under its own terms. We do not receive your payment card number.</p>",
    }
    dates = {}
    if "--identity" in sys.argv:
        with open(sys.argv[sys.argv.index("--identity") + 1], encoding="utf-8-sig") as f:
            ident = json.load(f)
        dates = {"{{PRIVACY_LAST_UPDATED}}": ident.get("privacy_last_updated", ""), "{{TERMS_EFFECTIVE}}": ident.get("terms_effective", ""),
                 "{{TERMS_VERSION}}": str(ident.get("terms_version", ""))}
        extra.update({k: v for k, v in dates.items() if v})
    appendix = read_optional(os.path.join(tpl, "permissions_appendix." + name + ".html")) or read_optional(os.path.join(tpl, "permissions_appendix.default.html"))
    texts = {}
    for kind in ("privacy", "terms", "operator"):
        body = read_optional(os.path.join(tpl, kind + "_family.html"))
        body = expand(body, name, slug, job, appendix, extra)
        page = convert(body, name, kind)
        out = os.path.join(REPO, "pages", f"{name}.{kind}.html")
        with open(out, "w", encoding="utf-8", newline="") as f:
            f.write(page.rstrip().replace("\r\n", "\n").replace("\n", "\r\n") + "\r\n")
        texts[kind] = plain(page)
        print("Wrote pages/" + os.path.basename(out))
    write_index()
    if "--baselines" in sys.argv:
        folder = sys.argv[sys.argv.index("--baselines") + 1]
        os.makedirs(folder, exist_ok=True)
        for kind in ("privacy", "terms", "operator"):
            with open(os.path.join(folder, kind + "-baseline.txt"), "w", encoding="utf-8", newline="") as f:
                f.write(texts[kind].replace("\n", "\r\n") + "\r\n")
        print("Wrote baselines to " + folder)
    return 0


# ---------------------------------------------------------------------------------------------------------------
# convert - wraps a bare template body in the page shell (Convert-N78PublicLegalHtmlForPages). Called by: main.
# ---------------------------------------------------------------------------------------------------------------
def convert(h, name, kind):
    h = h.replace('href="../../legal.css"', 'href="../legal.css"')
    short = re.sub(r"N78-", "", name)
    h = h.replace('href="../support/"', f'href="https://nivo78.com/{short}/support/"')
    if "<html" not in h:
        h = ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\">\n"
             "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n"
             f"  <title>{name} \u2014 {TITLES[kind]}</title>\n  <meta name=\"robots\" content=\"index, follow\">\n"
             "  <link rel=\"stylesheet\" href=\"../legal.css\">\n</head>\n<body>\n<main class=\"app\">\n"
             f"<article class=\"panel legal-prose\">\n{h}\n</article>\n</main>\n</body>\n</html>")
    return h


# ---------------------------------------------------------------------------------------------------------------
# expand - fills the template placeholders (Expand-N78PublicLegalTemplate). Called by: main. Per page.
# ---------------------------------------------------------------------------------------------------------------
def expand(text, name, slug, job, appendix, extra):
    m = {
        "{{PRODUCT_TITLE}}": name, "{{PRODUCT_SLUG}}": slug, "{{ONE_JOB}}": job,
        "{{COPYRIGHT_YEAR}}": str(datetime.date.today().year),
        "{{PUBLIC_PRIVACY_URL}}": url(name, "privacy"), "{{PUBLIC_TERMS_URL}}": url(name, "terms"),
        "{{PUBLIC_OPERATOR_URL}}": url(name, "operator"),
        "{{PRIVACY_LAST_UPDATED}}": "October 22, 2026", "{{TERMS_EFFECTIVE}}": "October 22, 2026", "{{TERMS_VERSION}}": "2",
        "{{TERMS_PRODUCT_BODY_EXTRA}}": "", "{{TERMS_DATA_BODY_EXTRA}}": "", "{{TERMS_PAYMENTS_PARAGRAPH}}": "",
        "{{OPERATOR_EFFECTIVE}}": "October 4, 2026", "{{OPERATOR_VERSION}}": "1", "{{PERMISSIONS_APPENDIX}}": appendix,
    }
    m.update({k: v for k, v in extra.items()})                         # product bodies, payments and identity dates
    for k, v in m.items():
        text = text.replace(k, v.strip() if k.endswith("EXTRA}}") else v)
    return text


# ---------------------------------------------------------------------------------------------------------------
# plain - the page as plain text (the WinForms module's HtmlToPlain). Called by: main. Per page.
# ---------------------------------------------------------------------------------------------------------------
def plain(h):
    t = re.sub(r"(?si)<(script|style).*?</\1>", "", h)
    t = re.sub(r"\s+", " ", t)                                        # HTML line wraps are not paragraph breaks
    t = re.sub(r"(?i)<br\s*/?>", "\n", t)
    t = re.sub(r"(?i)</p>|</h[1-6]>", "\n\n", t)
    t = re.sub(r"(?i)<li>", "\n\u2022 ", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    lines = [re.sub(r"\s+", " ", l).strip() for l in t.splitlines()]
    return "\n".join(l for l in lines if l)


# ---------------------------------------------------------------------------------------------------------------
# read_optional - a template file's text, or "". Called by: main.
# ---------------------------------------------------------------------------------------------------------------
def read_optional(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8-sig") as f:
        return f.read().replace("\r\n", "\n")


# ---------------------------------------------------------------------------------------------------------------
# url - a page's public address (Get-N78PublicLegalPageUrl). Called by: expand.
# ---------------------------------------------------------------------------------------------------------------
def url(name, kind):
    return BASE + "/" + urllib.parse.quote(f"{name}.{kind}.html")


# ---------------------------------------------------------------------------------------------------------------
# write_index - index.html listing every page (Write-N78PublicLegalIndex). Called by: main. Once.
# ---------------------------------------------------------------------------------------------------------------
def write_index():
    order = {"privacy": 0, "terms": 1, "operator": 2}
    label = {"privacy": "Privacy", "terms": "Terms", "operator": "Operator disclaimer"}
    rows = []
    for f in sorted(os.listdir(os.path.join(REPO, "pages"))):
        m = re.match(r"(.+)\.(privacy|terms|operator)\.html$", f)
        if m:
            rows.append((m.group(1), order[m.group(2)], label[m.group(2)], f))
    lines = ['<!DOCTYPE html>', '<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">',
             '<title>Nivo78 \u2014 public legal mirror</title>', '<link rel="stylesheet" href="legal.css">',
             '</head><body><main class="app"><article class="panel legal-prose">', '<h1>Nivo78 public legal mirror</h1>',
             '<p>Canonical public <strong>Privacy Policy</strong>, <strong>Terms of Use</strong>, and <strong>Operator Responsibility Disclaimer</strong> for every Nivo78 app (website sources via <code>tools/sync-from-n78-website.ps1</code>; family templates via <code>tools/ensure-all-family-legal-pages.ps1</code>). Marketing: <a class="text-link" href="https://nivo78.com/">nivo78.com</a>.</p>',
             '<ul>']
    for app, _, lab, f in sorted(rows, key=lambda r: (r[0], r[1])):
        lines.append(f'<li><a class="text-link" href="pages/{f}">{app} \u2014 {lab}</a></li>')
    lines += ['</ul>', '</article></main></body></html>']
    with open(os.path.join(REPO, "index.html"), "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(lines) + "\r\n")


if __name__ == "__main__":
    sys.exit(main())
