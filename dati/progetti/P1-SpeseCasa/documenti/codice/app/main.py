"""Applicazione web SpeseCasa: pagine, moduli e file scaricabili."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from functools import partial
from typing import Any
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import config, exports, forms, i18n, security, service
from .db import get_session_factory, init_db
from .models import Category
from .security import AuthProblem
from .settings_file import watcher


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="SpeseCasa",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=config.APP_DIR / "static"), name="static")

templates = Jinja2Templates(directory=str(config.APP_DIR / "templates"))
templates.env.autoescape = True

#: Messaggi di conferma ammessi dopo un salvataggio (elenco chiuso).
NOTICES = frozenset({"expense_saved", "expense_deleted", "refund_saved"})

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; "
    "frame-ancestors 'none'; object-src 'none'"
)


def get_session() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    """Assegna il gettone anti-CSRF e applica le intestazioni di sicurezza."""
    cookie_token = request.cookies.get(security.CSRF_COOKIE)
    fresh = not security.is_token_shaped(cookie_token)
    token = security.new_csrf_token() if fresh else str(cookie_token)
    request.state.csrf_token = token

    response = await call_next(request)

    if fresh:
        response.set_cookie(
            security.CSRF_COOKIE,
            token,
            httponly=True,
            samesite="strict",
            secure=security.secure_cookies(),
            path="/",
        )
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def request_language(request: Request) -> str:
    return i18n.negotiate_language(request.headers.get("accept-language"))


def render(
    request: Request,
    template: str,
    context: dict[str, Any],
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> HTMLResponse:
    lang = context["lang"]
    context.setdefault("csrf_token", getattr(request.state, "csrf_token", ""))
    context.setdefault("settings_warning", None)
    context.setdefault("notice", None)
    context.setdefault("nav_active", "")
    context["t"] = partial(i18n.t, lang)
    context["money"] = partial(_money, lang)
    context["show_date"] = partial(i18n.format_iso_date, lang=lang)
    context["category_label"] = partial(_category_label, lang)
    context["request"] = request
    return templates.TemplateResponse(
        request, template, context, status_code=status_code, headers=headers
    )


def _money(lang: str, cents: int) -> str:
    return i18n.format_money(cents, lang)


def _json_for_script(value: Any) -> str:
    """JSON sicuro da inserire in un blocco <script type="application/json">."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def _category_label(lang: str, category: Category | Any) -> str:
    return i18n.category_label(category.label_it, category.label_en, lang)


def _by_label(categories: list[Category], lang: str) -> list[Category]:
    """Categorie in ordine alfabetico secondo l'etichetta della lingua scelta."""
    return sorted(categories, key=lambda item: _category_label(lang, item).casefold())


class PageContext:
    """Dati comuni a tutte le pagine protette."""

    def __init__(self, request: Request, session: Session) -> None:
        self.request = request
        self.session = session
        self.lang = request_language(request)
        self.today = date.today()
        error = watcher.refresh(session)
        self.settings_warning = (
            i18n.t(
                self.lang,
                "settings_warning_text",
                detail=i18n.t(self.lang, error.key, **error.params),
            )
            if error
            else None
        )

    def base(self, title_key: str, nav_active: str = "") -> dict[str, Any]:
        return {
            "lang": self.lang,
            "title": i18n.t(self.lang, title_key),
            "settings_warning": self.settings_warning,
            "nav_active": nav_active,
        }

    def notice(self, value: str | None) -> str | None:
        return i18n.t(self.lang, value) if value in NOTICES else None


def page_context(request: Request, session: Session = Depends(get_session)) -> PageContext:
    security.authenticate(
        session,
        request.client.host if request.client else None,
        request.headers.get("authorization"),
    )
    return PageContext(request, session)


def check_csrf(request: Request, form_token: str) -> None:
    if not security.csrf_is_valid(request.cookies.get(security.CSRF_COOKIE), form_token):
        raise CsrfProblem()


class CsrfProblem(Exception):
    """Gettone anti-CSRF mancante o non corrispondente."""


# --------------------------------------------------------------------------
# Gestione degli errori
# --------------------------------------------------------------------------


def message_page(
    request: Request,
    title_key: str,
    text_key: str,
    status_code: int,
    *,
    lang: str | None = None,
    headers: dict[str, str] | None = None,
    settings_warning: str | None = None,
    **params: object,
) -> Response:
    """Pagina con un solo messaggio, nella lingua dell'utente."""
    language = lang or request_language(request)
    context = {
        "lang": language,
        "title": i18n.t(language, title_key),
        "message": i18n.t(language, text_key, **params),
        "settings_warning": settings_warning,
    }
    return render(request, "message.html", context, status_code=status_code, headers=headers)


