"""Lingua, testi e formati locali (RNF01).

La lingua è scelta dalle preferenze del browser fra italiano e inglese, con
l'italiano come predefinito. Date e importi usano i formati della lingua.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from babel import Locale, negotiate_locale
from babel.dates import format_date as babel_format_date
from babel.numbers import format_currency, format_decimal, format_percent

from . import config

#: Formato della data per ciascuna lingua (RNF01).
DATE_PATTERNS = {"it": "dd/MM/yyyy", "en": "MM/dd/yyyy"}

TEXTS: dict[str, dict[str, str]] = {
    # --- generale -----------------------------------------------------------
    "app_name": {"it": "SpeseCasa", "en": "SpeseCasa"},
    "app_tagline": {
        "it": "Spese comuni della casa",
        "en": "Shared household expenses",
    },
    "skip_to_content": {"it": "Vai al contenuto", "en": "Skip to content"},
    "main_navigation": {"it": "Navigazione principale", "en": "Main navigation"},
    "nav_summary": {"it": "Riepilogo", "en": "Summary"},
    "nav_new_expense": {"it": "Nuova spesa", "en": "New expense"},
    "nav_refund": {"it": "Rimborso", "en": "Refund"},
    "nav_balances": {"it": "Saldi", "en": "Balances"},
    "nav_faq": {"it": "Domande frequenti", "en": "FAQ"},
    "save": {"it": "Salva", "en": "Save"},
    "cancel": {"it": "Annulla", "en": "Cancel"},
    "required_fields_note": {
        "it": "I campi contrassegnati con * sono obbligatori.",
        "en": "Fields marked with * are required.",
    },
    "error_summary_title": {
        "it": "Correggi gli errori indicati:",
        "en": "Please correct the following errors:",
    },
    "help_label": {"it": "Aiuto", "en": "Help"},
    "download_heading": {"it": "Scarica", "en": "Download"},
    "download_csv": {"it": "Scarica CSV", "en": "Download CSV"},
    "download_pdf": {"it": "Scarica PDF", "en": "Download PDF"},
    "page_not_found": {"it": "Pagina non trovata", "en": "Page not found"},
    "page_not_found_text": {
        "it": "L'indirizzo richiesto non esiste.",
        "en": "The requested address does not exist.",
    },
    "back_to_summary": {"it": "Torna al riepilogo", "en": "Back to the summary"},
    # --- accesso ------------------------------------------------------------
    "login_required": {"it": "Accesso richiesto", "en": "Sign in required"},
    "login_required_text": {
        "it": "Inserisci la password condivisa della casa per continuare.",
        "en": "Enter the shared household password to continue.",
    },
    "login_blocked": {"it": "Accesso bloccato", "en": "Access blocked"},
    "login_blocked_text": {
        "it": "Troppi tentativi errati. Riprova fra {minutes} minuti.",
        "en": "Too many failed attempts. Try again in {minutes} minutes.",
    },
    "server_misconfigured": {
        "it": "Applicazione non configurata",
        "en": "Application not configured",
    },
    "server_misconfigured_text": {
        "it": "La password condivisa non è stata configurata sul server.",
        "en": "The shared password has not been configured on the server.",
    },
    "invalid_request": {"it": "Richiesta non valida", "en": "Invalid request"},
    "invalid_request_text": {
        "it": "La richiesta è scaduta o non proviene da questa pagina. Riprova.",
        "en": "The request expired or did not come from this page. Please try again.",
    },
    # --- impostazioni -------------------------------------------------------
    "settings_warning_title": {
        "it": "File delle impostazioni non valido",
        "en": "Invalid settings file",
    },
    "settings_warning_text": {
        "it": "Si continua con le ultime impostazioni valide. Errore: {detail}",
        "en": "The last valid settings are being used. Error: {detail}",
    },
    "settings_error_missing": {
        "it": "il file delle impostazioni non esiste ({path})",
        "en": "the settings file does not exist ({path})",
    },
    "settings_error_unreadable": {
        "it": "il file delle impostazioni non può essere letto",
        "en": "the settings file cannot be read",
    },
    "settings_error_parse": {
        "it": "il file non rispetta il formato TOML ({detail})",
        "en": "the file is not valid TOML ({detail})",
    },
    "settings_error_person_list": {
        "it": "manca l'elenco dei coinquilini",
        "en": "the list of housemates is missing",
    },
    "settings_error_category_list": {
        "it": "manca l'elenco delle categorie",
        "en": "the list of categories is missing",
    },
    "settings_error_person_name_missing": {
        "it": "un coinquilino non ha il nome",
        "en": "a housemate has no name",
    },
    "settings_error_person_name_length": {
        "it": "il nome del coinquilino «{name}» deve avere da 2 a 30 caratteri",
        "en": "the housemate name “{name}” must be 2 to 30 characters long",
    },
    "settings_error_person_duplicate": {
        "it": "il nome del coinquilino «{name}» compare più di una volta",
        "en": "the housemate name “{name}” appears more than once",
    },
    "settings_error_person_id": {
        "it": "il codice del coinquilino «{name}» deve essere un numero intero positivo e unico",
        "en": "the identifier of housemate “{name}” must be a unique positive integer",
    },
    "settings_error_person_in_use": {
        "it": "il nome «{name}» appartiene a un coinquilino tolto in precedenza, che resta nelle spese già registrate: scegline un altro",
        "en": "the name “{name}” belongs to a housemate removed earlier, who stays in the expenses already recorded: please choose another one",
    },
    "settings_error_apply": {
        "it": "le impostazioni non possono essere applicate: nomi di coinquilini o etichette di categorie in conflitto",
        "en": "the settings cannot be applied: conflicting housemate names or category labels",
    },
    "settings_error_category_code": {
        "it": "il codice di categoria «{code}» non è valido (sono ammessi lettere minuscole, cifre e trattino basso)",
        "en": "the category code “{code}” is not valid (lowercase letters, digits and underscore only)",
    },
    "settings_error_category_duplicate": {
        "it": "il codice di categoria «{code}» compare più di una volta",
        "en": "the category code “{code}” appears more than once",
    },
    "settings_error_category_label": {
        "it": "la categoria «{code}» deve avere l'etichetta in italiano e in inglese (da 1 a 60 caratteri)",
        "en": "category “{code}” needs an Italian and an English label (1 to 60 characters)",
    },
    "settings_error_category_label_duplicate": {
        "it": "l'etichetta di categoria «{label}» compare più di una volta",
        "en": "the category label “{label}” appears more than once",
    },
    "settings_error_category_label_in_use": {
        "it": "l'etichetta «{label}» appartiene a una categoria tolta in precedenza, che resta nelle spese già registrate: scegline un'altra",
        "en": "the label “{label}” belongs to a category removed earlier, which stays in the expenses already recorded: please choose another one",
    },
    "settings_error_category_fallback": {
        "it": "la categoria con codice «altro» deve essere sempre presente",
        "en": "the category with code “altro” must always be present",
    },
    # --- riepilogo (RF04) ---------------------------------------------------
    "summary_title": {"it": "Riepilogo del mese", "en": "Monthly summary"},
    "month": {"it": "Mese", "en": "Month"},
    "category": {"it": "Categoria", "en": "Category"},
    "all_categories": {"it": "Tutte le categorie", "en": "All categories"},
    "update": {"it": "Aggiorna", "en": "Update"},
    "hint_month_format": {"it": "aaaa-mm", "en": "yyyy-mm"},
    "hint_date_format": {"it": "gg/mm/aaaa", "en": "mm/dd/yyyy"},
    "expenses_of_month": {
        "it": "Spese di {month}",
        "en": "Expenses for {month}",
    },
    "col_date": {"it": "Data", "en": "Date"},
    "col_descr": {"it": "Descrizione", "en": "Description"},
    "col_category": {"it": "Categoria", "en": "Category"},
    "col_payer": {"it": "Pagante", "en": "Paid by"},
    "col_amount": {"it": "Importo", "en": "Amount"},
    "col_actions": {"it": "Azioni", "en": "Actions"},
    "col_person": {"it": "Coinquilino", "en": "Housemate"},
    "col_balance": {"it": "Saldo", "en": "Balance"},
    "col_percent": {"it": "Percentuale", "en": "Percentage"},
    "no_expenses": {
        "it": "Nessuna spesa registrata per il mese scelto.",
        "en": "No expenses recorded for the selected month.",
    },
    "month_total": {"it": "Totale del mese", "en": "Month total"},
    "totals_by_category": {"it": "Totale per categoria", "en": "Total by category"},
    "chart_caption": {
        "it": "Ripartizione delle spese per categoria",
        "en": "Breakdown of expenses by category",
    },
    "chart_alt": {
        "it": "Grafico a torta dei totali per categoria; gli stessi dati sono nella tabella che segue.",
        "en": "Pie chart of the totals by category; the same data is in the table below.",
    },
    "delete": {"it": "Elimina", "en": "Delete"},
    "delete_expense_named": {
        "it": "Elimina la spesa «{descr}»",
        "en": "Delete the expense “{descr}”",
    },
    # --- nuova spesa (RF01) -------------------------------------------------
    "new_expense_title": {"it": "Nuova spesa", "en": "New expense"},
    "f_descr": {"it": "Descrizione", "en": "Description"},
    "f_amount": {"it": "Importo in euro", "en": "Amount in euros"},
    "f_date": {"it": "Data", "en": "Date"},
    "f_payer": {"it": "Ha pagato", "en": "Paid by"},
    "f_category": {"it": "Categoria", "en": "Category"},
    "f_participants": {"it": "Coinquilini coinvolti", "en": "Housemates involved"},
    "f_split": {"it": "Divisione", "en": "Split"},
    "split_equal": {"it": "In parti uguali", "en": "Equally"},
    "split_percent": {"it": "In percentuali", "en": "By percentage"},
    "percent_for": {
        "it": "Percentuale per {name}",
        "en": "Percentage for {name}",
    },
    "percent_hint": {
        "it": "La somma delle percentuali dei coinquilini coinvolti deve essere 100.",
        "en": "The percentages of the involved housemates must add up to 100.",
    },
    "amount_hint": {
        "it": "Massimo {max}, con al massimo due decimali.",
        "en": "At most {max}, with two decimal places at most.",
    },
    "amount_hint_decimals": {
        "it": "Maggiore di zero, con al massimo due decimali.",
        "en": "Greater than zero, with two decimal places at most.",
    },
    "need_two_people": {
        "it": "Per registrare un rimborso servono almeno due coinquilini attivi: aggiungili nel file delle impostazioni.",
        "en": "Recording a refund needs at least two active housemates: add them in the settings file.",
    },
    "help_split": {
        "it": "In parti uguali l'importo si divide in parti identiche fra i coinquilini coinvolti; i centesimi di resto vanno a chi ha pagato. In percentuali si indica per ciascuno la quota, e la somma deve fare 100.",
        "en": "With an equal split the amount is divided into identical parts among the housemates involved; leftover cents go to the person who paid. With percentages you set each quota, and they must add up to 100.",
    },
    "expense_saved": {"it": "Spesa registrata.", "en": "Expense saved."},
    "no_active_people": {
        "it": "Non ci sono coinquilini attivi: aggiungili nel file delle impostazioni.",
        "en": "There are no active housemates: add them in the settings file.",
    },
    "no_active_categories": {
        "it": "Non ci sono categorie attive: aggiungile nel file delle impostazioni.",
        "en": "There are no active categories: add them in the settings file.",
    },
    # --- eliminazione spesa (RF02) -----------------------------------------
    "delete_expense_title": {"it": "Elimina spesa", "en": "Delete expense"},
    "delete_confirm_question": {
        "it": "Vuoi davvero eliminare questa spesa? L'operazione non si può annullare.",
        "en": "Do you really want to delete this expense? This cannot be undone.",
    },
    "confirm_delete": {"it": "Elimina definitivamente", "en": "Delete permanently"},
    "expense_deleted": {"it": "Spesa eliminata.", "en": "Expense deleted."},
    "expense_not_found": {"it": "Spesa non trovata.", "en": "Expense not found."},
    # --- rimborso (RF03) ----------------------------------------------------
    "refund_title": {"it": "Registra un rimborso", "en": "Record a refund"},
    "f_from": {"it": "Da", "en": "From"},
    "f_to": {"it": "A", "en": "To"},
    "refund_saved": {"it": "Rimborso registrato.", "en": "Refund saved."},
    # --- saldi (RF05) -------------------------------------------------------
    "balances_title": {"it": "Saldi", "en": "Balances"},
    "help_balances": {
        "it": "Il saldo è pagato meno dovuto, più i rimborsi dati e meno quelli ricevuti. Positivo: gli altri ti devono dei soldi. Negativo: devi dei soldi agli altri.",
        "en": "The balance is paid minus owed, plus refunds given and minus refunds received. Positive: the others owe you money. Negative: you owe money to the others.",
    },
    "suggested_payments": {"it": "Pagamenti suggeriti", "en": "Suggested payments"},
    "payment_line": {
        "it": "{from_name} dà a {to_name} {amount}",
        "en": "{from_name} pays {to_name} {amount}",
    },
    "all_settled": {
        "it": "Tutti i saldi sono a zero: nessun pagamento necessario.",
        "en": "All balances are zero: no payment is needed.",
    },
    "balances_empty": {
        "it": "Non ci sono ancora spese o rimborsi registrati.",
        "en": "No expenses or refunds have been recorded yet.",
    },
    "paid_total": {"it": "Pagato", "en": "Paid"},
    "owed_total": {"it": "Dovuto", "en": "Owed"},
    "refunds_given": {"it": "Rimborsi dati", "en": "Refunds given"},
    "refunds_received": {"it": "Rimborsi ricevuti", "en": "Refunds received"},
    "inactive_person": {"it": "non più attivo", "en": "no longer active"},
    "inactive_category": {"it": "non più in uso", "en": "no longer in use"},
    # --- domande frequenti (RNF05) -----------------------------------------
    "faq_title": {"it": "Domande frequenti", "en": "Frequently asked questions"},
    "faq_q1": {
        "it": "Come si divide una spesa fra i coinquilini?",
        "en": "How is an expense split among housemates?",
    },
    "faq_a1": {
        "it": "Quando registri una spesa scegli chi ha pagato e chi è coinvolto, poi la divisione in parti uguali oppure in percentuali. In parti uguali ciascun coinvolto paga la stessa quota e i centesimi di resto restano a chi ha pagato. In percentuali indichi la quota di ciascuno e la somma deve essere 100.",
        "en": "When you record an expense you choose who paid and who is involved, then an equal split or a split by percentage. With an equal split everyone involved pays the same quota and leftover cents stay with the person who paid. With percentages you set each quota and they must add up to 100.",
    },
    "faq_q2": {
        "it": "Che cosa significa il saldo e come si azzera?",
        "en": "What does the balance mean and how is it settled?",
    },
    "faq_a2": {
        "it": "Il saldo di un coinquilino è quanto ha pagato meno quanto deve, più i rimborsi che ha dato e meno quelli che ha ricevuto. Nella pagina Saldi trovi anche l'elenco più breve di pagamenti che riporta tutti i saldi a zero.",
        "en": "A housemate's balance is what they paid minus what they owe, plus the refunds they gave and minus those they received. The Balances page also shows the shortest list of payments that brings every balance back to zero.",
    },
    "faq_q3": {
        "it": "Come si aggiunge o si toglie un coinquilino o una categoria?",
        "en": "How do I add or remove a housemate or a category?",
    },
    "faq_a3": {
        "it": "Coinquilini e categorie si modificano nel file delle impostazioni settings.toml, nella cartella dell'applicazione. Le modifiche valgono dalla pagina successiva, senza riavviare il programma. Le voci tolte non si possono più scegliere ma restano nelle spese già registrate.",
        "en": "Housemates and categories are changed in the settings.toml file in the application folder. Changes take effect from the next page, without restarting the program. Removed entries can no longer be selected but remain in the expenses already recorded.",
    },
    "faq_q4": {
        "it": "Posso scaricare il riepilogo e i saldi?",
        "en": "Can I download the summary and the balances?",
    },
    "faq_a4": {
        "it": "Sì: dal riepilogo del mese e dalla pagina dei saldi puoi scaricare i dati in formato PDF o CSV, nella lingua che stai usando.",
        "en": "Yes: from the monthly summary and from the balances page you can download the data as PDF or CSV, in the language you are using.",
    },
    # --- errori di inserimento (RNF03) -------------------------------------
    "err_descr_required": {
        "it": "Inserisci una descrizione.",
        "en": "Please enter a description.",
    },
    "err_descr_length": {
        "it": "La descrizione può avere al massimo 100 caratteri.",
        "en": "The description can be at most 100 characters long.",
    },
    "err_amount_required": {"it": "Inserisci l'importo.", "en": "Please enter the amount."},
    "err_amount_invalid": {
        "it": "Scrivi l'importo con cifre, per esempio {example}.",
        "en": "Write the amount in digits, for example {example}.",
    },
    "err_amount_decimals": {
        "it": "L'importo può avere al massimo due decimali.",
        "en": "The amount can have at most two decimal places.",
    },
    "err_amount_positive": {
        "it": "L'importo deve essere maggiore di zero.",
        "en": "The amount must be greater than zero.",
    },
    "err_amount_max": {
        "it": "L'importo non può superare {max}.",
        "en": "The amount cannot be greater than {max}.",
    },
    "err_date_required": {"it": "Inserisci la data.", "en": "Please enter the date."},
    "err_date_invalid": {
        "it": "Inserisci una data valida.",
        "en": "Please enter a valid date.",
    },
    "err_date_future": {
        "it": "La data non può essere nel futuro.",
        "en": "The date cannot be in the future.",
    },
    "err_payer_required": {
        "it": "Scegli chi ha pagato.",
        "en": "Please choose who paid.",
    },
    "err_payer_unknown": {
        "it": "Scegli un coinquilino fra quelli disponibili.",
        "en": "Please choose one of the available housemates.",
    },
    "err_category_required": {
        "it": "Scegli una categoria.",
        "en": "Please choose a category.",
    },
    "err_category_unknown": {
        "it": "Scegli una categoria fra quelle disponibili.",
        "en": "Please choose one of the available categories.",
    },
    "err_participants_required": {
        "it": "Scegli almeno un coinquilino coinvolto.",
        "en": "Please choose at least one housemate involved.",
    },
    "err_participants_unknown": {
        "it": "Scegli i coinquilini fra quelli disponibili.",
        "en": "Please choose housemates among the available ones.",
    },
    "err_split_required": {
        "it": "Scegli come dividere la spesa.",
        "en": "Please choose how to split the expense.",
    },
    "err_percent_invalid": {
        "it": "Scrivi la percentuale di {name} con cifre, da 0 a 100.",
        "en": "Write {name}'s percentage in digits, from 0 to 100.",
    },
    "err_percent_sum": {
        "it": "La somma delle percentuali deve essere 100; ora è {total}.",
        "en": "The percentages must add up to 100; they now add up to {total}.",
    },
    "err_from_required": {
        "it": "Scegli chi ha dato il rimborso.",
        "en": "Please choose who gave the refund.",
    },
    "err_to_required": {
        "it": "Scegli chi ha ricevuto il rimborso.",
        "en": "Please choose who received the refund.",
    },
    "err_person_unknown": {
        "it": "Scegli un coinquilino fra quelli disponibili.",
        "en": "Please choose one of the available housemates.",
    },
    "err_same_person": {
        "it": "Scegli due coinquilini diversi.",
        "en": "Please choose two different housemates.",
    },
    "err_month_invalid": {
        "it": "Scegli un mese valido.",
        "en": "Please choose a valid month.",
    },
    # --- intestazioni dei file scaricati (RNF06) ---------------------------
    "export_summary_title": {
        "it": "Riepilogo del mese {month}",
        "en": "Summary for {month}",
    },
    "export_balances_title": {"it": "Saldi", "en": "Balances"},
    "export_generated_on": {"it": "Generato il {date}", "en": "Generated on {date}"},
    "export_filter_category": {"it": "Categoria: {category}", "en": "Category: {category}"},
}


def negotiate_language(accept_language: str | None) -> str:
    """Lingua scelta in base alle preferenze del browser (RNF01)."""
    preferred = _parse_accept_language(accept_language)
    chosen = negotiate_locale(preferred, list(config.LANGUAGES), sep="-")
    if chosen:
        return chosen.split("_")[0].split("-")[0]
    return config.DEFAULT_LANGUAGE


def _parse_accept_language(header: str | None) -> list[str]:
    """Estrae i tag lingua dall'header Accept-Language, in ordine di qualità."""
    if not header:
        return []
    entries: list[tuple[float, int, str]] = []
    for index, part in enumerate(header.split(",")):
        piece = part.strip()
        if not piece:
            continue
        tag, _, params = piece.partition(";")
        tag = tag.strip()
        if not tag or tag == "*":
            continue
        quality = 1.0
        match = re.search(r"q\s*=\s*([0-9.]+)", params)
        if match:
            try:
                quality = float(match.group(1))
            except ValueError:
                quality = 0.0
        if quality <= 0:
            continue
        entries.append((-quality, index, tag))
    entries.sort()
    return [tag for _, _, tag in entries]


