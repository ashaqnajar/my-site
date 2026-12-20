#!/usr/bin/env python3
"""Convert an accepted Word manuscript (.docx) into a journal-style PDF (Sage-like layout).

Usage:
    python make_pdf.py manuscript.docx meta.yaml [-o output.pdf] [--journal journal.yaml]

Needs: Python 3.8+, PyYAML (pip install pyyaml pypdf), pandoc, and Google Chrome / Chromium / Edge.
"""
import argparse, html, os, re, shutil, subprocess, sys, tempfile
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def find_chrome():
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"]
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    for p in [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]:
        if Path(p).exists():
            return p
    sys.exit("Could not find Chrome/Chromium/Edge. Install Chrome or set CHROME_PATH.")


def fmt_date(v):
    if not v:
        return ""
    if isinstance(v, date):
        d = v
    else:
        try:
            d = date.fromisoformat(str(v))
        except ValueError:
            return str(v)
    return f"{d.day} {d.strftime('%B %Y')}"


def esc(s):
    return html.escape(str(s or ""), quote=True)


def css_str(s):
    return str(s).replace("\\", "\\\\").replace('"', '\\"')


def author_surname(name):
    return name.strip().split()[-1] if name.strip() else ""


def short_authors(authors):
    names = [author_surname(a["name"]) for a in authors]
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return f"{names[0]} et al."


def build_html(meta, jr, body_html):
    authors = meta.get("authors", [])
    affils = meta.get("affiliations", [])
    auth_html = []
    for a in authors:
        s = esc(a["name"])
        marks = []
        if a.get("affiliation"):
            marks.append(str(a["affiliation"]))
        if a.get("corresponding"):
            marks.append("*")
        if marks:
            s += "<sup>" + ",".join(marks) + "</sup>"
        if a.get("orcid"):
            s += f' <span class="orcid-id" style="font-weight:400;font-size:7.5pt;color:#6b8e23">ORCID {esc(a["orcid"])}</span>'
        auth_html.append(s)
    affil_html = "".join(f"<div><sup>{i}</sup> {esc(t)}</div>" for i, t in enumerate(affils, 1))
    corr = [a for a in authors if a.get("corresponding")]
    corr_html = ""
    if corr:
        c = corr[0]
        corr_html = f"<p><b>Corresponding author</b><br>{esc(c['name'])}" + (f"<br>{esc(c['email'])}" if c.get("email") else "") + "</p>"

    abstract_paras = "".join(f"<p>{esc(p.strip())}</p>" for p in re.split(r"\n\s*\n", str(meta.get("abstract", "")).strip()) if p.strip())
    kw = ", ".join(esc(k) for k in meta.get("keywords", []))
    doi = str(meta.get("doi") or "").strip()
    doi_html = f'<p><b>DOI</b><br>https://doi.org/{esc(doi)}</p>' if doi else ""
    dates = []
    for label, key in (("Received", "received"), ("Revised", "revised"), ("Accepted", "accepted"), ("Published", "published")):
        if meta.get(key):
            dates.append(f"<b>{label}</b> {esc(fmt_date(meta[key]))}")
    dates_html = "<p>" + "<br>".join(dates) + "</p>" if dates else ""
    lic = str(meta.get("license") or "").upper().replace("-", " ")
    lic_html = f"<p><b>Licence</b><br>{esc(lic)}</p>" if lic else ""
    cite_how = ""
    if authors:
        cite_how = (f"{esc(short_authors(authors))} ({esc(meta.get('year'))}). {esc(meta.get('title'))}. "
                    f"<i>{esc(jr['name'])}</i>, {esc(meta.get('volume'))}({esc(meta.get('issue'))})"
                    + (f". https://doi.org/{esc(doi)}" if doi else "") + ".")
    decl = meta.get("declarations") or {}
    back = ""
    for key, label in (("acknowledgements", "Acknowledgements"), ("conflict_of_interest", "Declaration of conflicting interests"), ("funding", "Funding")):
        if decl.get(key):
            back += f"<h2>{label}</h2><p>{esc(decl[key])}</p>"
    back_html = f'<div class="backmatter sans">{back}</div>' if back else ""
    footer_note = f"<div>{esc(jr['footer_note'])}</div>" if jr.get("footer_note") else ""
    jmeta = f"ISSN {esc(jr['issn'])}<br>Volume {esc(meta.get('volume'))}, Issue {esc(meta.get('issue'))}, {esc(meta.get('year'))}"
    if jr.get("website"):
        jmeta += f"<br>{esc(jr['website'])}"

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(meta.get('title'))}</title>
<style>@@CSS@@</style></head><body>
<div class="masthead"><div class="jname">{esc(jr['name'])}</div><div class="jmeta">{jmeta}{footer_note}</div></div>
<div class="type">{esc(meta.get('article_type', 'Original Article'))}</div>
<h1 class="title">{esc(meta.get('title'))}</h1>
<div class="authors">{", ".join(auth_html)}</div>
<div class="affils">{affil_html}</div>
<div class="frontbox">
  <div class="info">{corr_html}{dates_html}{doi_html}{lic_html}</div>
  <div class="abstract"><h2>Abstract</h2>{abstract_paras}<div class="keywords"><b>Keywords</b>&nbsp; {kw}</div></div>
