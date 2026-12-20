#!/usr/bin/env python3
"""Add a published article to the website (content/journal.json) and copy its PDF into assets/journal/<year>/.

Usage (run from anywhere):
    python add_to_site.py 2026-001.yaml 2026-001.pdf [--site ..]
Then commit and push the website folder to GitHub.
"""
import argparse, json, re, shutil
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def iso(v):
    return v.isoformat() if isinstance(v, date) else (str(v) if v else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("meta"); ap.add_argument("pdf")
    ap.add_argument("--site", default=str(HERE.parent), help="website folder (default: parent of journal-tools)")
    a = ap.parse_args()
    site = Path(a.site)
    meta = yaml.safe_load(Path(a.meta).read_text(encoding="utf-8"))
    jpath = site / "content" / "journal.json"
    data = json.loads(jpath.read_text(encoding="utf-8"))

    year = int(meta["year"]); aid = str(meta["id"])
    dest_dir = site / "assets" / "journal" / str(year)
    dest_dir.mkdir(parents=True, exist_ok=True)
    fname = re.sub(r"[^A-Za-z0-9._-]", "-", aid) + ".pdf"
    shutil.copyfile(a.pdf, dest_dir / fname)

    pages = ""
    try:
        from pypdf import PdfReader
        n = len(PdfReader(a.pdf).pages); s = int(meta.get("pages_start") or 1)
        pages = f"{s}-{s + n - 1}"
    except ImportError:
        pass

    article = {
        "id": aid, "title": meta["title"], "type": meta.get("article_type", "Original Article"),
        "authors": [x["name"] for x in meta["authors"]], "abstract": " ".join(str(meta["abstract"]).split()),
        "keywords": meta.get("keywords", []), "pages": pages, "pages_start": int(meta.get("pages_start") or 1),
        "doi": str(meta.get("doi") or ""), "pdf": f"assets/journal/{year}/{fname}",
        "received": iso(meta.get("received")), "accepted": iso(meta.get("accepted")), "published": iso(meta.get("published")),
    }
    issue = next((i for i in data["issues"] if i["year"] == year), None)
    if not issue:
        issue = {"year": year, "volume": meta["volume"], "issue": meta["issue"], "articles": []}
        data["issues"].append(issue)
    issue["articles"] = [x for x in issue["articles"] if x["id"] != aid] + [article]
    issue["articles"].sort(key=lambda x: x["pages_start"])
    data["issues"].sort(key=lambda i: i["year"], reverse=True)
    jpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Added '{meta['title']}' to Volume {issue['volume']}, Issue {issue['issue']} ({year}). Now commit and push the site.")


if __name__ == "__main__":
    main()
