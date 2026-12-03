#!/usr/bin/env python3
"""Build the five static pages of the site from resume.json. The pages ship zero JavaScript.

Usage: python3 scripts/build_site.py

Each nav item is its own page (About, Experience, Education, Skills, Interests), so the
"tabs" are real links: they work without script, deep-link, and keep the back button.
Cross-document view transitions (css/site.css) animate between them, and speculation
rules prerender a page as soon as the visitor shows intent to open it.

Content comes from resume.json (basics, work, education, skills, meta.site.about).
Website-only copy that the resume doesn't carry lives in SITE below.
Before publishing, run: ../career/check_public.sh *.html
"""
import base64
import hashlib
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_URL = "https://adam-granieri.github.io"
MONTHS = "January February March April May June July August September October November December".split()

PAGES = [  # (file, nav label, description; None = resume summary)
    ("index.html", "About", None),
    ("experience.html", "Experience",
     "Work history: billing, logistics, and route-optimization software at RoadRunner Recycling, plus earlier internships."),
    ("education.html", "Education", "B.S. in Engineering, Computer Engineering, University of Pittsburgh (Cum Laude)."),
    ("skills.html", "Skills", "Languages, frameworks, infrastructure, and engineering practices."),
    ("interests.html", "Interests", "Campus leadership at Pitt, food, stories, and computer hardware."),
]

# Copy that only the website uses.
SITE = {
    "extra_education": [
        {"institution": "Lower Merion High School", "studyType": "High School Diploma",
         "startDate": "2012-08", "endDate": "2016-06"},
    ],
    # Roles shown collapsed under "Earlier" on the Experience page.
    "earlier_orgs": ["University of Pittsburgh, Office of Residence Life", "Lavner Camps"],
    "interests": [
        "At Pitt, I was the founding Treasurer of the university's chapter of the Association for "
        "Computing Machinery (ACM). I also spent two years in Residence Life: first as a Resident "
        "Assistant for the First-Year Engineering Living Learning Community, then as Lead Resident "
        "Assistant for a first-year hall of 639 students, a role I took on to grow my "
        "people and leadership skills.",
        "Outside of work I'm a vegetarian foodie, always exploring the restaurant scene wherever I am, "
        "which these days means Philadelphia. I also love film, books, video games, and anything else that "
        "tells a great story. My family has a self-proclaimed weakness for anything epic, and I'm no different.",
        "Computer hardware is what first pulled me into Computer Engineering, so at any point in the "
        "day you can probably find me reading about the latest advance in consumer electronics.",
    ],
}

# The only <script> on the site: declarative JSON, not JavaScript. Its hash goes in the CSP.
_NAV_LINKS = {"and": [{"selector_matches": ".tabs a"}, {"not": {"selector_matches": "[aria-current]"}}]}
SPECULATION = json.dumps({"prefetch": [{"where": _NAV_LINKS, "eagerness": "eager"}],
                          "prerender": [{"where": _NAV_LINKS, "eagerness": "moderate"}]},
                         separators=(",", ":"))
SPECULATION_HASH = base64.b64encode(hashlib.sha256(SPECULATION.encode()).digest()).decode()
CSP = ("default-src 'self'; "
       f"script-src 'sha256-{SPECULATION_HASH}' 'inline-speculation-rules'; "
       "style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
       "img-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'")


def esc(text):
    return html.escape(text or "", quote=True)


def asset_version(path):
    """Short content hash so browsers and the Pages CDN pick up changes."""
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()[:10]


def month(value):
    """'2026-04' -> <time datetime="2026-04">April 2026</time>; missing -> present."""
    if not value:
        return "present"
    parts = value.split("-")  # JSON Resume allows YYYY, YYYY-MM, YYYY-MM-DD
    label = f"{MONTHS[int(parts[1]) - 1]} {parts[0]}" if len(parts) > 1 else parts[0]
    return f'<time datetime="{esc(value)}">{label}</time>'


def date_range(start, end):
    # The visible dash is decorative; screen readers hear "June 2020 to present".
    return (f'{month(start)}<span aria-hidden="true">—</span>'
            f'<span class="sr-only"> to </span>{month(end)}')


def slug(*parts):
    words = " ".join(p for p in parts if p).lower()
    return "-".join("".join(c if c.isalnum() else " " for c in words).split())


def entry(when, title, org=None, body="", anchor=None):
    """One timeline row. Dates come first in the DOM, matching the visual order."""
    org_html = f'<p class="org">{esc(org)}</p>' if org else ""
    id_attr = f' id="{esc(anchor)}"' if anchor else ""
    return (f'<li class="entry"{id_attr}>'
            f'<p class="when">{when}</p>'
            f'<article class="what"><header><h2 class="title">{esc(title)}</h2>{org_html}</header>{body}</article>'
            f'</li>')


def timeline(rows):
    return '<ol class="timeline" role="list">' + "".join(rows) + "</ol>"


def bullets(items):
    if not items:
        return ""
    if len(items) == 1:
        return f'<p class="points">{esc(items[0])}</p>'
    return '<ul class="points">' + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


