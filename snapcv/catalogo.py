"""Sotto-categorie SNAP e formule dell'APM v2.4 usate per ricalcolare complessità e SP."""

CATEGORIE = {
    "1": "Data Operations",
    "2": "Interface Design",
    "3": "Technical Environment",
    "4": "Architecture",
}

SOTTOCATEGORIE = [
    ("1.1", "Data Entry Validation"),
    ("1.2", "Logical and Mathematical Operations"),
    ("1.3", "Data Formatting"),
    ("1.4", "Internal Data Movements"),
    ("1.5", "Delivering Added Value to Users by Data Configuration"),
    ("2.1", "User Interfaces"),
    ("2.2", "Help Methods"),
    ("2.3", "Multiple Input Methods"),
    ("2.4", "Multiple Output Methods"),
    ("3.1", "Multiple Platforms"),
    ("3.2", "Database Technology"),
    ("3.3", "Batch Processes"),
    ("4.1", "Component Based Software"),
    ("4.2", "Multiple Input / Output Interfaces"),
]
NOMI = dict(SOTTOCATEGORIE)


def ordine(codice):
    try:
        return [int(x) for x in codice.split(".")]
    except ValueError:
        return [99, 99]


def fascia(valore, limiti):
    """limiti = (massimo Bassa, massimo Media); oltre è Alta."""
    if valore <= limiti[0]:
        return "Bassa"
    if valore <= limiti[1]:
        return "Media"
    return "Alta"


def per_fascia(livello, costanti, moltiplicatore):
    return {"Bassa": costanti[0], "Media": costanti[1], "Alta": costanti[2]}[livello] * moltiplicatore


def complessita_ftr_db(ret, det):
    colonna = 0 if det <= 19 else (1 if det <= 50 else 2)
    if ret <= 1:
        riga = ("Bassa", "Bassa", "Media")
    elif ret <= 5:
        riga = ("Bassa", "Media", "Alta")
    else:
        riga = ("Media", "Alta", "Alta")
    return riga[colonna]


def ricalcola(codice, p):
    """Restituisce (complessità, SP) secondo l'APM v2.4; SP None se non definito.

    Solleva KeyError, TypeError o ValueError se mancano parametri o hanno valori non validi.
    """
    if codice == "1.1":
        c = fascia(p["livelli_annidamento"], (2, 5))
        return c, per_fascia(c, (2, 3, 4), p["DET"])
    if codice == "1.2":
        c = fascia(p["FTR"], (3, 9))
        cost = {"Logico": (4, 6, 10), "Matematico": (3, 4, 7)}[p["tipo_ep"]]
        return c, per_fascia(c, cost, p["DET"])
    if codice == "1.3":
        c = p["trasformazione"]
        return c, per_fascia(c, (2, 3, 5), p["DET"])
    if codice == "1.4":
        c = fascia(p["FTR"], (3, 9))
        return c, per_fascia(c, (4, 6, 10), p["DET"])
    if codice == "1.5":
        c = fascia(p["record"], (10, 29))
        return c, per_fascia(c, (6, 8, 12), p["attributi"])
    if codice == "2.1":
        c = fascia(p["proprieta"], (9, 15))
        return c, per_fascia(c, (2, 3, 4), p["elementi_ui"])
    if codice == "2.2":
        return None, p["help_object"] / 16 + (2 if p["screenshot"] else 0)
    if codice == "2.3":
        c = fascia(p["DET"], (4, 15))
        return c, per_fascia(c, (3, 4, 6), p["metodi_aggiuntivi"])
    if codice == "2.4":
        c = fascia(p["DET"], (5, 19))
        return c, per_fascia(c, (3, 4, 6), p["metodi_aggiuntivi"])
    if codice == "3.1":
        n, cat = p["piattaforme"], p["categoria_piattaforme"]
        if n < 2:
            return None, 0
        if cat not in (1, 2, 3):
            return None, None  # piattaforme hardware: valori non definiti dall'APM
        tabella = {1: (20, 30, 40), 2: (40, 60, 80), 3: (10, 20, 30)}[cat]
        return None, tabella[min(n, 4) - 2]
    if codice == "3.2":
        c = complessita_ftr_db(p["RET"], p["DET"])
        return c, per_fascia(c, (6, 9, 12), p["modifiche"])
    if codice == "3.3":
        c = fascia(p["FTR"], (3, 9))
        return c, per_fascia(c, (4, 6, 10), p["DET"])
    if codice == "4.1":
        k = {"In-house": 3, "Terze parti": 4}[p["tipo_componente"]]
        return None, k * p["componenti"]
    if codice == "4.2":
        c = fascia(p["DET"], (5, 19))
        return c, per_fascia(c, (3, 4, 6), p["interfacce_aggiuntive"])
    raise ValueError(f"sotto-categoria sconosciuta: {codice}")
