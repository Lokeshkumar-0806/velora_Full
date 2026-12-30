# Piqpromo beta

React and Vite frontend, FastAPI backend, Firebase Google sign-in and MongoDB Atlas. The repository includes the Silueta ONNX model, fonts, gallery images and brand assets. Each account gets 30 lifetime image credits. Copywriting is free to users. Provider billing depends on your accounts.

## Run on an Intel Mac

Use Python 3.13, Node.js 22.12 or newer, npm and two Terminal windows in the project root. Stop any older Piqpromo servers on ports 8001 and 3001 before starting another copy.

### 1. Set up the backend

```sh
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements-mac-intel.txt
cp -n .env.example .env
chmod 600 .env
python -c 'import secrets; print(secrets.token_hex(32))'
open -e .env
```

If your Python 3.13 command is python3, use that instead. The Intel lock file records the tested environment. The separate requirements.txt targets the original server environment.

On this Mac you can reuse the original backend/.env privately instead of filling in a blank template. Keep the existing FILE_SIGNING_SECRET for compatibility. For a new setup use the generated random value above. Never commit .env or paste secrets into GitHub.

- Set MONGO_URL to your Atlas driver URI. Allow your IP in Atlas and give the database user read/write access. Set DB_NAME to velora for the existing database or a separate database for testing.
- Enable Google in Firebase Authentication and authorize localhost. Copy the web app's apiKey, projectId, authDomain and appId into the four corresponding FIREBASE fields. Use your verified Google email for ADMIN_EMAIL.
- Leave Groq and Cloudflare fields blank for local processing. For optional AI, set the key, account ID and token privately. Daily limits count requests and do not enforce a spending limit.

### 2. Start the API in the same terminal

```sh
python -m uvicorn server:app --host 127.0.0.1 --port 8001
```

Check [API status](http://127.0.0.1:8001/api/). Restart the API after editing .env.

### 3. Start the frontend in the second terminal

```sh
cd frontend
npm ci
DISABLE_VISUAL_EDITS=true DISABLE_EMERGENT_OVERLAY=true npm run dev -- --host 127.0.0.1 --port 3001 --strictPort
```

Open [Piqpromo](http://localhost:3001/sign-in), sign in with Google and check the dashboard. The Vite proxy sends /api requests to port 8001. Stop each process with Control+C.

## Checks

Run npm run build from frontend. From backend with the virtual environment active, run python -m pytest tests/test_velora.py -k 'rejects or transparent_png or prompt_ or fit_text or contrast_ratio or copy_guard or local_copy_languages'. Authenticated integration tests require two separate test accounts and a disposable database. Never run generation tests against production accounts.

## Scope

This source snapshot excludes database contents, credentials, installed packages and the original Git history. The gallery uses illustrative samples. Paid membership and payment processing are not implemented. Publishing to GitHub does not deploy the app.

## Render beta deployment

1. Create a Render static site from main with root `frontend`, Node 22.22.0, build command `npm ci --no-audit --no-fund && npm run build` and publish directory `dist`. Add a rewrite from `/*` to `/index.html`.
2. Follow the backend steps below using the Render static site origin for CORS and its hostname for Firebase. Use a separate beta database. Keep credentials in the web service environment.
3. Set `VITE_API_ORIGIN` on the static site to the backend HTTPS origin without a trailing slash or path. Rebuild the site. Verify `/api/health` returns HTTP 200 before testing login and uploads.

## Free personal test deployment

Use a personal, non-commercial project on Vercel Hobby. Check your MongoDB and Firebase plans separately. The Render Blueprint leaves external AI keys unset to avoid paid inference. Use fresh credentials and a dedicated beta database. Never commit secrets.

1. Import this GitHub repo in Vercel. Select **frontend** as the root directory and Vite as the framework. The included vercel.json handles browser refreshes. Copy the stable production HTTPS origin.
2. In the Firebase console, enable Google sign-in and add only the Vercel hostname under Authentication → Settings → Authorized domains.
3. In Render, select **New → Blueprint** and this repository on main. Confirm the web service plan is **Free**. Enter CORS_ORIGINS as the exact Vercel origin with https:// and no path. Set ADMIN_EMAIL to the verified admin address, set the four Firebase web configuration fields, and use a fresh MONGO_URL with read/write access to velora_beta. Render creates its own file-signing secret.
4. Allow the Render service's outbound IP ranges in Atlas Network Access. Check the service URL at /api/health for a successful database ping.
5. Set VITE_API_ORIGIN in the Vercel project's Production environment to the actual Render HTTPS origin without /api. Redeploy the frontend. Never put a secret in a VITE_ variable.
6. Check Google login, dashboard, transparent PNG upload and Quick Studio. Use the production hostname when testing. Generated files are served by Render. After inactivity allow time for a cold start.

The free backend uses one worker and the bundled Silueta network. It downsizes large inputs to a maximum side of 1600 px. Start with a single square render and monitor memory before allowing concurrent jobs. If the service runs out of free capacity, pause testing instead of enabling paid resources.
