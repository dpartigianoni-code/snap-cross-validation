"""Manuale SNAP ridotto usato dal prompt: manuale/manuale_ridotto.txt (Parte 1 Capitolo 5 e Parte 2 dell'APM v2.4,
IFPUG, licenza CC BY-NC-SA 3.0), informazioni in manuale/manuale_ridotto.json.

La sua impronta (sha1) è salvata in ogni esecuzione: se il file cambia, le esecuzioni esistenti non si possono più
riprendere."""
import hashlib
import json
import os

from . import RADICE

CARTELLA = os.path.join(RADICE, "manuale")
FILE_TESTO = os.path.join(CARTELLA, "manuale_ridotto.txt")
FILE_INFO = os.path.join(CARTELLA, "manuale_ridotto.json")


def testo():
    if not os.path.exists(FILE_TESTO):
        return ""
    with open(FILE_TESTO, encoding="utf-8") as f:
        return f.read()


def stato():
    t = testo()
    if not t:
        return {"presente": False, "file": os.path.basename(FILE_TESTO)}
    info = {}
    if os.path.exists(FILE_INFO):
        with open(FILE_INFO, encoding="utf-8") as f:
            info = json.load(f)
    return {"presente": True, "nome": info.get("nome", os.path.basename(FILE_TESTO)), "caricato": info.get("caricato", ""),
            "caratteri": len(t), "sha1": hashlib.sha1(t.encode("utf-8")).hexdigest(), "file": os.path.basename(FILE_TESTO)}
