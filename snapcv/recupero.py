"""Recupero delle risposte che l'app non riesce a leggere, senza richiamare il modello (29/12/2026).

Vale SOLO per le esecuzioni con Gemma (ammesso()): l'errore della chiave del codice scritta male è di Gemma 4;
le esecuzioni degli altri modelli si leggono come prima.

Si usa solo quando la lettura normale (util.estrai_json + cf.leggi_risposta) fallisce. Regole, deterministiche e
uguali per tutti i modelli; nessun contenuto viene inventato e nessuna sotto-categoria viene aggiunta:

1. Chiave del codice scritta male. Corretta in "codice" solo se, tutte insieme:
   - è la prima chiave di un oggetto che apre una sotto-categoria (subito dopo «{»);
   - inizia con «cod» (es. "codcode", "codico", "codिको") e non è "codice";
   - il suo valore è il codice di una sotto-categoria del catalogo (es. "2.4");
   - quella sotto-categoria non compare già con la chiave "codice" giusta, cioè è proprio quella che la lettura
     normale segnala come mancante.
   Altre chiavi che iniziano con «cod» (es. "codiceLetto", che i modelli citano nelle evidenze) non si toccano.
2. Elenco degli elementi chiuso troppo presto: «}]}, {"scu"…» (o «}], {"scu"…») diventa «}, {"scu"…», così gli
   elementi che seguono restano nella loro sotto-categoria invece di essere persi.
3. Parentesi: la risposta si divide nei blocchi delle sotto-categorie; in ogni blocco si tolgono le parentesi di
   chiusura che non corrispondono al contenitore aperto e si ricalcolano quelle finali. Il testo dopo la chiusura
   dell'oggetto della sotto-categoria (es. un campo "note") si scarta, come già fa la lettura normale.
4. Poi la lettura normale dell'app (cf.leggi_risposta), senza cambiamenti: una sotto-categoria davvero mancante o
   ripetuta resta un errore.
Ogni correzione è elencata e salvata in esecuzione.json («risposta_recuperata»).
"""
import collections
import json
import re

from .catalogo import SOTTOCATEGORIE
from .util import estrai_json, ripara_json

CODICI = [c for c, _ in SOTTOCATEGORIE]
# un oggetto che si apre con una chiave e il codice di una sotto-categoria come valore
_APERTURA = re.compile(r'\{\s*"([^"\\]{1,30})"\s*:\s*"(\d\.\d)[^"\\]{0,80}"')
_ELENCO_CHIUSO_PRESTO = re.compile(r'\}\s*\]\s*\}?\s*,\s*(?=\{\s*"scu"\s*:)')
_CHIUDE = {"}": "{", "]": "["}


class NonRecuperabile(ValueError):
    pass


def _chiave_ammessa(chiave, codice, giusti):
    if chiave == "codice":
        return True
    return chiave.lower().startswith("cod") and codice in CODICI and codice not in giusti


def _parentesi(s):
    """Numero di parentesi fuori dalle stringhe."""
    n, dentro, i = 0, False, 0
    while i < len(s):
        c = s[i]
        if dentro:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                dentro = False
        elif c == '"':
            dentro = True
        elif c in "{}[]":
            n += 1
        i += 1
    return n


def _bilancia(s):
    """(testo, parentesi tolte, caratteri scartati dopo la chiusura dell'oggetto)."""
    out, pila, dentro, i, tolte = [], [], False, 0, 0
    while i < len(s):
        c = s[i]
        if dentro:
            if c == "\\" and i + 1 < len(s):
                out.append(s[i:i + 2])
                i += 2
                continue
            if c == '"':
                dentro = False
            out.append(c)
            i += 1
            continue
        if c == '"':
            dentro = True
        elif c in "{[":
            pila.append(c)
        elif c in "}]":
            if pila and pila[-1] == _CHIUDE[c]:
                pila.pop()
                if not pila:
                    out.append(c)
                    return "".join(out), tolte, len(s[i + 1:].strip(" \n\r\t,"))
            else:
                tolte += 1
                i += 1
                continue
        out.append(c)
        i += 1
    testo = "".join(out).rstrip().rstrip(",")
    return testo + "".join("}" if p == "{" else "]" for p in reversed(pila)), tolte, 0