</div>
<div class="body">{body_html}</div>
{back_html}
<div class="cite sans"><b>How to cite:</b> {cite_how}</div>
</body></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docx")
    ap.add_argument("meta")
    ap.add_argument("-o", "--output")
    ap.add_argument("--journal", default=str(HERE / "journal.yaml"))
    ap.add_argument("--keep-html", action="store_true", help="also save the intermediate HTML next to the PDF")
    a = ap.parse_args()

    if not shutil.which("pandoc"):
        sys.exit("pandoc not found. Install it from https://pandoc.org/installing.html")
    meta = yaml.safe_load(Path(a.meta).read_text(encoding="utf-8"))
    jr = yaml.safe_load(Path(a.journal).read_text(encoding="utf-8"))
    out = Path(a.output) if a.output else Path(a.docx).with_suffix(".pdf")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cmd = ["pandoc", str(a.docx), "-f", "docx", "-t", "html5", "--wrap=none", "--mathml",
               f"--extract-media={tmp}/media", "--lua-filter", str(HERE / "templates" / "filter.lua"),
               "-M", f"strip_leading={int(meta.get('strip_leading_blocks') or 0)}", "-o", str(tmp / "body.html")]
        subprocess.run(cmd, check=True)
        body = (tmp / "body.html").read_text(encoding="utf-8")
        body = body.replace(f'src="{tmp}/media', 'src="media').replace(str(tmp) + "/", "")

        css = (HERE / "templates" / "article.css").read_text(encoding="utf-8")
        authors = meta.get("authors", [])
        rl = f"{short_authors(authors)}" if authors else ""
        rr = jr.get("short_name") or jr["name"]
        fr = f"{jr['short_name']} · {meta.get('year')};{meta.get('volume')}({meta.get('issue')})" + (f" · doi:{meta['doi']}" if meta.get("doi") else "")
        pagestart = int(meta.get("pages_start") or 1) - 1
        css = (css.replace("__ACCENT__", jr.get("accent_color", "#0b4f6c")).replace("__PAGESTART__", str(pagestart))
                  .replace("__RUNHEAD_LEFT__", css_str(rl)).replace("__RUNHEAD_RIGHT__", css_str(rr)).replace("__FOOTER_RIGHT__", css_str(fr)))
        page = build_html(meta, jr, body).replace("@@CSS@@", css)
        (tmp / "article.html").write_text(page, encoding="utf-8")

        profile = tmp / "chrome-profile"
        subprocess.run([find_chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", f"--user-data-dir={profile}",
                        "--no-pdf-header-footer", "--allow-file-access-from-files",
                        f"--print-to-pdf={out.resolve()}", (tmp / "article.html").as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if a.keep_html:
            shutil.copytree(tmp, out.with_suffix(".html.d"), dirs_exist_ok=True, ignore=shutil.ignore_patterns("chrome-profile"))

    try:  # embed document properties
        from pypdf import PdfReader, PdfWriter
        r = PdfReader(str(out)); w = PdfWriter()
        for pg in r.pages:
            w.add_page(pg)
        w.add_metadata({"/Title": str(meta.get("title", "")),
                        "/Author": ", ".join(x["name"] for x in meta.get("authors", [])),
                        "/Subject": f"{jr['name']} {meta.get('volume')}({meta.get('issue')}), {meta.get('year')}" + (f" doi:{meta['doi']}" if meta.get("doi") else ""),
                        "/Keywords": ", ".join(meta.get("keywords", []))})
        with open(out, "wb") as f:
            w.write(f)
    except ImportError:
        print("(pypdf not installed - PDF properties not embedded)")
    print("Wrote", out)


if __name__ == "__main__":
    main()