def t(lang: str, key: str, **params: object) -> str:
    """Testo tradotto, con eventuali segnaposto sostituiti."""
    translations = TEXTS[key]
    text = translations.get(lang, translations[config.DEFAULT_LANGUAGE])
    if params:
        return text.format(**params)
    return text


def babel_locale(lang: str) -> Locale:
    return Locale.parse("it_IT" if lang == "it" else "en_US")


def format_money(cents: int, lang: str) -> str:
    """Importo con simbolo di valuta nel formato della lingua (RNF01)."""
    return format_currency(Decimal(cents) / 100, "EUR", locale=babel_locale(lang))


def format_number(cents: int, lang: str) -> str:
    """Importo senza simbolo di valuta (usato nei file CSV)."""
    return format_decimal(
        Decimal(cents) / 100, format="#,##0.00", locale=babel_locale(lang)
    )


def format_percent_value(fraction: Decimal, lang: str) -> str:
    return format_percent(fraction, format="#,##0.0%", locale=babel_locale(lang))


def format_iso_date(iso_date: str, lang: str) -> str:
    """Data AAAA-MM-GG nel formato della lingua."""
    parsed = date.fromisoformat(iso_date)
    return babel_format_date(parsed, format=DATE_PATTERNS[lang], locale=babel_locale(lang))


