"""Generazione dei file scaricabili in CSV e PDF (RNF06).

I contenuti seguono la lingua dell'utente, compresi i formati di date e importi
e le etichette delle categorie.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from datetime import date

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from fpdf.fonts import FontFace

from . import config, i18n
from .calc import Payment
from .service import BalanceRow, CategoryTotal, ExpenseRow

CSV_DELIMITER = {"it": ";", "en": ","}
PDF_FONT = "DejaVu"


def _csv_bytes(rows: Sequence[Sequence[str]], lang: str) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(
        buffer, delimiter=CSV_DELIMITER[lang], lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL
    )
    for row in rows:
        writer.writerow(list(row))
    # Il BOM permette ai fogli di calcolo di riconoscere la codifica UTF-8.
    return b"\xef\xbb\xbf" + buffer.getvalue().encode("utf-8")


def _header_rows(lang: str, title: str, today: date, subtitle: str | None) -> list[list[str]]:
    rows = [
        [title],
        [i18n.t(lang, "export_generated_on", date=i18n.format_iso_date(today.isoformat(), lang))],
    ]
    if subtitle:
        rows.append([subtitle])
    rows.append([])
    return rows


def summary_csv(
    lang: str,
    *,
    year: int,
    month: int,
    expenses: Sequence[ExpenseRow],
    total: int,
    totals: Sequence[CategoryTotal],
    category_label: str | None,
    today: date,
) -> bytes:
    title = i18n.t(lang, "export_summary_title", month=i18n.format_month(year, month, lang))
    subtitle = (
        i18n.t(lang, "export_filter_category", category=category_label) if category_label else None
    )
    rows: list[list[str]] = _header_rows(lang, title, today, subtitle)
    rows.append(
        [
            i18n.t(lang, "col_date"),
            i18n.t(lang, "col_descr"),
            i18n.t(lang, "col_category"),
            i18n.t(lang, "col_payer"),
            i18n.t(lang, "col_amount"),
        ]
    )
    for expense in expenses:
        rows.append(
            [
                i18n.format_iso_date(expense.date, lang),
                expense.descr,
                i18n.category_label(expense.label_it, expense.label_en, lang),
                expense.payer_name,
                i18n.format_number(expense.amount, lang),
            ]
        )
    rows.append([])
    rows.append([i18n.t(lang, "month_total"), i18n.format_number(total, lang)])
    rows.append([])
    rows.append([i18n.t(lang, "totals_by_category")])
    rows.append([i18n.t(lang, "col_category"), i18n.t(lang, "col_amount")])
    for entry in totals:
        rows.append(
            [
                i18n.category_label(entry.label_it, entry.label_en, lang),
                i18n.format_number(entry.total, lang),
            ]
        )
    return _csv_bytes(rows, lang)


def balances_csv(
    lang: str,
    *,
    rows_in: Sequence[BalanceRow],
    payments: Sequence[Payment],
    names: dict[int, str],
    today: date,
) -> bytes:
    title = i18n.t(lang, "export_balances_title")
    rows: list[list[str]] = _header_rows(lang, title, today, None)
    rows.append(
        [
            i18n.t(lang, "col_person"),
            i18n.t(lang, "paid_total"),
            i18n.t(lang, "owed_total"),
            i18n.t(lang, "refunds_given"),
            i18n.t(lang, "refunds_received"),
            i18n.t(lang, "col_balance"),
        ]
    )
    for entry in rows_in:
        rows.append(
            [
                entry.name,
                i18n.format_number(entry.paid, lang),
                i18n.format_number(entry.owed, lang),
                i18n.format_number(entry.refunds_given, lang),
                i18n.format_number(entry.refunds_received, lang),
                i18n.format_number(entry.balance, lang),
            ]
        )
    rows.append([])
    rows.append([i18n.t(lang, "suggested_payments")])
    if payments:
        rows.append([i18n.t(lang, "f_from"), i18n.t(lang, "f_to"), i18n.t(lang, "col_amount")])
        for payment in payments:
            rows.append(
                [
                    names.get(payment.from_id, ""),
                    names.get(payment.to_id, ""),
                    i18n.format_number(payment.amount, lang),
                ]
            )
    else:
        rows.append([i18n.t(lang, "all_settled")])
    return _csv_bytes(rows, lang)


class _Document(FPDF):
    """Documento PDF con font Unicode e intestazione della lingua."""

    def __init__(self, lang: str, title: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=15)
        fonts = config.font_dir()
        self.add_font(PDF_FONT, "", str(fonts / "DejaVuSans.ttf"))
        self.add_font(PDF_FONT, "B", str(fonts / "DejaVuSans-Bold.ttf"))
        self.set_font(PDF_FONT, size=10)
        self.set_title(title)
        self.set_lang(lang)
        self.set_creator(i18n.t(lang, "app_name"))

    def heading(self, text: str, size: int = 15) -> None:
        self.set_font(PDF_FONT, "B", size)
        self.multi_cell(0, 8, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font(PDF_FONT, size=10)

    def line_text(self, text: str) -> None:
        self.set_font(PDF_FONT, size=10)
        self.multi_cell(0, 6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _heading_style() -> FontFace:
    return FontFace(emphasis="BOLD", fill_color=(235, 238, 242))


def summary_pdf(
    lang: str,
    *,
    year: int,
    month: int,
    expenses: Sequence[ExpenseRow],
    total: int,
    totals: Sequence[CategoryTotal],
    category_label: str | None,
    today: date,
) -> bytes:
    title = i18n.t(lang, "export_summary_title", month=i18n.format_month(year, month, lang))
    pdf = _Document(lang, title)
    pdf.add_page()
    pdf.heading(title)
    pdf.line_text(
        i18n.t(lang, "export_generated_on", date=i18n.format_iso_date(today.isoformat(), lang))
    )
    if category_label:
        pdf.line_text(i18n.t(lang, "export_filter_category", category=category_label))
    pdf.ln(3)

    if expenses:
        with pdf.table(
            col_widths=(18, 46, 26, 22, 20),
            text_align=("LEFT", "LEFT", "LEFT", "LEFT", "RIGHT"),
            headings_style=_heading_style(),
        ) as table:
            header = table.row()
            for label in (
                i18n.t(lang, "col_date"),
                i18n.t(lang, "col_descr"),
                i18n.t(lang, "col_category"),
                i18n.t(lang, "col_payer"),
                i18n.t(lang, "col_amount"),
            ):
                header.cell(label)
            for expense in expenses:
                row = table.row()
                row.cell(i18n.format_iso_date(expense.date, lang))
                row.cell(expense.descr)
                row.cell(i18n.category_label(expense.label_it, expense.label_en, lang))
                row.cell(expense.payer_name)
                row.cell(i18n.format_money(expense.amount, lang))
    else:
        pdf.line_text(i18n.t(lang, "no_expenses"))

    pdf.ln(4)
    pdf.heading(
        f"{i18n.t(lang, 'month_total')}: {i18n.format_money(total, lang)}", size=12
    )
    pdf.ln(2)
    pdf.heading(i18n.t(lang, "totals_by_category"), size=12)
    if totals:
        with pdf.table(
            col_widths=(70, 30),
            text_align=("LEFT", "RIGHT"),
            headings_style=_heading_style(),
        ) as table:
            header = table.row()
            header.cell(i18n.t(lang, "col_category"))
            header.cell(i18n.t(lang, "col_amount"))
            for entry in totals:
                row = table.row()
                row.cell(i18n.category_label(entry.label_it, entry.label_en, lang))
                row.cell(i18n.format_money(entry.total, lang))
    else:
        pdf.line_text(i18n.t(lang, "no_expenses"))
    return bytes(pdf.output())


def balances_pdf(
    lang: str,
    *,
    rows_in: Sequence[BalanceRow],
    payments: Sequence[Payment],
    names: dict[int, str],
    today: date,
) -> bytes:
    title = i18n.t(lang, "export_balances_title")
    pdf = _Document(lang, title)
    pdf.add_page()
    pdf.heading(title)
    pdf.line_text(
        i18n.t(lang, "export_generated_on", date=i18n.format_iso_date(today.isoformat(), lang))
    )
    pdf.ln(3)

    if rows_in:
        with pdf.table(
            col_widths=(34, 24, 24, 26, 30, 24),
            text_align=("LEFT", "RIGHT", "RIGHT", "RIGHT", "RIGHT", "RIGHT"),
            headings_style=_heading_style(),
        ) as table:
            header = table.row()
            for label in (
                i18n.t(lang, "col_person"),
                i18n.t(lang, "paid_total"),
                i18n.t(lang, "owed_total"),
                i18n.t(lang, "refunds_given"),
                i18n.t(lang, "refunds_received"),
                i18n.t(lang, "col_balance"),
            ):
                header.cell(label)
            for entry in rows_in:
                row = table.row()
                row.cell(entry.name)
                row.cell(i18n.format_money(entry.paid, lang))
                row.cell(i18n.format_money(entry.owed, lang))
                row.cell(i18n.format_money(entry.refunds_given, lang))
                row.cell(i18n.format_money(entry.refunds_received, lang))
                row.cell(i18n.format_money(entry.balance, lang))
    else:
        pdf.line_text(i18n.t(lang, "balances_empty"))

    pdf.ln(4)
    pdf.heading(i18n.t(lang, "suggested_payments"), size=12)
    if payments:
        for payment in payments:
            pdf.line_text(
                i18n.t(
                    lang,
                    "payment_line",
                    from_name=names.get(payment.from_id, ""),
                    to_name=names.get(payment.to_id, ""),
                    amount=i18n.format_money(payment.amount, lang),
                )
            )
    else:
        pdf.line_text(i18n.t(lang, "all_settled"))
    return bytes(pdf.output())
