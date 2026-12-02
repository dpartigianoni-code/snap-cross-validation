"""Utilità comuni: errori, file JSON, impronte, lettura del JSON nelle risposte dei modelli."""
import hashlib
import json
import os
import re
from datetime import datetime


class ErroreArchivio(Exception):
    """Errore con un messaggio comprensibile per l'utente (dati mancanti o non validi)."""


def adesso():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def sha1(testo):
    return hashlib.sha1((testo or "").encode("utf-8")).hexdigest()


def scrivi_json(percorso, dati):
    temporaneo = percorso + ".tmp"
    with open(temporaneo, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=2)
    os.replace(temporaneo, percorso)


def leggi_json(percorso, predefinito=None):
    if not os.path.exists(percorso):
        return predefinito
    with open(percorso, encoding="utf-8") as f:
        return json.load(f)


# --- JSON nelle risposte dei modelli ----------------------------------------------------------------

_NUOVA_CHIAVE = re.compile(r'\s*,\s*"[A-Za-z_][A-Za-z0-9_]*"\s*:')   # , "chiave":
_NUOVO_VALORE = re.compile(r'\s*,\s*(?:"|\{|\[|-?\d|true\b|false\b|null\b)')
_VIRGOLA_FINALE = re.compile(r'\s*,\s*[}\]]')                       # , } oppure , ]
_SPAZI = " \t\r\n"


def _chiude(s, i, tipo, contenitore):
    """True se le virgolette in posizione i chiudono la stringa, guardando che cosa viene dopo.

    Una chiave si chiude prima di ':'. Un valore dentro un oggetto si chiude prima di '}' o di
    ', "chiave":' (le chiavi del formato non hanno spazi, le citazioni sì). Un valore dentro un elenco
    si chiude prima di ']' o di ', ' seguito da un nuovo valore.
    """
    j = i + 1
    while j < len(s) and s[j] in _SPAZI:
        j += 1
    if j >= len(s):
        return True
    if tipo == "chiave":
        return s[j] == ":"
    if _VIRGOLA_FINALE.match(s, i + 1):
        return True
    if contenitore == "{":
        return s[j] == "}" or bool(_NUOVA_CHIAVE.match(s, i + 1))
    if contenitore == "[":
        return s[j] == "]" or bool(_NUOVO_VALORE.match(s, i + 1))
    return True


def ripara_json(s):
    """Corregge gli errori di sintassi più comuni nelle risposte dei modelli, senza toccare i contenuti:
    virgolette dentro un testo non precedute da \\ (tipiche delle citazioni), a capo e tabulazioni
    dentro un testo, virgole prima di } o ]. Restituisce (testo corretto, elenco delle correzioni)."""
    out, correzioni = [], {"virgolette": 0, "a_capo": 0, "virgole_finali": 0}
    pila, attende_chiave = [], False
    dentro, tipo, contenitore = False, None, None
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if dentro:
            if c == "\\" and i + 1 < n:
                out.append(s[i:i + 2]); i += 2; continue
            if c == '"':
                if _chiude(s, i, tipo, contenitore):
                    dentro = False; out.append(c)
                else:
                    out.append('\\"'); correzioni["virgolette"] += 1
            elif c in "\n\r\t":
                out.append({"\n": "\\n", "\r": "\\r", "\t": "\\t"}[c]); correzioni["a_capo"] += 1
            else:
                out.append(c)
            i += 1
            continue
        if c == '"':
            dentro = True
            contenitore = pila[-1] if pila else None
            tipo = "chiave" if contenitore == "{" and attende_chiave else "valore"
        elif c in "{[":
            pila.append(c); attende_chiave = c == "{"
        elif c in "}]":
            if pila:
                pila.pop()
            attende_chiave = False
        elif c == ":":
            attende_chiave = False
        elif c == ",":
            j = i + 1
            while j < n and s[j] in _SPAZI:
                j += 1
            if j < n and s[j] in "}]":
                correzioni["virgole_finali"] += 1; i += 1; continue
            attende_chiave = bool(pila) and pila[-1] == "{"
        out.append(c)
        i += 1
    descrizione = []
    if correzioni["virgolette"]:
        descrizione.append(f"{correzioni['virgolette']} virgolette dentro i testi precedute da \\")
    if correzioni["a_capo"]:
        descrizione.append(f"{correzioni['a_capo']} a capo o tabulazioni dentro i testi")
    if correzioni["virgole_finali"]:
        descrizione.append(f"{correzioni['virgole_finali']} virgole finali tolte")
    return "".join(out), descrizione


def _contesto(testo, posizione, ampiezza=60):
    pezzo = testo[max(0, posizione - ampiezza):posizione + ampiezza].replace("\n", " ")
    return f"«…{pezzo}…»"


def estrai_json(testo):
    """Prende l'oggetto JSON della risposta, anche se il modello lo racchiude in un blocco di codice.

    Restituisce (dati, correzioni): se il JSON non è valido prova a ripararlo e in correzioni
    elenca che cosa ha corretto. Se non ci riesce solleva ValueError con il punto dell'errore.
    """
    trovato = re.search(r"\{.*\}", testo, re.S)
    if not trovato:
        raise ValueError("nella risposta del modello non c'è un oggetto JSON")
    blocco = trovato.group(0)
    try:
        return json.loads(blocco), []
    except json.JSONDecodeError as originale:
        riparato, correzioni = ripara_json(blocco)
        try:
            return json.loads(riparato), correzioni
        except json.JSONDecodeError:
            raise ValueError(f"{originale.msg}, riga {originale.lineno} colonna {originale.colno}, "
                             f"vicino a {_contesto(blocco, originale.pos)}")