def links(basics):
    items = [f'<li><a href="{esc(p["url"])}" rel="me">{esc(p["network"])}</a></li>' for p in basics["profiles"]]
    items.append('<li><a href="resume.pdf" type="application/pdf">Résumé (PDF)</a></li>')
    return '<ul class="links" role="list">' + "".join(items) + "</ul>"


def updated(day):
    return month(day)


# ---------------------------------------------------------------- page bodies

def about(r):
    paras = "".join(f"<p>{esc(p)}</p>" for p in r["meta"]["site"]["about"])
    return (f'<div class="about">'
            f'<img class="portrait" src="img/portrait.jpg" width="534" height="534" '
            f'alt="Adam Granieri smiling outdoors in front of flowering hydrangeas." fetchpriority="high">'
            f'<div class="prose">{paras}</div>'
            f'</div>')


def experience(r):
    earlier = set(SITE["earlier_orgs"])
    main_rows, old_rows = [], []
    for job in r["work"]:
        org = job["name"] + (f', {job["location"]}' if job.get("location") else "")
        row = entry(date_range(job.get("startDate"), job.get("endDate")), job["position"], org,
                    bullets(job.get("highlights")), slug(job["position"], job.get("startDate", "")[:4]))
        (old_rows if job["name"] in earlier else main_rows).append(row)
    out = timeline(main_rows)
    if old_rows:
        out += ('<details class="earlier"><summary>Earlier: campus leadership and teaching</summary>'
                + timeline(old_rows) + "</details>")
    return out


def education(r):
    rows = []
    for ed in r["education"] + SITE["extra_education"]:
        detail = [x for x in (ed.get("area"), ed.get("score")) if x]
        body = ('<p class="detail">' + "<br>".join(esc(d) for d in detail) + "</p>") if detail else ""
        study = "Bachelor of Science in Engineering" if ed.get("studyType") == "B.S. in Engineering" else ed.get("studyType")
        rows.append(entry(date_range(ed.get("startDate"), ed.get("endDate")), ed["institution"], study, body))
    return timeline(rows)


def skills(r):
    groups = "".join(
        f'<section class="skill-group"><h2 class="title">{esc(g["name"])}</h2>'
        f'<ul class="chips" role="list">{"".join(f"<li>{esc(k)}</li>" for k in g["keywords"])}</ul></section>'
        for g in r["skills"])
    return f'<div class="skills">{groups}</div>'


def interests(_r):
    return '<div class="interests prose">' + "".join(f"<p>{esc(p)}</p>" for p in SITE["interests"]) + "</div>"


BODIES = {"index.html": about, "experience.html": experience, "education.html": education,
          "skills.html": skills, "interests.html": interests}


# ---------------------------------------------------------------- shell

def nav(current):
    items = []
    for file, label, _ in PAGES:
        href = "./" if file == "index.html" else file
        if file == current:  # the indicator span carries the cross-page view-transition name
            items.append(f'<li><a href="{href}" aria-current="page" data-label="{label}">{label}'
                         f'<span class="ind" aria-hidden="true"></span></a></li>')
        else:
            items.append(f'<li><a href="{href}" data-label="{label}">{label}</a></li>')
    return '<nav class="tabs" aria-label="Sections"><ul>' + "".join(items) + "</ul></nav>"


def page(r, file, label, description):
    b = r["basics"]
    is_home = file == "index.html"
    title = f'{b["name"]} · {b["label"]}' if is_home else f'{label} | {b["name"]}'
    desc = description or b["summary"]
    url = f"{SITE_URL}/" if is_home else f"{SITE_URL}/{file}"
    # The name is the site's identity on every page; each page's own h1 names its section.
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{CSP}">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="text-scale" content="scale">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <meta name="color-scheme" content="light dark">
  <meta name="theme-color" content="#faf9f5" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#1c1a17" media="(prefers-color-scheme: dark)">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="profile">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{SITE_URL}/img/portrait.jpg">
  <link rel="icon" href="img/favicon.ico" sizes="any">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Kalnia:wght@500..600&amp;family=Lato:ital,wght@0,400;0,700;1,700&amp;display=swap">
  <link rel="stylesheet" href="css/site.css?v={asset_version('css/site.css')}">
  <link rel="expect" href="#main" blocking="render">
  <script type="speculationrules">{SPECULATION}</script>
</head>
<body>
  <header class="masthead">
    <a class="skip" href="#content">Skip to content</a>
    <p class="name">{esc(b["name"])}</p>
    <p class="tagline">{esc(b["label"])}</p>
    {nav(file)}
  </header>
  <main id="main" class="page page-{esc(label.lower())}">
    <h1 class="sr-only" id="content" tabindex="-1">{esc(label)}</h1>
    {BODIES[file](r)}
  </main>
  <footer class="colophon">
    {links(b)}
    <p>{esc(b["location"]["city"])}, {esc(b["location"]["region"])} · Updated {updated(r["meta"]["lastModified"])} · Plain HTML and CSS, no JavaScript</p>
  </footer>
</body>
</html>
"""


def main():
    resume = json.loads((ROOT / "resume.json").read_text())
    for file, label, description in PAGES:
        (ROOT / file).write_text(page(resume, file, label, description))
        print("wrote", file)


if __name__ == "__main__":
    main()
