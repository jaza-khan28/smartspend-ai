# SmartSpend AI — deployment guide (single-file build)

This folder is a **ready-to-deploy static site**: one file, `index.html`, with zero dependencies
(no CDN, no build step, no server-side code). Any static host works.

```
deploy/
├── index.html     ← the whole app (177 KB)
├── _headers       ← security + cache headers (Netlify / Cloudflare Pages)
├── netlify.toml   ← "no build, publish this folder"
├── vercel.json    ← headers for Vercel
└── README.md      ← this file
```

Because the app uses a **hash router** (`#/dashboard`, `#/expenses`, …), you never need rewrite
rules or a 404 fallback — refreshing any page just reloads `index.html`.

---

## Option 1 — Netlify Drop (fastest, ~30 seconds, free)

1. Go to **https://app.netlify.com/drop**
2. Drag the whole `deploy` folder into the page.
3. You instantly get a URL like `https://smartspend-ai-xyz123.netlify.app`.
4. Optional: *Site settings → Change site name* → `smartspend-ai` for a cleaner link.

CLI alternative:

```bash
npm i -g netlify-cli
cd deploy && netlify deploy --prod --dir .
```

---

## Option 2 — Vercel (free, custom domains)

```bash
npm i -g vercel
cd deploy
vercel --prod          # framework: "Other", root: "./", build command: none, output: "."
```

Or on the dashboard: **Add New → Project → upload** the folder (no framework preset).

---

## Option 3 — GitHub Pages (free, versioned, good for a project submission)

```bash
cd deploy
git init && git add . && git commit -m "SmartSpend AI standalone build"
git branch -M main
git remote add origin https://github.com/<your-username>/smartspend-ai.git
git push -u origin main
```

Then in the repo: **Settings → Pages → Source: Deploy from a branch → Branch: `main` / `(root)` → Save**.
After ~1 minute the app is live at `https://<your-username>.github.io/smartspend-ai/`.

---

## Option 4 — Cloudflare Pages (free, very fast CDN)

Dashboard → **Workers & Pages → Create → Pages → Upload assets** → drag the `deploy` folder →
Deploy. URL: `https://smartspend-ai.pages.dev`.

CLI: `npx wrangler pages deploy deploy --project-name smartspend-ai`

---

## Option 5 — College/shared hosting, cPanel or any FTP space

1. Open **File Manager** (or connect with FileZilla).
2. Upload `index.html` into `public_html/` (or `www/`).
3. Open `https://yourdomain.com/` — done. Nothing to configure.

---

## Option 6 — Your own VPS (nginx)

```bash
scp deploy/index.html user@your-server:/var/www/smartspend/index.html
```

`/etc/nginx/sites-available/smartspend`:

```nginx
server {
    listen 80;
    server_name smartspend.example.com;
    root /var/www/smartspend;
    index index.html;
    location / { try_files $uri $uri/ /index.html; }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/smartspend /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
# HTTPS: sudo certbot --nginx -d smartspend.example.com
```

---

## Option 7 — Local / LAN demo (no internet, for the viva)

```bash
cd deploy
python3 -m http.server 8080          # → http://localhost:8080
# share on the same Wi-Fi: http://<your-laptop-ip>:8080
```

Or simply **double-click `index.html`** — it runs from `file://` with no server at all.
The same file also works if you email it to yourself and open it on your phone.

---

## What to expect once deployed

| | |
|---|---|
| **First visit** | A **sign-in / sign-up screen**. Create an account (name, email and/or mobile, password) and confirm the 6-digit one-time code; the app then seeds a demo profile (₹22,000 budget · ₹4,000 target) + 135 sample expenses over 3 months. |
| **Accounts** | Passwords are hashed with PBKDF2-SHA-256 (150k rounds + salt). Each account keeps its own expenses in `smartspend-ai-v1:u:<id>`; accounts and sessions live in `smartspend-auth-v1`. Sign out wipes the in-memory copy. |
| **One-time code** | Generated, hashed, expiring (5 min) and attempt-limited (5) on the device. **It is displayed in a "demo delivery" panel instead of being sent**, because a static file has no server or SMS/email gateway key. Wiring real delivery = two backend endpoints (see `smartspend/README.md` §11). |
| **Persistence** | `localStorage`. Accounts, sessions and data survive refreshes and browser restarts **on that device/browser**. |
| **Not synced** | There is no backend, so nothing is uploaded and nothing is shared between devices or visitors. |
| **Reset** | *Profile / Settings → Clear all expenses* (keeps account + budget) or *Load demo data*; *Delete account* removes the account and its data. |
| **HTTPS** | All hosts above give you HTTPS automatically; no mixed-content or CORS concerns because the file makes zero network requests. |

> ⚠️ Because storage is per-browser: if a reviewer opens your link on a different laptop or in
> incognito, they will see the seeded demo data, not your records. That is expected for a
> front-end-only build. In incognito / sandboxed iframes the app detects blocked `localStorage`,
> falls back to in-memory state and shows a one-time warning toast.

---

## Appendix — if you need *shared* data (real SQLite backend)

Deploy the server build (`smartspend-ai.zip`, FastAPI + SQLite + React bundle already compiled)
instead of this file:

* **Render** (free tier):
  * Build command: `pip install -r backend/requirements.txt`
  * Start command: `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  * Add a **Disk** mounted at `/var/data` and set `SMARTSPEND_DB=/var/data/smartspend.db`,
    otherwise the free instance's filesystem is ephemeral and data resets on redeploy.
* **Railway / Fly.io / PythonAnywhere**: same start command; PythonAnywhere needs the WSGI/ASGI
  entry `app.main:app` with `backend/` on the path.
* No Node is required — `backend/static/` already contains the compiled frontend, so the single
  FastAPI process serves both the API and the UI at `/` (docs at `/docs`).
