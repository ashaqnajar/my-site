# Ashaq Hussain Najar – Academic Website

Personal academic website, built on the plain HTML/CSS/JS
[academic-website-template](https://github.com/mraoaakash/academic-website-template) (MIT). No build step.

## Edit content
All content lives in `content/`: `site.json` (bio, contact, links), `publications.json`, `projects.json` (research themes),
`news.json`, `cv.json`. Replace `assets/images/profile-placeholder.svg` with your photo (update `profile_image` in `site.json`).

## Preview locally
```bash
python3 -m http.server 8000   # then open http://localhost:8000
```

## Publish on GitHub Pages
1. Create a repo (for a personal site name it `<username>.github.io`) and push these files to `main`.
2. Settings → Pages → Deploy from a branch → `main` / `(root)`.
