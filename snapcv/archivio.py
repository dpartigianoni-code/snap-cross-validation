"""Progetti da stimare, nella cartella dati/progetti/<id>/.

  progetto.json            nome, tipo di sviluppo (MEV o SVIL), confine, processi elementari, partizioni per fase,
                           scelta sui file di test, esclusione dalla scelta del Conteggio per fase (escluso_cf),
                           documenti caricati (nome originale, data, caratteri, impronta)
  documenti/<tipo>.txt     testo di proposta (Proposal), requisiti (Requirements) e design (Design)
  documenti/codice/        file di codice (Construction)
  esperto.json             gli SP dell'esperto per fase e sotto-categoria, con totale e note

Il formato è lo stesso dell'applicazione «Conteggio SNAP», da cui sono stati copiati i progetti esistenti.
"""
import os
import re
import shutil
import threading

from . import FASI, RADICE
from .catalogo import NOMI
from .documenti import elenco_codice, percorso_sicuro, raccogli_codice
from .util import ErroreArchivio, adesso, leggi_json as _leggi_json, scrivi_json as _scrivi_json, sha1 as _sha1

CARTELLA_DATI = os.path.join(RADICE, "dati", "progetti")
TIPI_TESTO = ("proposta", "requisiti", "design")
# tipo di sviluppo indicato dall'utente: serve solo a leggere i risultati per gruppo (non entra nei prompt)
TIPI_SVILUPPO = {"SVIL": "Nuovo sviluppo", "MEV": "Modifica evolutiva"}
_blocco = threading.Lock()


def _cartella(pid):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", pid or ""):
        raise ErroreArchivio("progetto non valido")
    cartella = os.path.join(CARTELLA_DATI, pid)
    if not os.path.isdir(cartella):
        raise ErroreArchivio("progetto non trovato")
    return cartella


def _controlla_fase(fase):
    if fase not in FASI:
        raise ErroreArchivio(f"fase non valida: {fase}")


def nuovo_progetto_vuoto(pid, nome):
    return {
        "id": pid, "nome": nome, "creato": adesso(), "modificato": adesso(),
        "tipo_sviluppo": "", "confine": "", "processi": "",
        "partizioni": {"Proposal": "non ancora definite", "Requirements": "non ancora definite",
                       "Design": "", "Construction": ""},
        "includi_test": False,
        "documenti": {},
    }


def tipo_sviluppo(dati):
    tipo = (dati or {}).get("tipo_sviluppo") or ""
    return tipo if tipo in TIPI_SVILUPPO else ""


def elenco():
    os.makedirs(CARTELLA_DATI, exist_ok=True)
    progetti = []
    for pid in sorted(os.listdir(CARTELLA_DATI)):
        dati = _leggi_json(os.path.join(CARTELLA_DATI, pid, "progetto.json"))
        if not dati:
            continue
        esperto = leggi_esperto(pid)
        progetti.append({"id": pid, "nome": dati["nome"], "tipo_sviluppo": tipo_sviluppo(dati),
                         "modificato": dati.get("modificato"), "escluso_cf": bool(dati.get("escluso_cf")),
                         "documenti": {t: t in dati.get("documenti", {}) for t in (*TIPI_TESTO, "codice")},
                         "esperto": {f: esperto.get(f, {}).get("totale_effettivo") for f in FASI}})
    return sorted(progetti, key=lambda p: p["nome"].lower())


def crea(nome, copia_da=None):
    nome = (nome or "").strip()
    if not nome:
        raise ErroreArchivio("scrivi un nome per il progetto")
    if len(nome) > 80:
        raise ErroreArchivio("il nome è troppo lungo (massimo 80 caratteri)")
    with _blocco:
        if any(p["nome"].lower() == nome.lower() for p in elenco()):
            raise ErroreArchivio(f"esiste già un progetto chiamato «{nome}»: scegli un altro nome")
        base = re.sub(r"[^A-Za-z0-9_-]+", "-", nome).strip("-")[:40] or "progetto"
        pid, n = base, 2
        while os.path.exists(os.path.join(CARTELLA_DATI, pid)):
            pid, n = f"{base}-{n}", n + 1
        cartella = os.path.join(CARTELLA_DATI, pid)
        if copia_da:
            origine = _cartella(copia_da)
            os.makedirs(cartella)
            if os.path.isdir(os.path.join(origine, "documenti")):
                shutil.copytree(os.path.join(origine, "documenti"), os.path.join(cartella, "documenti"))
            if os.path.exists(os.path.join(origine, "esperto.json")):
                shutil.copy(os.path.join(origine, "esperto.json"), os.path.join(cartella, "esperto.json"))
            dati = _leggi_json(os.path.join(origine, "progetto.json"))
            dati.update({"id": pid, "nome": nome, "creato": adesso(), "modificato": adesso()})
            dati.pop("escluso_cf", None)   # la copia è un progetto nuovo: disponibile nel Conteggio per fase
        else:
            os.makedirs(os.path.join(cartella, "documenti"))
            dati = nuovo_progetto_vuoto(pid, nome)
        _scrivi_json(os.path.join(cartella, "progetto.json"), dati)
    return dati