@app.exception_handler(AuthProblem)
async def auth_problem_handler(request: Request, exc: AuthProblem) -> Response:
    if exc.kind == "blocked":
        return message_page(
            request, "login_blocked", "login_blocked_text", 403, minutes=exc.minutes
        )
    if exc.kind == "misconfigured":
        return message_page(request, "server_misconfigured", "server_misconfigured_text", 500)
    return message_page(
        request,
        "login_required",
        "login_required_text",
        401,
        headers={"WWW-Authenticate": 'Basic realm="SpeseCasa", charset="UTF-8"'},
    )


@app.exception_handler(CsrfProblem)
async def csrf_problem_handler(request: Request, _: CsrfProblem) -> Response:
    return message_page(request, "invalid_request", "invalid_request_text", 400)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> Response:
    if exc.status_code == 404:
        return message_page(request, "page_not_found", "page_not_found_text", 404)
    return message_page(request, "invalid_request", "invalid_request_text", exc.status_code)


# --------------------------------------------------------------------------
# Riepilogo del mese (RF04)
# --------------------------------------------------------------------------


def _summary_data(page: PageContext, month: str | None, category: str | None):
    parsed = service.parse_month(month, page.today)
    month_error = None
    if parsed is None:
        parsed = (page.today.year, page.today.month)
        month_error = i18n.t(page.lang, "err_month_invalid")
    year, month_number = parsed

    available = _by_label(service.categories_for_filter(page.session, year, month_number), page.lang)
    codes = {item.code for item in available}
    selected = category if category in codes else None

    expenses = service.list_expenses(page.session, year, month_number, selected)
    total = service.month_total(page.session, year, month_number)
    totals = service.totals_by_category(page.session, year, month_number)
    return year, month_number, available, selected, expenses, total, totals, month_error


@app.get("/", response_class=HTMLResponse)
def summary_page(
    request: Request,
    month: str | None = None,
    category: str | None = None,
    notice: str | None = None,
    page: PageContext = Depends(page_context),
) -> Response:
    (
        year,
        month_number,
        available,
        selected,
        expenses,
        total,
        totals,
        month_error,
    ) = _summary_data(page, month, category)

    chart = [
        {
            "label": i18n.category_label(item.label_it, item.label_en, page.lang),
            "value": item.total / 100,
            "text": i18n.format_money(item.total, page.lang),
        }
        for item in totals
    ]
    total_rows = [
        {
            "label": i18n.category_label(item.label_it, item.label_en, page.lang),
            "amount": i18n.format_money(item.total, page.lang),
            "percent": i18n.format_percent_value(
                Decimal(item.total) / Decimal(total), page.lang
            )
            if total
            else "",
        }
        for item in totals
    ]

    context = page.base("summary_title", nav_active="summary")
    context.update(
        {
            "notice": page.notice(notice),
            "month_value": service.month_value(year, month_number),
            "month_name": i18n.format_month(year, month_number, page.lang),
            "month_error": month_error,
            "categories": available,
            "selected_category": selected or "",
            "expenses": expenses,
            "total": total,
            "total_rows": total_rows,
            "chart_json": _json_for_script(chart),
            "download_query": urlencode(
                {"month": service.month_value(year, month_number), "category": selected or ""}
            ),
        }
    )
    return render(request, "summary.html", context)


def _download_filename(lang: str, base_it: str, base_en: str, suffix: str) -> str:
    stem = base_it if lang == "it" else base_en
    return f"{stem}{suffix}"


