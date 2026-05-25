"""Jinja2 rendering helpers (Flask-compatible url_for + flash pattern)."""

from __future__ import annotations

from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

import asyncpg

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def url_for_factory(request: Request):
    """Build Flask-style url_for(name, filename=...) / url_for(name, eid=...)."""

    def url_for(name: str, filename: str | None = None, eid: int | None = None, **path_params):
        if name == "static" and filename is not None:
            return str(request.url_for("static", path=filename))
        params = dict(path_params)
        if eid is not None:
            params["eid"] = eid
        return str(request.url_for(name, **params))

    return url_for


def flash(session: dict, category: str, message: str) -> None:
    session.setdefault("_flashes", []).append((category, message))


def pop_flashes(session: dict) -> list[tuple[str, str]]:
    raw = session.pop("_flashes", None)
    if not raw:
        return []
    return list(raw)


async def fetch_current_user(conn: asyncpg.Connection, user_id: int | None) -> dict | None:
    if user_id is None:
        return None
    row = await conn.fetchrow(
        "SELECT id, email, name FROM users WHERE id = $1",
        user_id,
    )
    return dict(row) if row else None


async def render_page(
    request: Request,
    conn: asyncpg.Connection,
    template_name: str,
    *,
    expense_categories: tuple[str, ...],
    **kwargs,
) -> object:
    session = request.session
    flashes = pop_flashes(session)
    current_user = await fetch_current_user(conn, session.get("user_id"))
    url_for = url_for_factory(request)
    ctx = {
        "request": request,
        "flashes": flashes,
        "url_for": url_for,
        "csrf_token": session.get("_csrf_token", ""),
        "expense_categories": expense_categories,
        "current_user": current_user,
        **kwargs,
    }
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=ctx,
    )