def leggi(pid):
    dati = _leggi_json(os.path.join(_cartella(pid), "progetto.json"))
    dati["tipo_sviluppo"] = tipo_sviluppo(dati)
    dati.setdefault("partizioni", {})
    for f in FASI:
        dati["partizioni"].setdefault(f, "")
    dati.setdefault("documenti", {})
    return dati


def aggiorna(pid, campi):
    with _blocco:
        percorso = os.path.join(_cartella(pid), "progetto.json")
        dati = _leggi_json(percorso)
        if "nome" in campi:
            nome = str(campi["nome"] or "").strip()
            if not nome or len(nome) > 80:
                raise ErroreArchivio("scrivi un nome di massimo 80 caratteri")
            if any(p["nome"].lower() == nome.lower() and p["id"] != pid for p in elenco()):
                raise ErroreArchivio(f"esiste già un progetto chiamato «{nome}»")
            dati["nome"] = nome
        for chiave in ("confine", "processi"):
            if chiave in campi:
                dati[chiave] = str(campi[chiave])
        if "includi_test" in campi:
            dati["includi_test"] = bool(campi["includi_test"])
        if "escluso_cf" in campi:
            # non entra nelle richieste né nelle istantanee: toglie solo il progetto dalla scelta del Conteggio per fase
            dati["escluso_cf"] = bool(campi["escluso_cf"])
        if "tipo_sviluppo" in campi:
            tipo = campi["tipo_sviluppo"] or ""
            if tipo not in TIPI_SVILUPPO and tipo != "":
                raise ErroreArchivio("tipo di sviluppo non valido: MEV, SVIL o nessuno")
            dati["tipo_sviluppo"] = tipo
        if "partizioni" in campi:
            dati.setdefault("partizioni", {})
            for fase, valore in (campi["partizioni"] or {}).items():
                _controlla_fase(fase)
                dati["partizioni"][fase] = str(valore)
        dati["modificato"] = adesso()
        _scrivi_json(percorso, dati)
    return leggi(pid)


def elimina(pid):
    shutil.rmtree(_cartella(pid))


# --- documenti ---------------------------------------------------------------------------------

def salva_documento(pid, tipo, nome_originale, testo):
    if tipo not in TIPI_TESTO:
        raise ErroreArchivio(f"documento non valido: {tipo}")
    cartella = _cartella(pid)
    os.makedirs(os.path.join(cartella, "documenti"), exist_ok=True)
    with open(os.path.join(cartella, "documenti", tipo + ".txt"), "w", encoding="utf-8") as f:
        f.write(testo)
    with _blocco:
        percorso = os.path.join(cartella, "progetto.json")
        dati = _leggi_json(percorso)
        dati.setdefault("documenti", {})[tipo] = {"nome_originale": nome_originale, "caricato": adesso(),
                                                  "caratteri": len(testo), "sha1": _sha1(testo)}
        dati["modificato"] = adesso()
        _scrivi_json(percorso, dati)


def testo_documento(pid, tipo):
    percorso = os.path.join(_cartella(pid), "documenti", tipo + ".txt")
    if not os.path.exists(percorso):
        return ""
    with open(percorso, encoding="utf-8") as f:
        return f.read()


def cartella_codice(pid):
    return os.path.join(_cartella(pid), "documenti", "codice")


def salva_codice(pid, file, origine):
    """file: coppie (percorso relativo, contenuto in byte). Sostituisce il codice caricato prima."""
    radice = cartella_codice(pid)
    nuova = radice + ".nuovo"
    shutil.rmtree(nuova, ignore_errors=True)
    os.makedirs(nuova)
    n = 0
    for relativo, contenuto in file:
        destinazione = percorso_sicuro(nuova, relativo)
        os.makedirs(os.path.dirname(destinazione), exist_ok=True)
        with open(destinazione, "wb") as f:
            f.write(contenuto)
        n += 1
    if n == 0:
        shutil.rmtree(nuova, ignore_errors=True)
        raise ErroreArchivio("nessun file di codice riconosciuto (controlla le estensioni ammesse)")
    shutil.rmtree(radice, ignore_errors=True)
    os.replace(nuova, radice)
    aggiorna_impronta_codice(pid, origine)