def recupera(testo):
    """Il dizionario {"sottocategorie": [...]} ricostruito dalla risposta e l'elenco delle correzioni.
    Solleva NonRecuperabile se un blocco resta illeggibile."""
    testo, riaperti = _ELENCO_CHIUSO_PRESTO.subn("},\n    ", testo)
    aperture = [(m.start(), m.group(1), m.group(2)) for m in _APERTURA.finditer(testo)]
    giusti = {codice for _, chiave, codice in aperture if chiave == "codice"}
    blocchi = [(a, chiave, codice) for a, chiave, codice in aperture if _chiave_ammessa(chiave, codice, giusti)]
    if not blocchi:
        raise NonRecuperabile("nessuna sotto-categoria riconoscibile")
    voci, note, chiavi = [], collections.Counter(), []
    for k, (a, chiave, codice) in enumerate(blocchi):
        b = blocchi[k + 1][0] if k + 1 < len(blocchi) else len(testo)
        originale = testo[a:b]
        fine = max(originale.rfind("}"), originale.rfind("]"))
        pezzo = re.sub(r"[\]\}\s,]*\Z", "", originale[:fine + 1])   # le chiusure finali si ricalcolano
        pezzo = ripara_json(pezzo)[0]
        pezzo, tolte, scartati = _bilancia(pezzo)
        try:
            voce = json.loads(pezzo)
        except json.JSONDecodeError as e:
            raise NonRecuperabile(f"il blocco della sotto-categoria {codice} resta illeggibile ({e.msg})")
        if chiave != "codice":
            voce = {"codice": voce.pop(chiave), **voce}
            chiavi.append(f"«{chiave}» → «codice» ({codice})")
        diff = abs(_parentesi(originale) - _parentesi(pezzo) - (2 if k + 1 == len(blocchi) else 0))
        note["parentesi"] += max(diff, tolte)
        if scartati:
            note["scartati"] += scartati
        voci.append(voce)
    correzioni = []
    if chiavi:
        correzioni.append("chiave del codice scritta male: " + ", ".join(chiavi))
    if riaperti:
        correzioni.append(f"elenco degli elementi chiuso troppo presto e riaperto {riaperti} "
                          f"{'volta' if riaperti == 1 else 'volte'}")
    if note["parentesi"]:
        correzioni.append(f"parentesi corrette nei blocchi delle sotto-categorie ({note['parentesi']})")
    if note["scartati"]:
        correzioni.append(f"{note['scartati']} caratteri dopo la chiusura di una sotto-categoria ignorati")
    if not correzioni:
        correzioni.append("parentesi riordinate nei blocchi delle sotto-categorie")
    return {"sottocategorie": voci}, correzioni


def ammesso(config_o_voce):
    """True per le esecuzioni (config) o le voci di modelli.json di Gemma."""
    d = config_o_voce or {}
    nomi = [d.get("modello"), d.get("id"), (d.get("modello_config") or {}).get("modello")]
    return any("gemma" in str(n).lower() for n in nomi if n)


def leggi(testo, leggi_risposta):
    """(dati, conteggio, correzioni_json, recupero): la lettura normale e, solo se fallisce, il recupero.
    recupero è None se non è servito. Se anche il recupero fallisce solleva l'errore della lettura normale."""
    try:
        dati, correzioni = estrai_json(testo)
        return dati, leggi_risposta(dati), correzioni, None
    except ValueError as errore:
        normale = errore
    try:
        dati, recupero = recupera(testo)
        return dati, leggi_risposta(dati), [], recupero
    except ValueError:
        raise normale
