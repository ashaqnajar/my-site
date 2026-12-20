(() => {
  const view = document.body.dataset.journalView;
  if (!view) return;

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const doiUrl = (doi) => `https://doi.org/${doi}`;
  const fmtDate = (s) => {
    const d = Date.parse(`${s}T00:00:00Z`);
    return Number.isNaN(d) ? s : new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  };

  const renderArticle = (a, issue) => {
    const card = el("article", "journal-article");
    card.appendChild(el("p", "journal-article-type", a.type || "Article"));
    card.appendChild(el("h3", "journal-article-title", a.title));
    card.appendChild(el("p", "journal-article-authors", (a.authors || []).join(", ")));
    const meta = el("p", "journal-article-meta");
    meta.textContent = `Vol. ${issue.volume}, No. ${issue.issue} (${issue.year})` + (a.pages ? ` · pp. ${a.pages}` : "") + (a.published ? ` · Published ${fmtDate(a.published)}` : "");
    card.appendChild(meta);
    const actions = el("p", "journal-article-actions");
    if (a.pdf) {
      const pdf = el("a", "journal-btn", "PDF");
      pdf.href = window.resolveSiteUrl(a.pdf);
      pdf.target = "_blank"; pdf.rel = "noopener";
      actions.appendChild(pdf);
    }
    if (a.doi) {
      const d = el("a", "journal-doi", doiUrl(a.doi));
      d.href = doiUrl(a.doi); d.target = "_blank"; d.rel = "noopener noreferrer";
      actions.appendChild(d);
    }
    card.appendChild(actions);
    if (a.abstract) {
      const details = el("details", "journal-abstract");
      details.appendChild(el("summary", "", "Abstract"));
      details.appendChild(el("p", "", a.abstract));
      if ((a.keywords || []).length) details.appendChild(el("p", "journal-keywords", `Keywords: ${a.keywords.join(", ")}`));
      card.appendChild(details);
    }
    card.dataset.search = [a.title, (a.authors || []).join(" "), (a.keywords || []).join(" ")].join(" ").toLowerCase();
    return card;
  };

  const renderIssue = (issue) => {
    const sec = el("section", "journal-issue");
    sec.appendChild(el("h2", "", `Volume ${issue.volume}, Issue ${issue.issue} · ${issue.year}`));
    (issue.articles || []).forEach((a) => sec.appendChild(renderArticle(a, issue)));
    return sec;
  };

  fetch(window.resolveSiteUrl("content/journal.json"), { cache: "no-store" })
    .then((r) => { if (!r.ok) throw new Error("fetch"); return r.json(); })
    .then((j) => {
      const set = (id, fn) => { const n = document.getElementById(id); if (n) fn(n); };
      set("jName", (n) => { n.textContent = j.name; });
      set("jIssn", (n) => { n.textContent = `ISSN ${j.issn} · ${j.frequency}`; });
      set("jAbout", (n) => { n.innerHTML = j.about_html; });
      set("jScope", (n) => { (j.scope || []).forEach((s) => n.appendChild(el("li", "", s))); });
      set("jEditor", (n) => { n.textContent = `${j.editor_in_chief}, ${j.editor_affiliation}.`; });
      set("jSubmitHow", (n) => { n.textContent = j.submission_form_url ? "using the submission form" : `by email to ${j.submission_email}`; });
      set("jSubmitCta", (n) => {
        const a = el("a", "journal-btn", j.submission_form_url ? "Open submission form" : "Email your submission");
        a.href = j.submission_form_url || `mailto:${j.submission_email}?subject=${encodeURIComponent("Manuscript submission: " + j.short_name)}`;
        n.appendChild(a);
      });

      const issues = j.issues || [];
      set("jLatest", (n) => {
        if (!issues.length) { n.appendChild(el("p", "", "The first issue has not been published yet. Submissions are open.")); return; }
        n.appendChild(renderIssue(issues[0]));
        const more = el("p", "");
        const a = el("a", "", "Browse all issues"); a.href = "journal-archive.html";
        more.appendChild(a); n.appendChild(more);
      });
      set("jArchive", (n) => {
        if (!issues.length) { n.appendChild(el("p", "journal-card", "No issues have been published yet.")); return; }
        issues.forEach((i) => n.appendChild(renderIssue(i)));
        const search = document.getElementById("jSearch");
        if (search) search.addEventListener("input", () => {
          const q = search.value.trim().toLowerCase();
          n.querySelectorAll(".journal-article").forEach((c) => { c.hidden = q && !c.dataset.search.includes(q); });
        });
      });
    })
    .catch(() => {
      const t = document.getElementById("jLatest") || document.getElementById("jArchive");
      if (t) t.textContent = "Unable to load journal content right now.";
    });
})();