def aggiorna_impronta_codice(pid, origine=None):
    radice = cartella_codice(pid)
    with _blocco:
        percorso = os.path.join(_cartella(pid), "progetto.json")
        dati = _leggi_json(percorso)
        dati.setdefault("documenti", {})
        if not os.path.isdir(radice):
            dati["documenti"].pop("codice", None)
        else:
            testo, inclusi, _ = raccogli_codice(radice, includi_test=True)
            precedente = dati["documenti"].get("codice", {})
            dati["documenti"]["codice"] = {
                "nome_originale": origine or precedente.get("nome_originale", ""),
                "caricato": adesso() if origine else precedente.get("caricato", adesso()),
                "file": len(inclusi), "caratteri": len(testo), "sha1": _sha1(testo)}
        dati["modificato"] = adesso()
        _scrivi_json(percorso, dati)


def elimina_documento(pid, tipo):
    cartella = _cartella(pid)
    if tipo == "codice":
        shutil.rmtree(cartella_codice(pid), ignore_errors=True)
    elif tipo in TIPI_TESTO:
        percorso = os.path.join(cartella, "documenti", tipo + ".txt")
        if os.path.exists(percorso):
            os.remove(percorso)
    else:
        raise ErroreArchivio(f"documento non valido: {tipo}")
    with _blocco:
        percorso = os.path.join(cartella, "progetto.json")
        dati = _leggi_json(percorso)
        dati.setdefault("documenti", {}).pop(tipo, None)
        dati["modificato"] = adesso()
        _scrivi_json(percorso, dati)


def info_codice(pid, includi_test):
    return elenco_codice(cartella_codice(pid), includi_test)


# --- esperto -----------------------------------------------------------------------------------

def totali_esperto(voce):
    """Aggiunge a una voce dell'esperto il totale effettivo: la somma delle sotto-categorie se ce ne sono,
    altrimenti il totale scritto a mano."""
    valori = [v for v in (voce.get("sottocategorie") or {}).values() if isinstance(v, (int, float))]
    voce["totale_effettivo"] = sum(valori) if valori else voce.get("totale")
    voce["per_sottocategoria"] = bool(valori)
    return voce


def leggi_esperto(pid):
    esperto = _leggi_json(os.path.join(_cartella(pid), "esperto.json"), {})
    for voce in esperto.values():
        totali_esperto(voce)
    return esperto


def _numero(valore, campo):
    if valore in (None, ""):
        return None
    try:
        n = float(str(valore).replace(",", "."))
    except ValueError:
        raise ErroreArchivio(f"{campo}: «{valore}» non è un numero")
    if n < 0:
        raise ErroreArchivio(f"{campo}: il valore non può essere negativo")
    return int(n) if n.is_integer() else n


def salva_esperto(pid, fase, dati):
    """SP per sotto-categoria, totale e note dell'esperto in una fase. Una fase rimasta vuota si toglie."""
    _controlla_fase(fase)
    with _blocco:
        percorso = os.path.join(_cartella(pid), "esperto.json")
        esperto = _leggi_json(percorso, {})
        voce = esperto.get(fase, {"sottocategorie": {}, "totale": None, "note": ""})
        voce.setdefault("sottocategorie", {})
        for codice, valore in (dati.get("sottocategorie") or {}).items():
            if codice not in NOMI:
                raise ErroreArchivio(f"sotto-categoria non valida: {codice}")
            n = _numero(valore, codice)
            if n is None:
                voce["sottocategorie"].pop(codice, None)
            else:
                voce["sottocategorie"][codice] = n
        if "totale" in dati:
            voce["totale"] = _numero(dati["totale"], "totale")
        if "note" in dati:
            voce["note"] = str(dati["note"] or "")
        voce["aggiornato"] = adesso()
        if not voce["sottocategorie"] and voce.get("totale") is None and not voce.get("note", "").strip():
            esperto.pop(fase, None)
        else:
            esperto[fase] = voce
        _scrivi_json(percorso, esperto)
    return leggi_esperto(pid)
