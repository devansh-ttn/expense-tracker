"""Spendly — FastAPI + async PostgreSQL expense tracker with session auth."""

from __future__ import annotations

import secrets
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import AsyncGenerator
from urllib.parse import quote

import asyncpg
from asyncpg.exceptions import UniqueViolationError
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware
from werkzeug.security import check_password_hash, generate_password_hash

from config.settings import Settings
from database.db import close_pool, create_pool, init_db, seed_db
from rendering import flash, render_page

EXPENSE_CATEGORIES = (
    "Bills",
    "Food",
    "Health",
    "Transport",
    "Entertainment",
    "Shopping",
    "Other",
)


def _expense_row(row: asyncpg.Record) -> dict:
    d = dict(row)
    d["amount"] = float(d["amount"])
    sa = d.get("spent_at")
    if hasattr(sa, "isoformat"):
        d["spent_at"] = sa.isoformat()
    return d


def _login_redirect(request: Request) -> RedirectResponse:
    nxt = quote(str(request.url.path), safe="/")
    return RedirectResponse(
        url=f"{request.url_for('login')}?next={nxt}",
        status_code=303,
    )


class CSRFMiddleware(BaseHTTPMiddleware):
    """Ensure CSRF token exists; validate token on mutating POST requests."""

    async def dispatch(self, request: Request, call_next):
        settings: Settings = request.app.state.settings
        session = request.session
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_urlsafe(32)

        if request.method == "POST" and not settings.skip_csrf:
            path = request.url.path
            if path.startswith("/static") or path == "/health":
                return await call_next(request)
            form = await request.form()
            token = form.get("csrf_token")
            if token != session.get("_csrf_token"):
                return PlainTextResponse(
                    "CSRF validation failed",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        return await call_next(request)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        pool = await create_pool(settings.database_url)
        app.state.pool = pool
        await init_db(pool)
        if not settings.testing:
            await seed_db(pool)
        yield
        await close_pool(pool)

    app = FastAPI(lifespan=lifespan, title="Spendly")
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        same_site="lax",
        https_only=False,
    )

    app.mount(
        "/static",
        StaticFiles(directory="static"),
        name="static",
    )

    async def db_connection(request: Request) -> AsyncGenerator[asyncpg.Connection, None]:
        pool: asyncpg.Pool = request.app.state.pool
        async with pool.acquire() as conn:
            yield conn

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/", name="landing")
    async def landing(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        if request.session.get("user_id"):
            return RedirectResponse(url=str(request.url_for("dashboard")), status_code=303)
        return await render_page(
            request,
            conn,
            "landing.html",
            expense_categories=EXPENSE_CATEGORIES,
        )

    @app.get("/terms", name="terms")
    async def terms(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        return await render_page(
            request,
            conn,
            "terms.html",
            expense_categories=EXPENSE_CATEGORIES,
        )

    @app.get("/privacy", name="privacy")
    async def privacy(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        return await render_page(
            request,
            conn,
            "privacy.html",
            expense_categories=EXPENSE_CATEGORIES,
        )

    @app.api_route("/register", methods=["GET", "POST"], name="register")
    async def register(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        if request.session.get("user_id"):
            return RedirectResponse(url=str(request.url_for("dashboard")), status_code=303)
        error: str | None = None
        if request.method == "POST":
            form = await request.form()
            name = (form.get("name") or "").strip()
            email = (form.get("email") or "").strip().lower()
            password = form.get("password") or ""
            if not name or not email or not password:
                error = "Please fill in all fields."
            elif len(str(password)) < 8:
                error = "Password must be at least 8 characters."
            else:
                try:
                    uid = await conn.fetchval(
                        """
                        INSERT INTO users (email, password_hash, name)
                        VALUES ($1, $2, $3)
                        RETURNING id
                        """,
                        email,
                        generate_password_hash(str(password), method="scrypt"),
                        name,
                    )
                except UniqueViolationError:
                    error = "An account with that email already exists."
                else:
                    request.session.clear()
                    request.session["user_id"] = int(uid)
                    request.session["_csrf_token"] = secrets.token_urlsafe(32)
                    return RedirectResponse(url=str(request.url_for("dashboard")), status_code=303)
        return await render_page(
            request,
            conn,
            "register.html",
            expense_categories=EXPENSE_CATEGORIES,
            error=error,
        )

    @app.api_route("/login", methods=["GET", "POST"], name="login")
    async def login(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        if request.session.get("user_id"):
            return RedirectResponse(url=str(request.url_for("dashboard")), status_code=303)
        error: str | None = None
        if request.method == "POST":
            form = await request.form()
            email = (form.get("email") or "").strip().lower()
            password = form.get("password") or ""
            row = await conn.fetchrow(
                "SELECT id, password_hash FROM users WHERE email = $1",
                email,
            )
            if row is None or not check_password_hash(row["password_hash"], str(password)):
                error = "Invalid email or password."
            else:
                request.session.clear()
                request.session["user_id"] = int(row["id"])
                request.session["_csrf_token"] = secrets.token_urlsafe(32)
                next_url = request.query_params.get("next") or str(request.url_for("dashboard"))
                if not next_url.startswith("/"):
                    next_url = str(request.url_for("dashboard"))
                return RedirectResponse(url=next_url, status_code=303)
        return await render_page(
            request,
            conn,
            "login.html",
            expense_categories=EXPENSE_CATEGORIES,
            error=error,
        )

    @app.post("/logout", name="logout")
    async def logout(request: Request):
        request.session.clear()
        return RedirectResponse(url=str(request.url_for("landing")), status_code=303)

    @app.get("/dashboard", name="dashboard")
    async def dashboard(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        if not request.session.get("user_id"):
            return _login_redirect(request)
        uid = int(request.session["user_id"])
        month = (request.query_params.get("month") or "").strip()
        year = (request.query_params.get("year") or "").strip()
        conditions = ["user_id = $1"]
        params: list[object] = [uid]
        idx = 2
        if year and month:
            conditions.append(f"to_char(spent_at, 'YYYY-MM') = ${idx}")
            params.append(f"{year}-{month.zfill(2)}")
            idx += 1
        elif year:
            try:
                y = int(year)
            except ValueError:
                y = None
            if y is not None:
                conditions.append(f"EXTRACT(YEAR FROM spent_at)::int = ${idx}")
                params.append(y)
                idx += 1
        where_sql = " AND ".join(conditions)
        rows = await conn.fetch(
            f"""
            SELECT id, amount, category, description, spent_at
            FROM expenses
            WHERE {where_sql}
            ORDER BY spent_at DESC, id DESC
            """,
            *params,
        )
        expenses = [_expense_row(r) for r in rows]
        total = sum(e["amount"] for e in expenses) if expenses else 0.0
        return await render_page(
            request,
            conn,
            "dashboard.html",
            expense_categories=EXPENSE_CATEGORIES,
            expenses=expenses,
            total=total,
            filter_month=month,
            filter_year=year,
        )

    @app.api_route("/profile", methods=["GET", "POST"], name="profile")
    async def profile(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        if not request.session.get("user_id"):
            return _login_redirect(request)
        uid = int(request.session["user_id"])
        if request.method == "POST":
            form = await request.form()
            name = (form.get("name") or "").strip()
            if not name:
                flash(request.session, "error", "Name is required.")
            else:
                await conn.execute("UPDATE users SET name = $1 WHERE id = $2", name, uid)
                flash(request.session, "success", "Profile updated.")
            return RedirectResponse(url=str(request.url_for("profile")), status_code=303)
        row = await conn.fetchrow(
            """
            SELECT id, email, name,
                   to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') AS created_at
            FROM users WHERE id = $1
            """,
            uid,
        )
        if not row:
            raise HTTPException(status_code=404)
        return await render_page(
            request,
            conn,
            "profile.html",
            expense_categories=EXPENSE_CATEGORIES,
            profile=dict(row),
        )

    @app.api_route("/expenses/add", methods=["GET", "POST"], name="add_expense")
    async def add_expense(request: Request, conn: asyncpg.Connection = Depends(db_connection)):
        if not request.session.get("user_id"):
            return _login_redirect(request)
        uid = int(request.session["user_id"])
        error: str | None = None
        if request.method == "POST":
            form = await request.form()
            amount_raw = (form.get("amount") or "").strip()
            category = (form.get("category") or "").strip()
            description = (form.get("description") or "").strip()
            spent_at = (form.get("spent_at") or "").strip()
            try:
                amount = float(amount_raw)
            except ValueError:
                amount = -1.0
            if amount <= 0:
                error = "Enter a valid positive amount."
            elif category not in EXPENSE_CATEGORIES:
                error = "Pick a valid category."
            elif not spent_at:
                error = "Date is required."
            else:
                try:
                    datetime.strptime(spent_at, "%Y-%m-%d")
                except ValueError:
                    error = "Date must be YYYY-MM-DD."
                else:
                    spent_d = datetime.strptime(spent_at, "%Y-%m-%d").date()
                    await conn.execute(
                        """
                        INSERT INTO expenses (user_id, amount, category, description, spent_at)
                        VALUES ($1, $2, $3, $4, $5)
                        """,
                        uid,
                        round(amount, 2),
                        category,
                        description,
                        spent_d,
                    )
                    flash(request.session, "success", "Expense added.")
                    return RedirectResponse(url=str(request.url_for("dashboard")), status_code=303)
        today = date.today().isoformat()
        return await render_page(
            request,
            conn,
            "expense_form.html",
            expense_categories=EXPENSE_CATEGORIES,
            expense=None,
            error=error,
            today=today,
        )

    @app.api_route("/expenses/{eid}/edit", methods=["GET", "POST"], name="edit_expense")
    async def edit_expense(request: Request, eid: int, conn: asyncpg.Connection = Depends(db_connection)):
        if not request.session.get("user_id"):
            return _login_redirect(request)
        uid = int(request.session["user_id"])
        row = await conn.fetchrow(
            """
            SELECT id, amount, category, description, spent_at
            FROM expenses WHERE id = $1 AND user_id = $2
            """,
            eid,
            uid,
        )
        if row is None:
            raise HTTPException(status_code=404)
        expense = _expense_row(row)
        error: str | None = None
        if request.method == "POST":
            form = await request.form()
            amount_raw = (form.get("amount") or "").strip()
            category = (form.get("category") or "").strip()
            description = (form.get("description") or "").strip()
            spent_at = (form.get("spent_at") or "").strip()
            try:
                amount = float(amount_raw)
            except ValueError:
                amount = -1.0
            if amount <= 0:
                error = "Enter a valid positive amount."
            elif category not in EXPENSE_CATEGORIES:
                error = "Pick a valid category."
            elif not spent_at:
                error = "Date is required."
            else:
                try:
                    datetime.strptime(spent_at, "%Y-%m-%d")
                except ValueError:
                    error = "Date must be YYYY-MM-DD."
                else:
                    spent_d = datetime.strptime(spent_at, "%Y-%m-%d").date()
                    await conn.execute(
                        """
                        UPDATE expenses
                        SET amount = $1, category = $2, description = $3, spent_at = $4
                        WHERE id = $5 AND user_id = $6
                        """,
                        round(amount, 2),
                        category,
                        description,
                        spent_d,
                        eid,
                        uid,
                    )
                    flash(request.session, "success", "Expense updated.")
                    return RedirectResponse(url=str(request.url_for("dashboard")), status_code=303)
        return await render_page(
            request,
            conn,
            "expense_form.html",
            expense_categories=EXPENSE_CATEGORIES,
            expense=expense,
            error=error,
            today=None,
        )

    @app.post("/expenses/{eid}/delete", name="delete_expense")
    async def delete_expense(request: Request, eid: int, conn: asyncpg.Connection = Depends(db_connection)):
        if not request.session.get("user_id"):
            return _login_redirect(request)
        uid = int(request.session["user_id"])
        row = await conn.fetchrow(
            "DELETE FROM expenses WHERE id = $1 AND user_id = $2 RETURNING id",
            eid,
            uid,
        )
        if row is None:
            raise HTTPException(status_code=404)
        flash(request.session, "success", "Expense deleted.")
        return RedirectResponse(url=str(request.url_for("dashboard")), status_code=303)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
