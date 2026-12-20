"""Verify Firebase ID tokens against a single configured project."""
import os
import firebase_admin
from google.auth.credentials import AnonymousCredentials
from firebase_admin import auth
from fastapi import APIRouter, HTTPException, Request

router = APIRouter()
project = os.getenv("FIREBASE_PROJECT_ID")
config = {
    "projectId": project,
    "apiKey": os.getenv("FIREBASE_API_KEY"),
    "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN") or (f"{project}.firebaseapp.com" if project else None),
    "appId": os.getenv("FIREBASE_APP_ID"),
}
app = firebase_admin.initialize_app(AnonymousCredentials(), options={"projectId": project}) if project else None


@router.get("/firebase/config")
def public_config():
    return config if all(config.values()) else {}


def require_user(request: Request) -> dict:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Sign in to continue")
    if not app or os.getenv("FIREBASE_AUTH_EMULATOR_HOST"):
        raise HTTPException(503, "Firebase authentication unavailable")
    try:
        claims = auth.verify_id_token(token, app=app)
    except auth.CertificateFetchError:
        raise HTTPException(503, "Could not verify sign-in")
    except (ValueError, auth.InvalidIdTokenError):
        raise HTTPException(401, "Invalid or expired sign-in")
    if not claims.get("email_verified") or not claims.get("email"):
        raise HTTPException(403, "A verified email is required")
    return {"user_id": f"firebase:{project}:{claims['uid']}", "email": claims["email"].lower(),
            "name": claims.get("name") or claims["email"].split("@")[0]}