def format_month(year: int, month: int, lang: str) -> str:
    """Nome esteso del mese, per esempio "dicembre 2025" / "December 2025"."""
    return babel_format_date(
        date(year, month, 1), format="LLLL yyyy", locale=babel_locale(lang)
    )


def category_label(label_it: str, label_en: str, lang: str) -> str:
    return label_it if lang == "it" else label_en


class AmountError(ValueError):
    """Errore di formato di un importo digitato dall'utente."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


_AMOUNT_CHARS = re.compile(r"^[0-9.,]+$")

#: Separatore delle migliaia previsto da ciascuna lingua (RNF01).
GROUP_SEPARATOR = {"it": ".", "en": ","}


def parse_decimal_input(raw: str, lang: str) -> Decimal:
    """Interpreta un numero digitato dall'utente, con virgola o punto.

    Accetta sia il formato italiano (1.234,50) sia quello inglese (1,234.50);
    quando un solo separatore è seguito da tre cifre il dubbio si scioglie con
    la lingua dell'utente, così "1,234" vale milleduecentotrentaquattro in
    inglese e ha tre decimali (quindi è un errore) in italiano.
    Solleva :class:`AmountError` con la chiave del messaggio da mostrare.
    """
    text = raw.strip()
    for char in ("€", " ", " ", " ", "'", "’"):
        text = text.replace(char, "")
    if not text:
        raise AmountError("err_amount_required")
    if not _AMOUNT_CHARS.match(text):
        raise AmountError("err_amount_invalid")

    last_dot = text.rfind(".")
    last_comma = text.rfind(",")
    separator = max(last_dot, last_comma)
    if separator == -1:
        integer_part, fraction = text, ""
    else:
        integer_part = text[:separator]
        fraction = text[separator + 1 :]
        only_one_kind = last_dot == -1 or last_comma == -1
        if (
            only_one_kind
            and len(fraction) == 3
            and text[separator] == GROUP_SEPARATOR.get(lang, ".")
        ):
            integer_part, fraction = text, ""

    digits = integer_part.replace(".", "").replace(",", "")
    if digits == "":
        digits = "0"
    if not digits.isdigit() or (fraction and not fraction.isdigit()):
        raise AmountError("err_amount_invalid")
    if len(fraction) > 2:
        raise AmountError("err_amount_decimals")
    try:
        return Decimal(digits + ("." + fraction if fraction else ""))
    except InvalidOperation as exc:  # pragma: no cover - difeso dai controlli sopra
        raise AmountError("err_amount_invalid") from exc


def parse_amount_cents(raw: str, lang: str) -> int:
    """Importo digitato dall'utente, convertito in centesimi."""
    value = parse_decimal_input(raw, lang)
    return int((value * 100).to_integral_value())
