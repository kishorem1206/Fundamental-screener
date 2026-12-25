"""The Background jobs page: what each job does, how far a running one is, and what earlier runs did (admin only; reads only)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import admin_user
from app.jobs import catalogue, status

router = APIRouter(prefix="/api/admin/jobs", dependencies=[Depends(admin_user)])


@router.get("")
def page():
    return status.page()


@router.get("/running")
def running():
    """For the pop-ups on every page: small, asked for every few seconds."""
    return status.running()


@router.get("/{job}/runs")
def runs(job: str, before: int | None = None, limit: int = Query(15, ge=1, le=50)):
    if job not in catalogue.JOBS:
        raise HTTPException(404, "No such job")
    return status.history(job, limit, before)
