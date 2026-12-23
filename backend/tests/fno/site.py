"""The F&O API as the tests ask it: at /api, with its data in `root/data`, without the main app and its sign-in."""
from fastapi import FastAPI

from app.fno.web import app as fno


def create_app(root, service) -> FastAPI:
    whole = FastAPI()
    whole.mount("/api", fno.create_app(root / "data", service))
    return whole
