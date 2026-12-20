#!/usr/bin/env python3
"""Reserve a DOI and deposit a final article PDF on Zenodo.

Typical workflow (one article):
    export ZENODO_TOKEN=xxxxxxxx           # Zenodo > Account > Applications > Personal access tokens
                                           # (scopes: deposit:write, deposit:actions)
    python zenodo_deposit.py reserve 2026-001.yaml            # creates a draft, writes `doi:` into the yaml
    python make_pdf.py manuscript.docx 2026-001.yaml -o 2026-001.pdf   # PDF now prints the DOI
    python zenodo_deposit.py upload 2026-001.yaml 2026-001.pdf          # uploads + fills metadata (still a draft)
    python zenodo_deposit.py upload 2026-001.yaml 2026-001.pdf --publish # ...and publishes (irreversible)

Add --sandbox to practise on https://sandbox.zenodo.org (separate account + token; DOIs are not real).
After publishing, the PDF file and DOI cannot be changed; corrections need a new version.
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

import requests
import yaml

HERE = Path(__file__).resolve().parent


def base_url(sandbox):
    return os.environ.get("ZENODO_API_URL") or ("https://sandbox.zenodo.org" if sandbox else "https://zenodo.org")


def token():
    t = os.environ.get("ZENODO_TOKEN")
    if not t:
        sys.exit("Set the ZENODO_TOKEN environment variable first (see the top of this script).")
    return t


def check(r, what):
    if r.status_code >= 400:
        try:
            detail = json.dumps(r.json(), indent=2)
        except Exception:
            detail = r.text[:500]
        sys.exit(f"Zenodo error while {what}: HTTP {r.status_code}\n{detail}")
    return r


def to_family_given(name):
    name = name.strip()
    if "," in name:
        return name
    parts = name.split()
    return f"{parts[-1]}, {' '.join(parts[:-1])}" if len(parts) > 1 else name


def read_meta(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def write_doi(path, doi):
    text = Path(path).read_text(encoding="utf-8")
    line = f'doi: "{doi}"'
    if re.search(r"^doi:.*$", text, flags=re.M):
        text = re.sub(r"^doi:.*$", line, text, flags=re.M)
    else:
        text += "\n" + line + "\n"
    Path(path).write_text(text, encoding="utf-8")


def build_metadata(meta, jr, include_issn=True):
    affils = meta.get("affiliations", [])
    creators = []
    for a in meta["authors"]:
        c = {"name": to_family_given(a["name"])}
        idx = a.get("affiliation")
        if idx and 1 <= int(idx) <= len(affils):
            c["affiliation"] = affils[int(idx) - 1]
        if a.get("orcid"):
            c["orcid"] = a["orcid"]
        creators.append(c)
    pub = meta.get("published")
    pub = pub.isoformat() if isinstance(pub, date) else (str(pub) if pub else date.today().isoformat())
    abstract = "".join(f"<p>{p.strip()}</p>" for p in re.split(r"\n\s*\n", str(meta["abstract"]).strip()) if p.strip())
    md = {
        "upload_type": "publication",
        "publication_type": "article",
        "title": meta["title"],
        "creators": creators,
        "description": abstract,
        "publication_date": pub,
        "access_right": "open",
        "license": meta.get("license", "cc-by-4.0"),
        "keywords": meta.get("keywords", []),
        "journal_title": jr["name"],
        "journal_volume": str(meta.get("volume", "")),
        "journal_issue": str(meta.get("issue", "")),
        "language": "eng",
        "notes": f"{jr['name']}, ISSN {jr['issn']}. Received {meta.get('received', '')}; accepted {meta.get('accepted', '')}.",
        "prereserve_doi": True,
    }
    if meta.get("pages"):
        md["journal_pages"] = str(meta["pages"])
    if jr.get("zenodo_community"):
        md["communities"] = [{"identifier": jr["zenodo_community"]}]
    if include_issn:
        md["related_identifiers"] = [{"identifier": jr["issn"], "relation": "isPartOf", "scheme": "issn"}]
    return md


def cmd_reserve(a):
    meta, jr = read_meta(a.meta), read_meta(a.journal)
    api = base_url(a.sandbox) + "/api/deposit/depositions"
    h = {"Authorization": f"Bearer {token()}"}
    r = check(requests.post(api, headers=h, json={}), "creating the draft")
    dep = r.json()
    md = build_metadata(meta, jr)
    r = requests.put(f"{api}/{dep['id']}", headers=h, json={"metadata": md})
    if r.status_code == 400 and "related_identifiers" in r.text:
        print("Zenodo rejected the ISSN link; retrying without it.")
        r = requests.put(f"{api}/{dep['id']}", headers=h, json={"metadata": build_metadata(meta, jr, include_issn=False)})
    dep = check(r, "saving metadata").json()
    doi = dep["metadata"]["prereserve_doi"]["doi"]
    write_doi(a.meta, doi)
    Path(a.meta).with_suffix(".zenodo.json").write_text(json.dumps({"id": dep["id"], "doi": doi, "sandbox": a.sandbox}, indent=2))
    print(f"Draft deposition {dep['id']} created. Reserved DOI: {doi}\nWritten to {a.meta}. Now run make_pdf.py so the PDF carries the DOI.")


def cmd_upload(a):
    meta, jr = read_meta(a.meta), read_meta(a.journal)
    side = Path(a.meta).with_suffix(".zenodo.json")
    if not side.exists():
        sys.exit("No reserved draft found. Run `reserve` first.")
    info = json.loads(side.read_text())
    api = base_url(a.sandbox) + "/api/deposit/depositions"
    h = {"Authorization": f"Bearer {token()}"}
    dep = check(requests.get(f"{api}/{info['id']}", headers=h), "reading the draft").json()
    if dep.get("submitted"):
        sys.exit("This deposition is already published; it cannot be changed. Create a new version on Zenodo if needed.")
    if meta.get("doi") and meta["doi"] != info["doi"]:
        sys.exit(f"DOI in yaml ({meta['doi']}) differs from the reserved DOI ({info['doi']}).")
    # replace existing files, then upload
    for f in dep.get("files", []):
        check(requests.delete(f"{api}/{info['id']}/files/{f['id']}", headers=h), "removing an old file")
    pdf = Path(a.pdf)
    with open(pdf, "rb") as fp:
        check(requests.put(f"{dep['links']['bucket']}/{pdf.name}", data=fp, headers=h), "uploading the PDF")
    try:
        from pypdf import PdfReader
        n = len(PdfReader(str(pdf)).pages)
        start = int(meta.get("pages_start") or 1)
        meta["pages"] = f"{start}-{start + n - 1}"
    except ImportError:
        pass
    md = build_metadata(meta, jr)
    r = requests.put(f"{api}/{info['id']}", headers=h, json={"metadata": md})
    if r.status_code == 400 and "related_identifiers" in r.text:
        r = requests.put(f"{api}/{info['id']}", headers=h, json={"metadata": build_metadata(meta, jr, include_issn=False)})
    check(r, "saving metadata")
    if a.publish:
        r = check(requests.post(f"{api}/{info['id']}/actions/publish", headers=h), "publishing").json()
        print(f"PUBLISHED. DOI: https://doi.org/{r['doi']}\nRecord: {r['links']['record_html']}")
    else:
        print(f"Uploaded {pdf.name} to draft {info['id']}. Review it at {dep['links']['html']}\nRe-run with --publish to make it public (cannot be undone).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sandbox", action="store_true", help="use sandbox.zenodo.org")
    ap.add_argument("--journal", default=str(HERE / "journal.yaml"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reserve"); r.add_argument("meta"); r.set_defaults(fn=cmd_reserve)
    u = sub.add_parser("upload"); u.add_argument("meta"); u.add_argument("pdf"); u.add_argument("--publish", action="store_true"); u.set_defaults(fn=cmd_upload)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
