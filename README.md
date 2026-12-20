# Velora beta

React and Vite frontend, FastAPI backend, Firebase Google sign-in and MongoDB Atlas. The repository includes the Silueta ONNX model, fonts, gallery images and brand assets. Each account gets 30 lifetime image credits. Copywriting is free to users. Provider billing depends on your accounts.

## Run on an Intel Mac

Use Python 3.13, Node.js 22.12 or newer, npm and two Terminal windows in the project root. Stop any older Velora servers on ports 8001 and 3001 before starting another copy.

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

Open [Velora](http://localhost:3001/sign-in), sign in with Google and check the dashboard. The Vite proxy sends /api requests to port 8001. Stop each process with Control+C.

## Checks

Run npm run build from frontend. From backend with the virtual environment active, run python -m pytest tests/test_velora.py -k 'rejects or transparent_png or prompt_ or fit_text or contrast_ratio or copy_guard or local_copy_languages'. Authenticated integration tests require two separate test accounts and a disposable database. Never run generation tests against production accounts.

## Scope

This source snapshot excludes database contents, credentials, installed packages and the original Git history. The gallery uses illustrative samples. Paid membership and payment processing are not implemented. Publishing to GitHub does not deploy the app.
