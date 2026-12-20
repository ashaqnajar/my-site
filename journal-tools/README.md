# Journal tools

Editor-side tools for the *Journal of Kashmir for Tourism and Catering Technology*. They run on **your computer**, not on GitHub.
The website only displays what you publish (issues, PDFs, DOIs).

## One-time setup
1. Install Python 3.8+, [pandoc](https://pandoc.org/installing.html) and Google Chrome (or Chromium / Edge).
2. `pip install -r journal-tools/requirements.txt`
3. Create a Zenodo account, then **Account → Applications → Personal access tokens** and make a token with scopes `deposit:write` and `deposit:actions`.
   Practise first on <https://sandbox.zenodo.org> (separate account and token; add `--sandbox` to commands).
4. Edit `journal.yaml` (website URL, colour, optional Zenodo community) and the text in `content/journal.json`.

## Editorial workflow (per paper)
1. **Receive** the submission by email; log it in `manuscript-tracker.csv` (open in Excel/Sheets) and give it an ID such as `2026-001`.
2. **Screen** (scope, similarity check) and **send to two reviewers** with the anonymised manuscript; record invitations and decisions in the tracker.
3. **Decision** to the author by email; repeat for revisions. Keep all correspondence.
4. **Accepted** → copy `templates/meta-template.yaml` to `2026-001.yaml` and fill it in (title, authors, abstract, keywords, dates, volume/issue, first page number).
5. **Reserve the DOI** (so it can be printed on the PDF):
   `python zenodo_deposit.py reserve 2026-001.yaml`
6. **Make the PDF** from the final accepted Word file:
   `python make_pdf.py manuscript.docx 2026-001.yaml -o 2026-001.pdf`
   Open it and check it. If the Word file starts with a title page/abstract that is repeated, set `strip_leading_blocks` in the yaml.
   Send the PDF proof to the author for approval.
7. **Upload to Zenodo** (draft first, then publish when you are happy):
   `python zenodo_deposit.py upload 2026-001.yaml 2026-001.pdf`
   `python zenodo_deposit.py upload 2026-001.yaml 2026-001.pdf --publish`
8. **Add to the website**, then commit and push:
   `python add_to_site.py 2026-001.yaml 2026-001.pdf`

Once an issue's papers are all added, the year's issue appears automatically on the *Issues* page.

## Notes
- Publishing on Zenodo is permanent: the PDF and DOI cannot be edited afterwards (only a new version can be created).
- Zenodo issues DataCite DOIs under prefix 10.5281. These resolve and are citable, but they are not Crossref DOIs.
- `examples/` holds a fake sample manuscript used to test the layout. Do not publish it.
- Never put your Zenodo token in a file inside this repository.
