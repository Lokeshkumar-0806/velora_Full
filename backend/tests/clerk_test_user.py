"""Creates (idempotently) a Clerk dev test user and prints a short-lived session JWT. Dev instance only."""
import os, sys, requests
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
SK = os.environ["CLERK_SECRET_KEY"]
assert SK.startswith("sk_test_"), "test users only on the dev instance"
H = {"Authorization": f"Bearer {SK}", "User-Agent": "velora-tests"}
email = sys.argv[1] if len(sys.argv) > 1 else "velora.tester+clerk_test@example.com"
pw = "VeloraTest!2026x"
r = requests.get("https://api.clerk.com/v1/users", params={"email_address": email}, headers=H, timeout=15).json()
uid = r[0]["id"] if r else requests.post("https://api.clerk.com/v1/users", json={"email_address": [email], "password": pw, "first_name": "Test", "skip_password_checks": True}, headers=H, timeout=15).json()["id"]
s = requests.post("https://api.clerk.com/v1/sessions", json={"user_id": uid}, headers=H, timeout=15).json()
t = requests.post(f"https://api.clerk.com/v1/sessions/{s['id']}/tokens", json={"expires_in_seconds": 3600}, headers=H, timeout=15).json()
print(t["jwt"])