def _file_response(content: bytes, media_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/summary.csv")
def summary_csv(
    month: str | None = None,
    category: str | None = None,
    page: PageContext = Depends(page_context),
) -> Response:
    year, month_number, available, selected, expenses, total, totals, _ = _summary_data(
        page, month, category
    )
    label = next(
        (
            i18n.category_label(item.label_it, item.label_en, page.lang)
            for item in available
            if item.code == selected
        ),
        None,
    )
    content = exports.summary_csv(
        page.lang,
        year=year,
        month=month_number,
        expenses=expenses,
        total=total,
        totals=totals,
        category_label=label,
        today=page.today,
    )
    name = _download_filename(
        page.lang, "riepilogo-", "summary-", f"{service.month_value(year, month_number)}.csv"
    )
    return _file_response(content, "text/csv; charset=utf-8", name)


@app.get("/summary.pdf")
def summary_pdf(
    month: str | None = None,
    category: str | None = None,
    page: PageContext = Depends(page_context),
) -> Response:
    year, month_number, available, selected, expenses, total, totals, _ = _summary_data(
        page, month, category
    )
    label = next(
        (
            i18n.category_label(item.label_it, item.label_en, page.lang)
            for item in available
            if item.code == selected
        ),
        None,
    )
    content = exports.summary_pdf(
        page.lang,
        year=year,
        month=month_number,
        expenses=expenses,
        total=total,
        totals=totals,
        category_label=label,
        today=page.today,
    )
    name = _download_filename(
        page.lang, "riepilogo-", "summary-", f"{service.month_value(year, month_number)}.pdf"
    )
    return _file_response(content, "application/pdf", name)


# --------------------------------------------------------------------------
# Inserimento di una spesa (RF01)
# --------------------------------------------------------------------------


def _expense_form_context(
    page: PageContext, values: dict[str, Any], errors: dict[str, str]
) -> dict[str, Any]:
    persons = service.active_persons(page.session)
    categories = _by_label(service.active_categories(page.session), page.lang)
    context = page.base("new_expense_title", nav_active="new_expense")
    context.update(
        {
            "persons": persons,
            "categories": categories,
            "values": values,
            "errors": errors,
            "max_amount": i18n.format_money(config.AMOUNT_MAX_CENTS, page.lang),
            "today_iso": page.today.isoformat(),
        }
    )
    return context


def _empty_expense_values(page: PageContext) -> dict[str, Any]:
    return {
        "descr": "",
        "amount": "",
        "date": page.today.isoformat(),
        "payer": "",
        "category": "",
        "participants": [],
        "split": "equal",
        "percents": {},
    }


@app.get("/expenses/new", response_class=HTMLResponse)
def new_expense_page(request: Request, page: PageContext = Depends(page_context)) -> Response:
    context = _expense_form_context(page, _empty_expense_values(page), {})
    return render(request, "expense_form.html", context)


@app.post("/expenses/new", response_class=HTMLResponse)
async def create_expense(request: Request, page: PageContext = Depends(page_context)) -> Response:
    form = await request.form()
    check_csrf(request, str(form.get(security.CSRF_FIELD, "")))

    persons = service.active_persons(page.session)
    categories = service.active_categories(page.session)
    data: dict[str, Any] = {key: form.get(key) for key in form.keys()}
    data["participants"] = form.getlist("participants")

    parsed, errors = forms.validate_expense(
        data, lang=page.lang, persons=persons, categories=categories, today=page.today
    )
    if parsed is None:
        values = {
            "descr": str(form.get("descr", "")),
            "amount": str(form.get("amount", "")),
            "date": str(form.get("date", "")),
            "payer": str(form.get("payer", "")),
            "category": str(form.get("category", "")),
            "participants": [str(item) for item in form.getlist("participants")],
            "split": str(form.get("split", "equal")),
            "percents": {
                str(person.id): str(form.get(f"percent_{person.id}", "")) for person in persons
            },
        }
        context = _expense_form_context(page, values, errors)
        return render(request, "expense_form.html", context, status_code=400)

    service.create_expense(
        page.session,
        descr=parsed.descr,
        amount=parsed.amount,
        day=parsed.day,
        payer_id=parsed.payer_id,
        category_code=parsed.category_code,
        shares=parsed.shares,
    )
    target = "/?" + urlencode({"month": parsed.day[:7], "notice": "expense_saved"})
    return RedirectResponse(target, status_code=303)


# --------------------------------------------------------------------------
# Eliminazione di una spesa (RF02)
# --------------------------------------------------------------------------


@app.get("/expenses/{expense_id}/delete", response_class=HTMLResponse)
def delete_expense_page(
    request: Request, expense_id: int, page: PageContext = Depends(page_context)
) -> Response:
    expense = service.get_expense(page.session, expense_id)
    if expense is None:
        return message_page(
            request,
            "page_not_found",
            "expense_not_found",
            404,
            lang=page.lang,
            settings_warning=page.settings_warning,
        )

    context = page.base("delete_expense_title")
    context.update({"expense": expense, "return_month": expense.date[:7]})
    return render(request, "expense_delete.html", context)


@app.post("/expenses/{expense_id}/delete", response_class=HTMLResponse)
async def delete_expense(
    request: Request, expense_id: int, page: PageContext = Depends(page_context)
) -> Response:
    form = await request.form()
    check_csrf(request, str(form.get(security.CSRF_FIELD, "")))

    expense = service.get_expense(page.session, expense_id)
    if expense is None or not service.delete_expense(page.session, expense_id):
        return message_page(
            request,
            "page_not_found",
            "expense_not_found",
            404,
            lang=page.lang,
            settings_warning=page.settings_warning,
        )

    target = "/?" + urlencode({"month": expense.date[:7], "notice": "expense_deleted"})
    return RedirectResponse(target, status_code=303)


# --------------------------------------------------------------------------
# Rimborso (RF03)
# --------------------------------------------------------------------------


def _refund_form_context(
    page: PageContext, values: dict[str, Any], errors: dict[str, str]
) -> dict[str, Any]:
    context = page.base("refund_title", nav_active="refund")
    context.update(
        {
            "persons": service.active_persons(page.session),
            "values": values,
            "errors": errors,
        }
    )
    return context


@app.get("/refunds/new", response_class=HTMLResponse)
def new_refund_page(request: Request, page: PageContext = Depends(page_context)) -> Response:
    values = {"from": "", "to": "", "amount": ""}
    return render(request, "refund_form.html", _refund_form_context(page, values, {}))


@app.post("/refunds/new", response_class=HTMLResponse)
async def create_refund(request: Request, page: PageContext = Depends(page_context)) -> Response:
    form = await request.form()
    check_csrf(request, str(form.get(security.CSRF_FIELD, "")))

    persons = service.active_persons(page.session)
    data = {key: form.get(key) for key in form.keys()}
    parsed, errors = forms.validate_refund(data, lang=page.lang, persons=persons)
    if parsed is None:
        values = {
            "from": str(form.get("from", "")),
            "to": str(form.get("to", "")),
            "amount": str(form.get("amount", "")),
        }
        context = _refund_form_context(page, values, errors)
        return render(request, "refund_form.html", context, status_code=400)

    service.create_refund(
        page.session,
        from_id=parsed.from_id,
        to_id=parsed.to_id,
        amount=parsed.amount,
        day=page.today.isoformat(),
    )
    return RedirectResponse("/balances?" + urlencode({"notice": "refund_saved"}), status_code=303)


# --------------------------------------------------------------------------
# Saldi (RF05)
# --------------------------------------------------------------------------


def _balances_data(page: PageContext):
    rows = service.balances(page.session)
    payments = service.suggested_payments(rows)
    names = {row.person_id: row.name for row in rows}
    return rows, payments, names


@app.get("/balances", response_class=HTMLResponse)
def balances_page(
    request: Request, notice: str | None = None, page: PageContext = Depends(page_context)
) -> Response:
    rows, payments, names = _balances_data(page)
    context = page.base("balances_title", nav_active="balances")
    context.update(
        {
            "notice": page.notice(notice),
            "rows": rows,
            "payments": payments,
            "names": names,
        }
    )
    return render(request, "balances.html", context)


@app.get("/balances.csv")
def balances_csv(page: PageContext = Depends(page_context)) -> Response:
    rows, payments, names = _balances_data(page)
    content = exports.balances_csv(
        page.lang, rows_in=rows, payments=payments, names=names, today=page.today
    )
    name = _download_filename(page.lang, "saldi", "balances", ".csv")
    return _file_response(content, "text/csv; charset=utf-8", name)


@app.get("/balances.pdf")
def balances_pdf(page: PageContext = Depends(page_context)) -> Response:
    rows, payments, names = _balances_data(page)
    content = exports.balances_pdf(
        page.lang, rows_in=rows, payments=payments, names=names, today=page.today
    )
    name = _download_filename(page.lang, "saldi", "balances", ".pdf")
    return _file_response(content, "application/pdf", name)


# --------------------------------------------------------------------------
# Domande frequenti (RNF05)
# --------------------------------------------------------------------------


@app.get("/faq", response_class=HTMLResponse)
def faq_page(request: Request, page: PageContext = Depends(page_context)) -> Response:
    context = page.base("faq_title", nav_active="faq")
    context["entries"] = [
        (i18n.t(page.lang, f"faq_q{index}"), i18n.t(page.lang, f"faq_a{index}"))
        for index in (1, 2, 3, 4)
    ]
    return render(request, "faq.html", context)
