"""Conteggio per fase con cross-validation: per ogni sotto-categoria, gli elementi e i parametri che l'esperto conterà
nel software finale del progetto, dai soli documenti della fase. Il modello restituisce elementi e parametri; gli SP li
calcola l'applicazione con le tabelle dell'APM 2.4 (catalogo.ricalcola). Istruzioni in
prompt/cv_conteggio_fasi.txt. Il modello LLM si sceglie tra quelli di modelli.json (vedi snapcv/modelli.py); la
chiamata la fa il client del suo provider (snapcv/client).

Ogni progetto da stimare, a turno, è il progetto da contare; i progetti dello storico (esempi) si scelgono a parte e
possono essere anche progetti che non si stimano. Concorrenti:
- esperto della stessa fase (Proposal, Requirements, Design; in Construction è il riferimento), senza chiamate;
- regola base, senza chiamate: per sotto-categoria la mediana degli SP finali dei progetti dello storico;
- modello, in una o più varianti (scelte alla creazione, dal 02/12/2026):
  "senza"          senza esempi;
  "con"            con esempi: gli altri progetti dello storico, con i documenti della stessa fase (in Construction
                   fino al Design, senza codice) e gli SP finali dell'esperto per sotto-categoria;
  "senza-esperto"  come "senza", più gli SP finali dell'esperto, per sotto-categoria, del progetto da contare
                   (blocco <risultato_esperto>, testo in prompt/risultato_esperto.txt);
  "con-esperto"    come "con", più gli SP finali dell'esperto del progetto da contare;
  "senza-esempi-esperto-fase", "con-esempi-esperto-fase" (dal 29/12/2026)  come "senza-esperto" e "con-esperto", ma
                   al posto degli SP finali ci sono gli SP stimati dall'esperto nella fase da stimare (testo in
                   prompt/stima_esperto_fase.txt). In Construction la stima della fase è il valore finale.
Le esecuzioni create prima hanno le varianti "senza" e "con".

Istruzioni: un file di prompt/ con i marcatori <esempi>, <progetto>, <domanda> (predefinito cv_conteggio_fasi.txt,
quello delle esecuzioni precedenti). Il manuale ridotto entra nella richiesta solo se le istruzioni hanno il
segnaposto {MANUALE_SNAP}.

Fasi: Proposal, Requirements, Design, Construction (documenti fino alla fase; in Construction anche il codice, solo del
progetto da contare). Confine e processi elementari uguali in tutte le fasi; partizioni della fase (per gli esempi in
Construction, quelle del Design).

Per ogni risposta l'app calcola due misure:
- SP documentati: ai parametri marcati "stimati" o null applica la regola minima (fascia minima per i parametri di
  fascia, 1 per i moltiplicatori);
- SP stimati: usa i valori del modello (null → regola minima).

Archivio in dati/cf/<id>/:
  config.json      nome, progetti (da contare), esempi (storico: progetti usati come esempi e per la regola base),
                   fasi, ripetizioni, varianti, modello (id in modelli.json), effort, modello_config (provider,
                   modello, endpoint e parametri al momento della creazione; assente nelle esecuzioni
                   dell'applicazione precedente), istruzioni (file in prompt/), manuale ("ridotto" o null),
                   impronte dei testi comuni (istruzioni, manuale se usato, blocchi del risultato finale e della
                   stima nella fase dell'esperto se usati), creazione
  istantanea.json  per progetto: nome, SP finali (Construction), SP dell'esperto per fase, confine, processi,
                   partizioni per fase, impronte dei documenti e del codice
  celle/<cella>/   se riuscita: prompt.txt, risposta_grezza.txt, risposta.json, conteggio.json, esecuzione.json;
                   tentativi/<n>/ ogni tentativo non riuscito
Cella: r<n>__<progetto>__<fase>__<variante>.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import statistics
import threading
from datetime import datetime

from . import NOMI_DOCUMENTI, RADICE, archivio, manuale, modelli, recupero
from .catalogo import NOMI, SOTTOCATEGORIE, ricalcola
from .documenti import elenco_codice, raccogli_codice
from .util import ErroreArchivio, leggi_json, scrivi_json
CARTELLA = os.path.join(RADICE, "dati", "cf")
CARTELLA_PROMPT = os.path.join(RADICE, "prompt")
ISTRUZIONI_PREDEFINITE = "cv_conteggio_fasi.txt"
FILE_MODELLO = os.path.join(CARTELLA_PROMPT, ISTRUZIONI_PREDEFINITE)
FILE_ESPERTO = os.path.join(CARTELLA_PROMPT, "risultato_esperto.txt")
FILE_ESPERTO_FASE = os.path.join(CARTELLA_PROMPT, "stima_esperto_fase.txt")
SEGNAPOSTO_MANUALE = "{MANUALE_SNAP}"
SEGNAPOSTO_ESPERTO = "{RISULTATO_ESPERTO}"
SEGNAPOSTO_ESPERTO_FASE = "{STIMA_ESPERTO_FASE}"
SEGNAPOSTO_FASE = "{FASE}"
FILE_BLOCCHI_ESPERTO = (os.path.basename(FILE_ESPERTO), os.path.basename(FILE_ESPERTO_FASE))   # non sono istruzioni
MANUALE = "ridotto"
FASI = ("Proposal", "Requirements", "Design", "Construction")
FASE_FINALE = "Construction"
FASI_ESPERTO = ("Proposal", "Requirements", "Design")   # in Construction l'esperto è il riferimento
DOCUMENTI_FASE = {"Proposal": ("proposta",), "Requirements": ("proposta", "requisiti"),
                  "Design": ("proposta", "requisiti", "design"),
                  "Construction": ("proposta", "requisiti", "design", "codice")}
TIPI_TESTO = ("proposta", "requisiti", "design")
FASE_ESEMPI = {"Proposal": "Proposal", "Requirements": "Requirements", "Design": "Design", "Construction": "Design"}
# varianti del modello, nell'ordine di presentazione; le celle di un progetto partono nell'ordine di ORDINE_ESECUZIONE,
# così ogni variante riusa il prefisso più lungo della precedente (istruzioni, esempi, progetto) nella cache del servizio
VARIANTI_ESPERTO_FASE = ("senza-esempi-esperto-fase", "con-esempi-esperto-fase")
VARIANTI = ("senza", "con", "senza-esperto", "con-esperto") + VARIANTI_ESPERTO_FASE
VARIANTI_PREDEFINITE = ("senza", "con")
ORDINE_ESECUZIONE = ("senza", "senza-esperto", "senza-esempi-esperto-fase", "con", "con-esperto", "con-esempi-esperto-fase")
NOMI_VARIANTI = {"senza": "Modello senza esempi", "con": "Modello con esempi",
                 "senza-esperto": "Modello senza esempi, con il finale dell'esperto",
                 "con-esperto": "Modello con esempi e con il finale dell'esperto",
                 "senza-esempi-esperto-fase": "Modello senza esempi, con l'esperto nella fase",
                 "con-esempi-esperto-fase": "Modello con esempi e con l'esperto nella fase"}
CODICI = [c for c, _ in SOTTOCATEGORIE]
MIN_PROGETTI = 1
MIN_ESEMPI = 1
RIPETIZIONI_MAX = 20
RIPETIZIONI_PREDEFINITE = 10
MAX_TENTATIVI = 3
MARCATORI = ("<esempi>", "<progetto>", "<domanda>")
SEGNAPOSTI = (("{MANUALE_SNAP}",), ("{ESEMPI}",), ("{PROGETTO}",), ("{DOMANDA}",))
FILE_CELLA = ("prompt.txt", "ragionamento.txt", "risposta_grezza.txt", "risposta.json", "conteggio.json", "esecuzione.json")
MISURE = ("documentati", "stimati")
NOMI_MISURE = {"documentati": "SP documentati", "stimati": "SP stimati"}
TITOLO_SP_ESEMPI = "SNAP POINT CONTATI DALL'ESPERTO NEL SOFTWARE FINALE"
TITOLO_SP_PROGETTO = "RISULTATO FINALE DELL'ESPERTO PER IL PROGETTO DA CONTARE"
INIZIO_TITOLO_FASE = "STIMA DELL'ESPERTO NELLA FASE "
_blocco = threading.Lock()


def con_esempi(variante):
    return variante in ("con", "con-esperto", "con-esempi-esperto-fase")


def con_esperto(variante):
    """Varianti con gli SP finali dell'esperto del progetto da contare."""
    return variante in ("senza-esperto", "con-esperto")


def con_esperto_fase(variante):
    """Varianti con gli SP stimati dall'esperto, per il progetto da contare, nella fase da stimare."""
    return variante in VARIANTI_ESPERTO_FASE


def varianti_di(config):
    """Le varianti dell'esecuzione, nell'ordine di presentazione."""
    scelte = config.get("varianti") or VARIANTI_PREDEFINITE
    return [v for v in VARIANTI if v in scelte]


def nome_breve_variante(variante):
    return NOMI_VARIANTI[variante].replace("Modello ", "")


def adesso():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _sha1(testo):
    return hashlib.sha1((testo or "").encode("utf-8")).hexdigest()


def etichetta_esempio(indice):
    return "Esempio " + (chr(65 + indice) if indice < 26 else str(indice + 1))


def voce_modello(config):
    """La voce di modelli.json del modello dell'esecuzione."""
    return modelli.trova(config["modello"])


def prezzi(config):
    """USD per milione di token, dalla voce attuale di modelli.json (servono solo a stimare i costi)."""
    try:
        return dict(voce_modello(config)["prezzi"])
    except ErroreArchivio:
        return dict(config.get("prezzi") or modelli.PREZZI_ZERO)


def cambiamenti_modello(config):
    """Differenze tra il modello usato alla creazione e la voce attuale di modelli.json."""
    try:
        attuale = modelli.riproducibile(voce_modello(config))
    except ErroreArchivio as e:
        return [str(e)]
    usato = modelli.del_config(config)
    nomi = {"provider": "provider", "modello": "nome del modello", "endpoint": "endpoint", "parametri": "parametri"}
    diversi = [nomi[k] for k in modelli.CAMPI_RIPRODUCIBILI if attuale.get(k) != usato.get(k)]
    return [f"modello {config['modello']} in modelli.json: {', '.join(diversi)}"] if diversi else []


# --- parametri, regola minima e calcolo degli SP ------------------------------------------------------
# Per ogni sotto-categoria: chiave → (tipo, valore della regola minima). Tipi: "int" (intero ≥ 0), "enum" (valori
# ammessi), "bool", "lista" (3.2 modifiche: tipi da 1 a 6). La regola minima dà la fascia più bassa ai parametri di
# fascia e 1 ai moltiplicatori; ai parametri di tipo il valore con gli SP più bassi (1.2 "Matematico", 1.3 "Bassa",
# 3.1 categoria 3 dei browser con 2 piattaforme, 4.1 "In-house"), così gli SP documentati restano un minimo.
ENUM = {
    "tipo_ep": {"logico": "Logico", "matematico": "Matematico"},
    "trasformazione": {"bassa": "Bassa", "media": "Media", "alta": "Alta"},
    "categoria_piattaforme": {"1": 1, "2": 2, "3": 3},
    "tipo_componente": {"in-house": "In-house", "inhouse": "In-house", "in house": "In-house", "interno": "In-house",
                        "terze parti": "Terze parti", "terze-parti": "Terze parti", "third party": "Terze parti",
                        "third-party": "Terze parti"},
    "direzione": {"input": "input", "output": "output"},
}
PARAMETRI = {
    "1.1": {"livelli_annidamento": ("int", 1), "DET": ("int", 1)},
    "1.2": {"FTR": ("int", 0), "tipo_ep": ("enum", "Matematico"), "DET": ("int", 1)},
    "1.3": {"trasformazione": ("enum", "Bassa"), "DET": ("int", 1)},
    "1.4": {"FTR": ("int", 0), "DET": ("int", 1)},
    "1.5": {"record": ("int", 1), "attributi": ("int", 1)},
    "2.1": {"proprieta": ("int", 1), "elementi_ui": ("int", 1)},
    "2.2": {"help_object": ("int", 1), "screenshot": ("bool", False)},
    "2.3": {"DET": ("int", 1), "metodi_aggiuntivi": ("int", 1)},
    "2.4": {"DET": ("int", 1), "metodi_aggiuntivi": ("int", 1)},
    "3.1": {"categoria_piattaforme": ("enum", 3), "piattaforme": ("int", 2)},
    "3.2": {"RET": ("int", 1), "DET": ("int", 1), "modifiche": ("lista", [1])},
    "3.3": {"FTR": ("int", 0), "DET": ("int", 1)},
    "4.1": {"tipo_componente": ("enum", "In-house"), "componenti": ("int", 1)},
    "4.2": {"direzione": ("enum", "input"), "DET": ("int", 1), "interfacce_aggiuntive": ("int", 1)},
}
SI = {"true", "si", "sì", "yes", "vero", "1"}
NO = {"false", "no", "falso", "0"}


# parametri "int" che contano qualcosa: un elenco di nomi si conta (non livelli_annidamento, che è una profondità)
NON_CONTEGGI = {"livelli_annidamento"}


def _elenco_come_numero(codice, chiave, v, i, anomalie):
    """Per un parametro di conteggio dato come elenco: il numero di voci distinte (nomi) o l'unico numero; con
    un'anomalia. Negli altri casi il valore resta com'è (e _valore decide se è valido)."""
    if not isinstance(v, list) or PARAMETRI[codice][chiave][0] != "int" or chiave in NON_CONTEGGI:
        return v
    voci = [x for x in v if x is not None and str(x).strip()]
    if not voci:
        anomalie.append(f"{codice}, elemento {i}: «{chiave}» è un elenco vuoto, trattato come non documentato")
        return None
    numeri = [x for x in voci if _numerico(x)]
    if voci and not numeri and all(isinstance(x, str) for x in voci):
        distinti = list(dict.fromkeys(x.strip().lower() for x in voci))
        anomalie.append(f"{codice}, elemento {i}: «{chiave}» è un elenco ({', '.join(str(x) for x in voci)}), "
                        f"contato come {len(distinti)}")
        return len(distinti)
    if len(voci) == 1 and len(numeri) == 1:
        anomalie.append(f"{codice}, elemento {i}: «{chiave}» è un elenco con un solo numero, usato {numeri[0]}")
        return numeri[0]
    return v


def _numerico(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, (int, float)):
        return True
    try:
        float(str(x).strip().replace(",", "."))
        return True
    except ValueError:
        return False


def _valore(codice, chiave, v):
    """Il valore normalizzato di un parametro; None resta None. ValueError se non è valido."""
    if v is None:
        return None
    tipo, _ = PARAMETRI[codice][chiave]
    nome = f"{codice} «{chiave}»"
    if tipo == "int":
        if isinstance(v, bool):
            raise ValueError(f"{nome}: {v!r} non è un numero")
        if isinstance(v, str):
            t = v.strip().replace(",", ".")
            if t.lower() in ("", "null", "none"):
                return None
            try:
                v = float(t)
            except ValueError:
                raise ValueError(f"{nome}: «{v}» non è un numero")
        if not isinstance(v, (int, float)) or v != v:
            raise ValueError(f"{nome}: {v!r} non è un numero")
        if v < 0:
            raise ValueError(f"{nome}: il valore non può essere negativo")
        return int(round(v))
    if tipo == "enum":
        t = str(v).strip().lower()
        if t in ("", "null", "none"):
            return None
        if t not in ENUM[chiave]:
            raise ValueError(f"{nome}: «{v}» non è tra i valori ammessi ({', '.join(sorted({str(x) for x in ENUM[chiave].values()}))})")
        return ENUM[chiave][t]
    if tipo == "bool":
        if isinstance(v, bool):
            return v
        t = str(v).strip().lower()
        if t in SI:
            return True
        if t in NO:
            return False
        raise ValueError(f"{nome}: {v!r} non è true o false")
    # lista dei tipi di modifica della 3.2
    voci = v if isinstance(v, list) else [v]
    out = []
    for x in voci:
        try:
            n = int(str(x).strip())
        except ValueError:
            raise ValueError(f"{nome}: «{x}» non è un tipo di modifica (da 1 a 6)")
        if not 1 <= n <= 6:
            raise ValueError(f"{nome}: {n} non è un tipo di modifica (da 1 a 6)")
        out.append(n)
    return sorted(set(out))


def parametri_calcolo(codice, parametri, stimati, misura):
    """I parametri usati per il calcolo nella misura scelta: null sempre, e in "documentati" anche gli stimati,
    prendono il valore della regola minima."""
    out = {}
    for chiave, (_, minimo) in PARAMETRI[codice].items():
        v = parametri.get(chiave)
        if v is None or (misura == "documentati" and chiave in stimati):
            v = minimo
        out[chiave] = v
    if codice == "3.2":
        out["modifiche"] = len(set(out["modifiche"]))
    return out


def calcola_sp(codice, parametri, stimati, misura):
    _, sp = ricalcola(codice, parametri_calcolo(codice, parametri, stimati, misura))
    return float(sp or 0)


# --- dati dei progetti ----------------------------------------------------------------------------

def _numeri(voce):
    return {c: v for c, v in ((voce or {}).get("sottocategorie") or {}).items()
            if c in CODICI and isinstance(v, (int, float))}


def valori_finali(pid):
    """SP dell'esperto per sotto-categoria in Construction, oppure None se mancano."""
    return _numeri(archivio.leggi_esperto(pid).get(FASE_FINALE)) or None


def valori_esperto_fase(pid, fase):
    """SP dell'esperto per sotto-categoria nella fase, oppure None se l'esperto non ha valori in quella fase."""
    return _numeri(archivio.leggi_esperto(pid).get(fase)) or None


def _firma(valori):
    return json.dumps({c: valori[c] for c in sorted(valori) if valori[c]}, sort_keys=True) if valori else None


_cache_codice = {}


def testo_codice(pid):
    """Il codice del progetto come nei conteggi in Construction (rispetta la scelta sui file di test). Il testo si
    rilegge solo se cambiano i file (percorso, dimensione, data): lo stato dell'esecuzione lo chiede a ogni
    aggiornamento della pagina."""
    progetto = archivio.leggi(pid)
    radice = archivio.cartella_codice(pid)
    if not os.path.isdir(radice):
        return "", 0
    includi_test = progetto.get("includi_test", False)
    inclusi, _ = elenco_codice(radice, includi_test)
    firma = (includi_test, tuple((r, *(lambda s: (s.st_size, s.st_mtime_ns))(os.stat(os.path.join(radice, *r.split("/")))))
                                 for r in inclusi))
    trovato = _cache_codice.get(radice)
    if trovato and trovato[0] == firma:
        return trovato[1], trovato[2]
    testo, inclusi, _ = raccogli_codice(radice, includi_test)
    _cache_codice[radice] = (firma, testo, len(inclusi))
    return testo, len(inclusi)


def documenti_richiesti(fasi, ruolo):
    """Documenti che servono a un progetto nelle fasi: "stima" (progetto da contare: documenti della fase, in
    Construction anche il codice) oppure "storico" (esempio: documenti fino alla fase degli esempi, mai il codice)."""
    fasi_doc = list(fasi) if ruolo == "stima" else [FASE_ESEMPI[f] for f in fasi]
    return [t for t in DOCUMENTI_FASE["Construction"] if any(t in DOCUMENTI_FASE[f] for f in fasi_doc)
            and (ruolo == "stima" or t != "codice")]


def verifica(pids=None, fasi=None, esempi=None, varianti=None):
    """Stato dei progetti ed errori che bloccano la creazione.

    Senza pids: tutti i progetti, solo per mostrarne lo stato, tranne quelli esclusi dalla scelta (escluso_cf nella
    pagina del progetto, per esempio una versione precedente di un altro progetto), elencati a parte. Con pids: i
    progetti da stimare e quelli dello storico (esempi, anche diversi dai progetti da stimare); i documenti degli
    esempi servono solo se una variante li usa."""
    lista = archivio.elenco()
    esclusi = [{"id": p["id"], "nome": p["nome"]} for p in lista if p.get("escluso_cf")]
    tutti = [p["id"] for p in lista if not p.get("escluso_cf")]
    stima = tutti if pids is None else list(dict.fromkeys(pids))
    storico = [] if pids is None else list(dict.fromkeys(esempi or []))
    scelti = list(dict.fromkeys(stima + storico))
    fasi_controllo = list(fasi or FASI)
    usa_esempi = any(con_esempi(v) for v in (varianti or VARIANTI_PREDEFINITE))
    progetti, errori, firme = [], [], {}
    for pid in scelti:
        try:
            p = archivio.leggi(pid)
        except ErroreArchivio as e:
            errori.append(f"{pid}: {e}")
            continue
        valori = valori_finali(pid)
        err, avvisi = [], []
        if p.get("escluso_cf"):
            err.append("è escluso dalla scelta del Conteggio per fase (si riattiva dalla pagina del progetto)")
        if not valori:
            err.append("mancano gli SP dell'esperto per sotto-categoria in Construction")
        documenti = {t: bool(archivio.testo_documento(pid, t).strip()) for t in TIPI_TESTO}
        _, file_codice = testo_codice(pid)
        documenti["codice"] = file_codice > 0
        if pids is not None:
            richiesti = documenti_richiesti(fasi_controllo, "stima") if pid in stima else []
            if pid in storico and usa_esempi:
                richiesti += [t for t in documenti_richiesti(fasi_controllo, "storico") if t not in richiesti]
            err += [f"manca il documento {NOMI_DOCUMENTI[t]}" for t in DOCUMENTI_FASE["Construction"]
                    if t in richiesti and not documenti[t]]
            if pid in stima and any(con_esperto_fase(v) for v in (varianti or ())):
                senza_stima = [f for f in fasi_controllo if f in FASI_ESPERTO and valori_esperto_fase(pid, f) is None]
                if senza_stima:
                    err.append(f"mancano gli SP dell'esperto per sotto-categoria in {', '.join(senza_stima)}, che "
                               "servono alle varianti con l'esperto nella fase")
        if not p.get("confine", "").strip():
            avvisi.append("manca il confine")
        if not p.get("processi", "").strip():
            avvisi.append("mancano i processi elementari")
        fasi_partizioni = fasi_controllo if pids is None or pid in stima else \
            list(dict.fromkeys(FASE_ESEMPI[f] for f in fasi_controllo))
        senza_partizioni = [f for f in fasi_partizioni if not p["partizioni"].get(f, "").strip()]
        if senza_partizioni:
            avvisi.append(f"mancano le partizioni di {', '.join(senza_partizioni)}")
        esperto_fasi = {f: valori_esperto_fase(pid, f) is not None for f in FASI_ESPERTO}
        firme.setdefault(_firma(valori), []).append(pid)
        progetti.append({"id": pid, "nome": p["nome"], "tipo_sviluppo": p.get("tipo_sviluppo", ""),
                         "finale": valori or {}, "totale_finale": sum((valori or {}).values()),
                         "documenti": documenti, "file_codice": file_codice, "includi_test": p.get("includi_test", False),
                         "esperto_fasi": esperto_fasi, "errori": err, "avvisi": avvisi,
                         "ruolo": None if pids is None else
                         ("stima ed esempio" if pid in stima and pid in storico else "stima" if pid in stima else "esempio")})
    nomi = {p["id"]: p["nome"] for p in progetti}
    for p in progetti:
        stessi = [q for q in firme.get(_firma(valori_finali(p["id"])), []) if q != p["id"]] if p["finale"] else []
        p["doppioni"] = [nomi[q] for q in stessi]
    if pids is not None:
        if len(stima) < MIN_PROGETTI:
            errori.append(f"scegli almeno {MIN_PROGETTI} {'progetto' if MIN_PROGETTI == 1 else 'progetti'} da stimare")
        for p in progetti:
            errori += [f"{p['nome']}: {e}" for e in p["errori"]]
        for gruppo in firme.values():
            if len(gruppo) > 1:
                errori.append("hanno le stesse stime dell'esperto in Construction, probabilmente sono versioni dello "
                              f"stesso progetto: {', '.join(nomi[q] for q in gruppo)}. Tienine uno solo")
    return {"progetti": progetti, "errori": errori, "pronto": pids is not None and not errori, "esclusi": esclusi}


def istantanea(pids, fasi):
    """Copia congelata dei dati che entrano nelle richieste e nelle metriche; dei documenti l'impronta."""
    progetti = {}
    tipi = [t for t in TIPI_TESTO if any(t in DOCUMENTI_FASE[f] or t in DOCUMENTI_FASE[FASE_ESEMPI[f]] for f in fasi)]
    for pid in pids:
        p = archivio.leggi(pid)
        dati = {"nome": p["nome"], "finale": valori_finali(pid) or {},
                "confine": p.get("confine", ""), "processi": p.get("processi", ""),
                "partizioni": {f: p["partizioni"].get(f, "") for f in sorted(set(fasi) | {FASE_ESEMPI[f] for f in fasi})},
                "documenti": {t: _sha1(archivio.testo_documento(pid, t)) for t in tipi},
                "esperto_fasi": {f: valori_esperto_fase(pid, f) for f in fasi if f in FASI_ESPERTO}}
        if FASE_FINALE in fasi:
            testo, n = testo_codice(pid)
            dati["codice"] = {"sha1": _sha1(testo), "file": n, "includi_test": p.get("includi_test", False)}
        progetti[pid] = dati
    return {"progetti": progetti, "fasi": list(fasi)}


def cambiamenti(ist):
    diverso = []
    for pid, dati in ist["progetti"].items():
        try:
            attuale = istantanea([pid], ist["fasi"])["progetti"][pid]
        except ErroreArchivio:
            diverso.append(f"{dati['nome']}: il progetto non esiste più")
            continue
        cosa = [nome for chiave, nome in (("finale", "SP finali dell'esperto"), ("confine", "confine"),
                                          ("processi", "processi elementari"), ("partizioni", "partizioni"),
                                          ("esperto_fasi", "SP dell'esperto nelle fasi"), ("codice", "codice"))
                if chiave in dati and attuale.get(chiave) != dati[chiave]]
        cosa += [NOMI_DOCUMENTI[t].lower() for t in dati["documenti"] if attuale["documenti"].get(t) != dati["documenti"][t]]
        if cosa:
            diverso.append(f"{dati['nome']}: {', '.join(cosa)}")
    return diverso


# --- testi comuni e prompt -----------------------------------------------------------------------

def _percorso_istruzioni(nome=None):
    nome = nome or ISTRUZIONI_PREDEFINITE
    if nome != os.path.basename(nome) or not nome.endswith(".txt") or nome in FILE_BLOCCHI_ESPERTO:
        raise ValueError(f"file di istruzioni non valido: {nome}")
    return os.path.join(CARTELLA_PROMPT, nome)


def leggi_modello(nome=None):
    """Il modello del prompt (prompt/<nome>, predefinito cv_conteggio_fasi.txt) diviso in 4 parti: istruzioni (con
    catalogo e, se c'è, il segnaposto del manuale), esempi, progetto, domanda."""
    percorso = _percorso_istruzioni(nome)
    nome_file = os.path.basename(percorso)
    if not os.path.exists(percorso):
        raise ValueError(f"manca il file prompt/{nome_file}")
    with open(percorso, encoding="utf-8") as f:
        testo = "\n" + f.read().strip() + "\n"
    errore = (f"nel file {nome_file} servono, ciascuno una sola volta e su una riga da solo, i marcatori "
              "<esempi>, <progetto> e <domanda>, in quest'ordine")
    posizioni = []
    for m in MARCATORI:
        if testo.count(f"\n{m}\n") != 1:
            raise ValueError(errore)
        posizioni.append(testo.find(f"\n{m}\n") + 1)
    if posizioni != sorted(posizioni):
        raise ValueError(errore)
    a, b, c = posizioni
    parti = [testo[1:a], testo[a:b], testo[b:c], testo[c:]]
    for parte, segnaposti, nome_parte in zip(parti, SEGNAPOSTI, ("le istruzioni", "<esempi>", "<progetto>", "<domanda>")):
        for s in segnaposti:
            # il manuale è facoltativo: senza segnaposto le istruzioni non lo includono
            if parte.count(s) != 1 and not (s == SEGNAPOSTO_MANUALE and parte.count(s) == 0):
                raise ValueError(f"nel file {nome_file} il segnaposto {s} va messo una volta in {nome_parte}"
                                 + (" (oppure mai, per non includere il manuale)" if s == SEGNAPOSTO_MANUALE else ""))
    altre = "".join(parti[1:])
    if SEGNAPOSTO_MANUALE in altre:
        raise ValueError(f"nel file {nome_file} il segnaposto {SEGNAPOSTO_MANUALE} va messo prima di <esempi>")
    return parti


def usa_manuale(nome=None):
    return SEGNAPOSTO_MANUALE in leggi_modello(nome)[0]


def elenco_istruzioni():
    """I file di istruzioni in prompt/ (esclusi i blocchi con i dati dell'esperto), con validità e manuale."""
    out = []
    if not os.path.isdir(CARTELLA_PROMPT):
        return out
    for nome in sorted(os.listdir(CARTELLA_PROMPT)):
        if not nome.endswith(".txt") or nome in FILE_BLOCCHI_ESPERTO:
            continue
        voce = {"file": nome, "predefinito": nome == ISTRUZIONI_PREDEFINITE}
        try:
            parti = leggi_modello(nome)
            voce.update({"valido": True, "manuale": SEGNAPOSTO_MANUALE in parti[0], "sha1": _sha1("".join(parti))})
        except ValueError as e:
            voce.update({"valido": False, "errore": str(e)})
        out.append(voce)
    return out


def testo_manuale():
    testo = manuale.testo()
    if not testo.strip():
        raise ErroreArchivio(f"manca il manuale ridotto ({manuale.stato()['file']} nella cartella manuale)")
    return testo


def manuale_di(config):
    """Il testo del manuale se le istruzioni dell'esecuzione lo includono, altrimenti None."""
    return testo_manuale() if usa_manuale(config.get("istruzioni")) else None


def leggi_blocco_esperto():
    """Il testo del blocco <risultato_esperto> (prompt/risultato_esperto.txt) con il segnaposto {RISULTATO_ESPERTO}."""
    return _leggi_blocco(FILE_ESPERTO, (SEGNAPOSTO_ESPERTO,), "il finale dell'esperto")


def leggi_blocco_esperto_fase():
    """Il blocco <risultato_esperto> con la stima dell'esperto nella fase (prompt/stima_esperto_fase.txt), con i
    segnaposti {FASE} e {STIMA_ESPERTO_FASE}."""
    return _leggi_blocco(FILE_ESPERTO_FASE, (SEGNAPOSTO_FASE, SEGNAPOSTO_ESPERTO_FASE), "l'esperto nella fase")


def _leggi_blocco(percorso, segnaposti, uso):
    nome_file = os.path.basename(percorso)
    if not os.path.exists(percorso):
        raise ValueError(f"manca il file prompt/{nome_file}, che serve alle varianti con {uso}")
    with open(percorso, encoding="utf-8") as f:
        testo = f.read().strip()
    for s in segnaposti:
        if testo.count(s) != 1:
            raise ValueError(f"nel file {nome_file} il segnaposto {s} va messo una volta")
    for m in MARCATORI + ("{ESEMPI}", "{PROGETTO}", "{DOMANDA}", SEGNAPOSTO_MANUALE):
        if m in testo:
            raise ValueError(f"il file {nome_file} non può contenere {m}")
    return testo + "\n\n"   # come gli altri blocchi: il marcatore all'inizio, una riga vuota in fondo


def impronte_comuni(nome=None, varianti=None):
    """Impronte dei testi comuni: istruzioni, manuale (se le istruzioni lo includono) e blocchi con il finale e con
    la stima nella fase dell'esperto (se una variante li usa; con varianti=None, se i file esistono)."""
    parti = leggi_modello(nome)
    out = {"istruzioni": _sha1("".join(parti))}
    if SEGNAPOSTO_MANUALE in parti[0]:
        out["manuale"] = manuale.stato().get("sha1", "")
    for chiave, leggi, usa in (("esperto", leggi_blocco_esperto, con_esperto),
                               ("esperto_fase", leggi_blocco_esperto_fase, con_esperto_fase)):
        if varianti is None:
            try:
                out[chiave] = _sha1(leggi())
            except ValueError:
                pass
        elif any(usa(v) for v in varianti):
            out[chiave] = _sha1(leggi())
    return out


def testi_comuni(testo_man, nome=None, esperto=False, esperto_fase=False):
    nome = nome or ISTRUZIONI_PREDEFINITE
    out = {f"istruzioni e catalogo ({nome})": "".join(leggi_modello(nome))}
    if testo_man is not None:
        out["manuale ridotto"] = testo_man
    if esperto:
        out[f"blocco del risultato dell'esperto ({os.path.basename(FILE_ESPERTO)})"] = leggi_blocco_esperto()
    if esperto_fase:
        out[f"blocco della stima dell'esperto nella fase ({os.path.basename(FILE_ESPERTO_FASE)})"] = leggi_blocco_esperto_fase()
    return out


def _documenti(ist, pid, tipi):
    """I documenti ammessi del progetto, controllando che non siano cambiati dopo la creazione."""
    dati, out = ist["progetti"][pid], {}
    for tipo in tipi:
        if tipo == "codice":
            testo, _ = testo_codice(pid)
            if _sha1(testo) != (dati.get("codice") or {}).get("sha1"):
                raise ErroreArchivio(f"il codice di {dati['nome']} è cambiato dopo la creazione dell'esecuzione: per "
                                     "risultati confrontabili creane una nuova")
        else:
            testo = archivio.testo_documento(pid, tipo)
            if _sha1(testo) != dati["documenti"].get(tipo):
                raise ErroreArchivio(f"il documento {NOMI_DOCUMENTI[tipo]} di {dati['nome']} è cambiato dopo la "
                                     "creazione dell'esecuzione: per risultati confrontabili creane una nuova")
        if testo.strip():
            out[tipo] = testo
    return out


def _campi(ist, pid, fase):
    d = ist["progetti"][pid]
    return {"fase": fase, "confine": d["confine"], "processi": d["processi"], "partizioni": d["partizioni"][fase],
            "documenti": _documenti(ist, pid, DOCUMENTI_FASE[fase])}


def esempi_di(config, pid):
    """Lo storico del progetto da contare: i progetti degli esempi tranne lui, nell'ordine dell'esecuzione."""
    return [e for e in config["esempi"] if e != pid]


def stima_esperto_fase(ist, pid, fase):
    """Gli SP dell'esperto del progetto da contare nella fase, dall'istantanea; in Construction sono quelli finali."""
    dati = ist["progetti"][pid]
    valori = dati["finale"] if fase == FASE_FINALE else (dati.get("esperto_fasi") or {}).get(fase)
    if not valori:
        raise ErroreArchivio(f"l'esperto non ha SP per sotto-categoria di {dati['nome']} nella fase {fase}")
    return dict(valori)


def pacchetto(ist, config, pid, variante, fase):
    """I soli dati ammessi per contare pid nella fase e nella variante. "pid" degli esempi serve solo ai controlli.
    Nelle varianti con il finale dell'esperto, "esperto_finale" sono gli SP finali del progetto da contare; in
    quelle con l'esperto nella fase, "stima_esperto_fase" sono gli SP che l'esperto ha stimato in quella fase."""
    if variante not in varianti_di(config):
        raise ErroreArchivio("variante non valida")
    if pid not in config["progetti"]:
        raise ErroreArchivio("il progetto non fa parte di questa esecuzione")
    if fase not in config["fasi"]:
        raise ErroreArchivio("fase non valida")
    esempi = []
    if con_esempi(variante):
        for i, altro in enumerate(esempi_di(config, pid)):
            esempi.append({"pid": altro, "etichetta": etichetta_esempio(i), **_campi(ist, altro, FASE_ESEMPI[fase]),
                           "sp_finali": dict(ist["progetti"][altro]["finale"])})
    pacc = {"variante": variante, "pid": pid, "fase": fase, "progetto": _campi(ist, pid, fase), "esempi": esempi,
            "codici": list(CODICI)}
    if con_esperto(variante):
        pacc["esperto_finale"] = dict(ist["progetti"][pid]["finale"])
    if con_esperto_fase(variante):
        pacc["stima_esperto_fase"] = stima_esperto_fase(ist, pid, fase)
    return pacc


def _numero_testo(x):
    return f"{x:g}".replace(".", ",")


def _testo_campi(c):
    fase = c["fase"]
    righe = [f"FASE: {fase}", "DOCUMENTI DISPONIBILI: " + ", ".join(NOMI_DOCUMENTI[t] for t in DOCUMENTI_FASE[fase]),
             f"CONFINE: {c['confine'].strip() or '(non indicato)'}",
             f"PARTIZIONI (nella fase {fase}): {c['partizioni'].strip() or '(non indicate)'}",
             "PROCESSI ELEMENTARI:", c["processi"].strip() or "(non indicati)"]
    for tipo, testo in c["documenti"].items():
        righe += ["", f"<{tipo}>", testo.strip(), f"</{tipo}>"]
    return "\n".join(righe)


def _testo_sp(sp, titolo):
    valori = "\n".join(f"- {c} {NOMI[c]}: {_numero_testo(sp.get(c, 0))}" for c in CODICI)
    return f"{titolo} (per sotto-categoria):\n{valori}\nTotale: {_numero_testo(sum(sp.values()))}"


def testo_esempi(pacc):
    parti = []
    for e in pacc["esempi"]:
        parti.append(f"### {e['etichetta']}\n{_testo_campi(e)}\n\n{_testo_sp(e['sp_finali'], TITOLO_SP_ESEMPI)}")
    return "\n\n".join(parti)


def testo_risultato_esperto(sp):
    """Gli SP finali dell'esperto del progetto da contare, come compaiono nel blocco <risultato_esperto>."""
    return _testo_sp(sp, TITOLO_SP_PROGETTO)


def testo_stima_esperto_fase(sp, fase):
    """Gli SP dell'esperto del progetto da contare nella fase, come compaiono nel blocco <risultato_esperto> delle
    varianti con l'esperto nella fase."""
    return _testo_sp(sp, f"{INIZIO_TITOLO_FASE}{fase} PER IL PROGETTO DA CONTARE")


def testo_domanda(pacc):
    elenco = "\n".join(f"- {c} {NOMI[c]}" for c in pacc["codici"])
    return (f"Per il progetto da contare, che è nella fase {pacc['fase']}, individua per ognuna di queste "
            f"sotto-categorie, nell'ordine, gli elementi che l'esperto conterà nel software finale, con i loro "
            f"parametri:\n{elenco}")


def nomi_blocchi(pacc):
    """Il nome di ogni blocco della richiesta, nell'ordine di componi()."""
    return (["istruzioni"] + (["esempi"] if pacc["esempi"] else []) + ["progetto"]
            + (["esperto"] if "esperto_finale" in pacc else [])
            + (["esperto_fase"] if "stima_esperto_fase" in pacc else []) + ["domanda"])


def componi(pacc, testo_man, istruzioni=None):
    """(testo completo, blocchi [(testo, in_cache)]). In cache: istruzioni con catalogo e, se previsto, manuale
    (uguali per tutte le celle), esempi (uguali nelle ripetizioni dello stesso progetto e fase), progetto e, nelle
    varianti con il finale dell'esperto o con l'esperto nella fase, il blocco <risultato_esperto> (tra il progetto e la
    domanda)."""
    parti_istruzioni, esempi, progetto, domanda = leggi_modello(istruzioni)
    if SEGNAPOSTO_MANUALE in parti_istruzioni:
        if testo_man is None:
            raise ErroreArchivio("le istruzioni includono il manuale, ma il manuale non è stato letto")
        parti_istruzioni = parti_istruzioni.replace(SEGNAPOSTO_MANUALE,
                                                    f"<manuale_snap>\n{testo_man.strip()}\n</manuale_snap>")
    blocchi = [(parti_istruzioni, True)]
    if pacc["esempi"]:
        blocchi.append((esempi.replace("{ESEMPI}", testo_esempi(pacc)), True))
    blocchi.append((progetto.replace("{PROGETTO}", _testo_campi(pacc["progetto"])), True))
    if "esperto_finale" in pacc:
        blocchi.append((leggi_blocco_esperto().replace(SEGNAPOSTO_ESPERTO,
                                                       testo_risultato_esperto(pacc["esperto_finale"])), True))
    if "stima_esperto_fase" in pacc:
        blocchi.append((leggi_blocco_esperto_fase().replace(SEGNAPOSTO_FASE, pacc["fase"]).replace(
            SEGNAPOSTO_ESPERTO_FASE, testo_stima_esperto_fase(pacc["stima_esperto_fase"], pacc["fase"])), True))
    blocchi.append((domanda.replace("{DOMANDA}", testo_domanda(pacc)), False))
    return "".join(t for t, _ in blocchi), blocchi


# --- controlli anti-leakage ----------------------------------------------------------------------

def _frammenti(testo, n=3, lunghezza=60):
    testo = (testo or "").strip()
    if len(testo) < 4 * lunghezza:
        return [testo] if len(testo) >= lunghezza else []
    return [testo[int(len(testo) * k / (n + 1)):][:lunghezza] for k in range(1, n + 1)]


def _nomi(pid, nome):
    return [x for x in {nome.strip(), pid} if len(x) >= 4]


def controlli(pacc, blocchi, ist, config, comuni):
    """Controlli sulla richiesta composta: [{"voce", "ok", "dettaglio"}]. Se uno fallisce la richiesta non parte."""
    testo = "".join(t for t, _ in blocchi)
    variabile = "".join(t for t, c in blocchi[1:])
    per_nome = dict(zip(nomi_blocchi(pacc), (t for t, _ in blocchi)))
    if len(per_nome) != len(blocchi):
        raise ErroreArchivio("la richiesta non ha i blocchi previsti dalla variante")
    blocco_esempi = per_nome.get("esempi", "")
    blocco_progetto = per_nome["progetto"]
    blocco_esperto = per_nome.get("esperto", "")
    blocco_esperto_fase = per_nome.get("esperto_fase", "")
    pid, fase, esiti = pacc["pid"], pacc["fase"], []
    variante = pacc["variante"]
    progetti = list(dict.fromkeys(config["progetti"] + config["esempi"]))

    def esito(voce, problemi, ok_testo):
        esiti.append({"voce": voce, "ok": not problemi, "dettaglio": "; ".join(problemi) if problemi else ok_testo})

    # 1. documenti e codice
    problemi = [f"documento non ammesso nel progetto da contare: {t}" for t in pacc["progetto"]["documenti"]
                if t not in DOCUMENTI_FASE[fase]]
    problemi += [f"documento non ammesso in {e['etichetta']}: {t}" for e in pacc["esempi"] for t in e["documenti"]
                 if t not in DOCUMENTI_FASE[FASE_ESEMPI[fase]] or t == "codice"]
    vietati = [t for t in TIPI_TESTO if t not in DOCUMENTI_FASE[fase]]
    # in Construction i frammenti di codice di un altro progetto uguali a parti del codice ammesso (es. intestazioni
    # standard di un pom.xml) non sono una fuga di dati
    codice_ammesso = pacc["progetto"]["documenti"].get("codice", "")
    for p in progetti:
        for tipo in vietati:
            if any(f in testo for f in _frammenti(archivio.testo_documento(p, tipo))):
                problemi.append(f"nella richiesta c'è testo del documento {NOMI_DOCUMENTI[tipo]} di {ist['progetti'][p]['nome']}")
        frammenti = _frammenti(testo_codice(p)[0], n=10)
        if p == pid and fase == FASE_FINALE:
            if any(f in blocco_esempi for f in frammenti):
                problemi.append("negli esempi c'è il codice del progetto da contare")
        elif any(f in testo and f not in codice_ammesso for f in frammenti):
            problemi.append(f"nella richiesta c'è codice di {ist['progetti'][p]['nome']}")
    ammessi = ", ".join(NOMI_DOCUMENTI[t].lower() for t in DOCUMENTI_FASE[fase])
    esito(f"Solo i documenti della fase {fase}", problemi,
          f"progetto da contare: {ammessi}; esempi: documenti fino a {FASE_ESEMPI[fase]}, senza codice; nessun "
          "documento delle fasi successive" + ("; codice solo del progetto da contare" if fase == FASE_FINALE else
                                                "; nessun codice, di nessun progetto"))

    # 2. dati dell'esperto
    problemi = []
    for chiave in ("finale", "sp", "sp_finali", "esperto", "esperto_fasi", "stima_esperto_fase"):
        if chiave in pacc["progetto"]:
            problemi.append(f"il pacchetto del progetto da contare contiene «{chiave}»")
    for chiave in ("esperto", "esperto_fasi", "finale"):
        if any(chiave in e for e in pacc["esempi"]):
            problemi.append(f"un esempio contiene «{chiave}»")
    if any(t in blocco_progetto for t in (TITOLO_SP_ESEMPI, TITOLO_SP_PROGETTO, INIZIO_TITOLO_FASE)):
        problemi.append("nel blocco del progetto da contare ci sono SP dell'esperto")
    if TITOLO_SP_ESEMPI in testo and not pacc["esempi"]:
        problemi.append("SP dell'esperto in una richiesta senza esempi")
    if not con_esperto_fase(variante) and ("stima_esperto_fase" in pacc or blocco_esperto_fase or INIZIO_TITOLO_FASE in testo):
        problemi.append("stima dell'esperto nella fase in una variante che non la prevede")
    if con_esperto(variante):
        # solo gli SP finali del progetto da contare, per sotto-categoria, nel loro blocco: nessuna stima delle fasi
        atteso = testo_risultato_esperto(ist["progetti"][pid]["finale"])
        if pacc.get("esperto_finale") != ist["progetti"][pid]["finale"]:
            problemi.append("gli SP dell'esperto nel pacchetto non sono quelli finali del progetto da contare")
        if not blocco_esperto or atteso not in blocco_esperto:
            problemi.append("il blocco <risultato_esperto> non contiene gli SP finali del progetto da contare")
        if testo.count(TITOLO_SP_PROGETTO) != 1:
            problemi.append("il risultato finale dell'esperto compare più di una volta")
        if TITOLO_SP_PROGETTO in blocco_esempi:
            problemi.append("il risultato finale dell'esperto del progetto da contare è tra gli esempi")
        esito("Del progetto da contare solo il risultato finale dell'esperto", problemi,
              "SP finali dell'esperto del progetto da contare, per sotto-categoria, nel blocco <risultato_esperto> "
              "(variante con il finale dell'esperto); nessuna stima dell'esperto nelle fasi"
              + ("; degli esempi solo gli SP finali per sotto-categoria" if pacc["esempi"] else ""))
    elif con_esperto_fase(variante):
        # solo gli SP dell'esperto nella fase da stimare, nel loro blocco: né quelli finali né quelli di altre fasi
        valori = stima_esperto_fase(ist, pid, fase)
        atteso = testo_stima_esperto_fase(valori, fase)
        if pacc.get("stima_esperto_fase") != valori:
            problemi.append(f"gli SP dell'esperto nel pacchetto non sono quelli della fase {fase}")
        if atteso not in blocco_esperto_fase:
            problemi.append(f"il blocco <risultato_esperto> non contiene gli SP dell'esperto nella fase {fase}")
        if testo.count(INIZIO_TITOLO_FASE) != 1:
            problemi.append("la stima dell'esperto nella fase non compare una sola volta")
        if "esperto_finale" in pacc or blocco_esperto or TITOLO_SP_PROGETTO in testo:
            problemi.append("c'è il risultato finale dell'esperto del progetto da contare")
        elenco = _testo_sp(valori, "").split("\n", 1)[1]
        altri = [("finali", ist["progetti"][pid]["finale"])] + [
            (f"della fase {f}", v) for f, v in (ist["progetti"][pid].get("esperto_fasi") or {}).items() if v and f != fase]
        for nome, sp in altri:
            altro = _testo_sp(sp, "").split("\n", 1)[1]
            if altro != elenco and altro in testo:
                problemi.append(f"nella richiesta ci sono gli SP {nome} dell'esperto del progetto da contare")
        esito(f"Del progetto da contare solo la stima dell'esperto nella fase {fase}", problemi,
              f"SP dell'esperto del progetto da contare nella fase {fase}, per sotto-categoria, nel blocco "
              "<risultato_esperto> (variante con l'esperto nella fase); "
              + ("in Construction coincidono con gli SP finali" if fase == FASE_FINALE else
                 "né il risultato finale né le stime delle altre fasi")
              + ("; degli esempi solo gli SP finali per sotto-categoria" if pacc["esempi"] else ""))
    else:
        if "esperto_finale" in pacc or blocco_esperto or TITOLO_SP_PROGETTO in testo:
            problemi.append("risultato finale dell'esperto in una variante che non lo prevede")
        esito("Nessun dato dell'esperto del progetto da contare", problemi,
              "degli esempi solo gli SP finali per sotto-categoria; del progetto da contare nessun SP, né finale né della fase")

    # 3. progetto da contare tra gli esempi
    problemi = []
    pids_esempi = [e["pid"] for e in pacc["esempi"]]
    if pid in pids_esempi:
        problemi.append("il progetto da contare è tra gli esempi")
    firma = _firma(ist["progetti"][pid]["finale"])
    problemi += [f"{ist['progetti'][e]['nome']} ha le stesse stime dell'esperto del progetto da contare"
                 for e in pids_esempi if firma and _firma(ist["progetti"][e]["finale"]) == firma]
    for tipo, t in pacc["progetto"]["documenti"].items():
        if blocco_esempi and any(f in blocco_esempi for f in _frammenti(t, n=10 if tipo == "codice" else 3)):
            problemi.append(f"tra gli esempi c'è testo del documento {NOMI_DOCUMENTI[tipo]} del progetto da contare")
    esito("Il progetto da contare non è tra gli esempi", problemi,
          "né direttamente né in un'altra versione con le stesse stime dell'esperto")

    # 4. esempi della variante
    attesi = esempi_di(config, pid) if con_esempi(variante) else []
    problemi = [] if pids_esempi == attesi else [f"esempi {len(pids_esempi)} invece di {len(attesi)} o in un altro ordine"]
    if not con_esempi(variante) and ("\n<esempi>\n" in testo or "### Esempio" in testo):
        problemi.append("la variante senza esempi contiene il blocco <esempi>")
    esito("Esempi previsti dalla variante", problemi,
          "nessun esempio" if not con_esempi(variante) else
          f"{len(attesi)} esempi, nell'ordine dell'esecuzione: " + ", ".join(e["etichetta"] for e in pacc["esempi"]))

    # 5. note dell'esperto e nomi dei progetti nei testi comuni
    problemi = []
    for p in progetti:
        for f, voce in archivio.leggi_esperto(p).items():
            nota = (voce.get("note") or "").strip()
            if len(nota) >= 20 and nota in variabile:
                problemi.append(f"nota dell'esperto di {ist['progetti'][p]['nome']} ({f})")
    problemi += [f"«{n}» compare in {nome_testo}" for nome_testo, t in comuni.items() for p in progetti
                 for n in _nomi(p, ist["progetti"][p]["nome"]) if re.search(re.escape(n), t, re.IGNORECASE)]
    esito("Nessuna nota dell'esperto; testi comuni senza nomi di progetti", problemi,
          "istruzioni, catalogo e manuale non citano i progetti dell'esecuzione")
    return esiti


# --- lettura della risposta e calcolo --------------------------------------------------------------

def leggi_risposta(dati):
    """Dal JSON del modello al conteggio: elementi con parametri normalizzati e SP nelle due misure.

    Solleva ValueError (la cella si riprova) se manca l'elenco, una sotto-categoria o un parametro ha un valore non
    valido. Una chiave di parametro mancante diventa null e stimata (regola minima), con un'anomalia; chiavi in più
    e "presente" incoerente con gli elementi sono anomalie, senza ripetere la cella. Un parametro di conteggio dato
    come elenco di nomi (es. "elementi_ui": ["text box", "button"]) vale il numero di voci distinte, con un'anomalia
    (05/12/2026: il catalogo chiede i tipi di elemento «ogni tipo contato una volta»; con un solo numero nell'elenco
    vale quel numero)."""
    if not isinstance(dati, dict) or not isinstance(dati.get("sottocategorie"), list):
        raise ValueError("nella risposta manca l'elenco \"sottocategorie\"")
    voci, anomalie = {}, []
    for voce in dati["sottocategorie"]:
        if not isinstance(voce, dict):
            continue
        codice = str(voce.get("codice", "")).strip().split(" ")[0]
        if codice not in CODICI:
            if codice:
                anomalie.append(f"sotto-categoria sconosciuta «{codice}» ignorata")
            continue
        if codice in voci:
            raise ValueError(f"la sotto-categoria {codice} compare più volte")
        elementi = voce.get("elementi")
        if elementi is None:
            elementi = []
        if not isinstance(elementi, list):
            raise ValueError(f"{codice}: \"elementi\" non è un elenco")
        letti = []
        for i, el in enumerate(elementi, start=1):
            if not isinstance(el, dict):
                raise ValueError(f"{codice}: l'elemento {i} non è un oggetto")
            grezzi = el.get("parametri")
            if not isinstance(grezzi, dict):
                raise ValueError(f"{codice}: l'elemento {i} non ha l'oggetto \"parametri\"")
            stimati = el.get("stimati") or []
            if isinstance(stimati, str):
                stimati = [stimati]
            if not isinstance(stimati, list):
                raise ValueError(f"{codice}: \"stimati\" dell'elemento {i} non è un elenco")
            stimati = [str(s).strip() for s in stimati]
            parametri = {}
            for chiave in PARAMETRI[codice]:
                if chiave not in grezzi:
                    anomalie.append(f"{codice}, elemento {i}: manca «{chiave}», trattato come non documentato")
                    parametri[chiave] = None
                else:
                    valore = _elenco_come_numero(codice, chiave, grezzi[chiave], i, anomalie)
                    parametri[chiave] = _valore(codice, chiave, valore)
                if parametri[chiave] is None and chiave not in stimati:
                    stimati.append(chiave)
            extra = [k for k in grezzi if k not in PARAMETRI[codice]]
            if extra:
                anomalie.append(f"{codice}, elemento {i}: chiavi non previste ignorate ({', '.join(extra)})")
            stimati = [s for s in dict.fromkeys(stimati) if s in PARAMETRI[codice]]
            requisiti = el.get("requisiti") or []
            if not isinstance(requisiti, list):
                requisiti = [requisiti]
            letti.append({"scu": str(el.get("scu") or "").strip(), "requisiti": [str(r).strip() for r in requisiti],
                          "parametri": parametri, "stimati": stimati, "fonte": str(el.get("fonte") or "").strip(),
                          "evidenza": str(el.get("evidenza") or "").strip()})
        presente = voce.get("presente")
        if isinstance(presente, bool) and presente != bool(letti):
            anomalie.append(f"{codice}: \"presente\" è {str(presente).lower()} ma gli elementi sono {len(letti)}")
        voci[codice] = letti
    mancanti = [c for c in CODICI if c not in voci]
    if mancanti:
        raise ValueError(f"nella risposta mancano le sotto-categorie {', '.join(mancanti)}")
    elementi, sp = [], {m: {c: 0.0 for c in CODICI} for m in MISURE}
    for c in CODICI:
        for el in voci[c]:
            calcolati = {}
            for m in MISURE:
                calcolati[m] = calcola_sp(c, el["parametri"], el["stimati"], m)
                sp[m][c] += calcolati[m]
            elementi.append({"codice": c, **el, "sp_documentati": calcolati["documentati"], "sp_stimati": calcolati["stimati"]})
    return {"elementi": elementi, "sp_documentati": sp["documentati"], "sp_stimati": sp["stimati"],
            "totale_documentati": sum(sp["documentati"].values()), "totale_stimati": sum(sp["stimati"].values()),
            "anomalie": anomalie}


def stima_costo(blocchi_per_cella, prezzi_):
    """Circa 3,5 caratteri per token; un prefisso in cache si scrive la prima volta e poi si rilegge (le ripetizioni
    di una cella partono una dopo l'altra, quindi la cache del progetto e degli esempi resta valida)."""
    gia, costo, token = set(), 0.0, 0
    for blocchi in blocchi_per_cella:
        for caratteri, chiave in blocchi:
            n = caratteri / 3.5
            token += n
            if chiave is None:
                costo += n * prezzi_["input"]
            elif chiave in gia:
                costo += n * prezzi_["cache_lettura"]
            else:
                costo += n * prezzi_["cache_scrittura"]
                gia.add(chiave)
    return {"token_input": round(token), "costo_input": round(costo / 1e6, 2)}


# --- archivio delle esecuzioni -------------------------------------------------------------------

def _cartella(cid):
    if not re.fullmatch(r"cf\d{8}-\d{6}-[a-f0-9]{4}", cid or ""):
        raise ErroreArchivio("esecuzione non valida")
    cartella = os.path.join(CARTELLA, cid)
    if not os.path.isdir(cartella):
        raise ErroreArchivio("esecuzione non trovata")
    return cartella


# Seed per ripetizione (22/11/2026): con i provider che accettano «seed» (API compatibili con OpenAI: Together,
# Groq, Ollama...) la ripetizione n usa seed = n. Così ogni ripetizione ha un'estrazione diversa (la variabilità resta
# misurabile) e chi replica usa gli stessi seed (con Ollama le risposte si riottengono identiche; sui servizi cloud il
# seed è «best effort»). L'API di Anthropic non ha il seed. Le esecuzioni create prima non hanno la chiave «seed» e
# non lo inviano.
PROVIDER_CON_SEED = {"openai", "ollama"}


def seed_della_cella(config, ripetizione):
    """Il seed da inviare per la ripetizione, oppure None."""
    return int(ripetizione) if config.get("seed") == "ripetizione" else None


def celle(config):
    """Ordine di esecuzione: fase, progetto, variante (ORDINE_ESECUZIONE), ripetizione. Le ripetizioni di una cella
    partono una dopo l'altra, così riusano la cache di progetto ed esempi; ogni variante riusa il prefisso più lungo
    della precedente (la cache riusa solo prefissi identici, non è una memoria: ogni richiesta resta indipendente)."""
    scelte = varianti_di(config)
    return [{"id": f"r{r}__{pid}__{fase}__{v}", "ripetizione": r, "progetto": pid, "fase": fase, "variante": v}
            for fase in config["fasi"] for pid in config["progetti"] for v in ORDINE_ESECUZIONE if v in scelte
            for r in range(1, config["ripetizioni"] + 1)]


def filtra_celle(config, tutte, fasi=None, progetti=None, varianti=None):
    """Le celle delle fasi, dei progetti da stimare e delle varianti scelti (None = tutti)."""
    return [c for c in tutte if (fasi is None or c["fase"] in fasi) and (progetti is None or c["progetto"] in progetti)
            and (varianti is None or c["variante"] in varianti)]


def cella(config, cella_id):
    for c in celle(config):
        if c["id"] == cella_id:
            return c
    raise ErroreArchivio("cella non trovata")


def crea(nome, progetti, ripetizioni, modello_id, fasi=None, esempi=None, varianti=None, istruzioni=None):
    """Nuova esecuzione. progetti: da stimare (almeno MIN_PROGETTI); esempi: lo storico, scelto tra tutti i progetti
    (None = gli stessi progetti da stimare); varianti: tra VARIANTI (None = senza e con esempi); istruzioni: file in
    prompt/ (None = cv_conteggio_fasi.txt)."""
    nome = (nome or "").strip() or f"Conteggio per fase del {datetime.now():%d/%m/%Y %H:%M}"
    if len(nome) > 80:
        raise ErroreArchivio("il nome è troppo lungo (massimo 80 caratteri)")
    try:
        ripetizioni = int(ripetizioni)
    except (TypeError, ValueError):
        raise ErroreArchivio("il numero di ripetizioni non è valido")
    if not 1 <= ripetizioni <= RIPETIZIONI_MAX:
        raise ErroreArchivio(f"le ripetizioni devono essere tra 1 e {RIPETIZIONI_MAX}")
    voce = modelli.trova(modello_id)
    con_seed = voce["provider"] in PROVIDER_CON_SEED
    if con_seed and "seed" in (voce.get("parametri") or {}):
        raise ErroreArchivio(f"la voce «{modello_id}» di modelli.json ha un «seed» fisso nei parametri: il seed è assegnato "
                             "dall'applicazione, uguale al numero della ripetizione (un seed unico renderebbe uguali le "
                             "ripetizioni). Aggiungi una voce nuova senza «seed»")
    richieste = list(FASI) if fasi is None else [fasi] if isinstance(fasi, str) else list(fasi)
    if not richieste or any(f not in FASI for f in richieste):
        raise ErroreArchivio("scegli una o più fasi tra " + ", ".join(FASI))
    fasi = [f for f in FASI if f in richieste]
    scelte = list(VARIANTI_PREDEFINITE) if varianti is None else [varianti] if isinstance(varianti, str) else list(varianti)
    if not scelte or any(v not in VARIANTI for v in scelte):
        raise ErroreArchivio("scegli una o più varianti tra " + ", ".join(VARIANTI))
    varianti = [v for v in VARIANTI if v in scelte]
    istruzioni = (istruzioni or ISTRUZIONI_PREDEFINITE).strip()
    try:
        con_manuale = usa_manuale(istruzioni)
        impronte = impronte_comuni(istruzioni, varianti)
    except ValueError as e:
        raise ErroreArchivio(f"Non si può creare l'esecuzione: {e}.")
    progetti = list(dict.fromkeys(progetti or []))
    esempi = progetti if esempi is None else list(dict.fromkeys(esempi))
    v = verifica(progetti, fasi, esempi, varianti)
    errori = list(v["errori"])
    if any(con_esempi(x) for x in varianti):
        pochi = [p["nome"] for p in v["progetti"] if p["id"] in progetti
                 and len([e for e in esempi if e != p["id"]]) < MIN_ESEMPI]
        if pochi:
            errori.append(f"le varianti con esempi richiedono almeno {MIN_ESEMPI} "
                          f"{'progetto' if MIN_ESEMPI == 1 else 'progetti'} nello storico diversi dal progetto da "
                          f"contare (mancano per {', '.join(pochi)})")
    if errori:
        raise ErroreArchivio("Non si può creare l'esecuzione: " + "; ".join(errori) + ".")
    if con_manuale:
        testo_manuale()
    with _blocco:
        os.makedirs(CARTELLA, exist_ok=True)
        cid = f"cf{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
        while os.path.exists(os.path.join(CARTELLA, cid)):
            cid = f"cf{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
        cartella = os.path.join(CARTELLA, cid)
        os.makedirs(os.path.join(cartella, "celle"))
        config = {"id": cid, "nome": nome, "creata": adesso(), "progetti": progetti, "esempi": esempi,
                  "nomi": {p["id"]: p["nome"] for p in v["progetti"]}, "fasi": fasi, "ripetizioni": ripetizioni,
                  "varianti": varianti, "modello": modello_id, "effort": modelli.effort(voce),
                  "modello_nome": voce["nome"], "modello_config": modelli.riproducibile(voce), "prezzi": voce["prezzi"],
                  "istruzioni": istruzioni, "manuale": MANUALE if con_manuale else None, "impronte": impronte,
                  "seed": "ripetizione" if con_seed else None}
        scrivi_json(os.path.join(cartella, "istantanea.json"), istantanea(list(dict.fromkeys(progetti + esempi)), fasi))
        scrivi_json(os.path.join(cartella, "config.json"), config)
    return config


def leggi_config(cid):
    return leggi_json(os.path.join(_cartella(cid), "config.json"))


def salva_scheda_modello(cid, dati):
    """dati/cf/<id>/modello.json: il modello come lo descrive il servizio alla creazione (GET /models; con Ollama
    anche digest del file, dettagli e versione). Solo documentazione: non entra nei controlli né nei calcoli."""
    scrivi_json(os.path.join(_cartella(cid), "modello.json"), dati)


def leggi_scheda_modello(cid):
    percorso = os.path.join(_cartella(cid), "modello.json")
    return leggi_json(percorso) if os.path.exists(percorso) else None


def leggi_istantanea(cid):
    return leggi_json(os.path.join(_cartella(cid), "istantanea.json"))


def rinomina(cid, nome):
    nome = (nome or "").strip()
    if not nome or len(nome) > 80:
        raise ErroreArchivio("scrivi un nome di massimo 80 caratteri")
    with _blocco:
        percorso = os.path.join(_cartella(cid), "config.json")
        config = leggi_json(percorso)
        config["nome"] = nome
        scrivi_json(percorso, config)
    return config


def elimina(cid):
    shutil.rmtree(_cartella(cid))


def _cartella_cella(cid, cella_id):
    if not re.fullmatch(r"r\d+__[A-Za-z0-9_-]+?__(Proposal|Requirements|Design|Construction)__"
                        rf"({'|'.join(VARIANTI)})", cella_id or ""):
        raise ErroreArchivio("cella non valida")
    return os.path.join(_cartella(cid), "celle", cella_id)


def _scrivi(cartella, file):
    os.makedirs(cartella, exist_ok=True)
    for nome, contenuto in file.items():
        percorso = os.path.join(cartella, nome)
        if isinstance(contenuto, (dict, list)):
            scrivi_json(percorso, contenuto)
        else:
            with open(percorso, "w", encoding="utf-8") as f:
                f.write(contenuto)


def tentativi_falliti(cid, cella_id):
    cartella = os.path.join(_cartella_cella(cid, cella_id), "tentativi")
    if not os.path.isdir(cartella):
        return 0
    return sum(1 for n in os.listdir(cartella) if n.isdigit())


def salva_riuscita(cid, cella_id, file):
    cartella = _cartella_cella(cid, cella_id)
    if os.path.exists(os.path.join(cartella, "conteggio.json")):
        raise ErroreArchivio("la cella è già completata")
    temporanea = os.path.join(cartella, ".nuovo")
    shutil.rmtree(temporanea, ignore_errors=True)
    _scrivi(temporanea, file)
    for nome in os.listdir(temporanea):   # conteggio.json per ultimo: segna la cella come completata
        if nome != "conteggio.json":
            os.replace(os.path.join(temporanea, nome), os.path.join(cartella, nome))
    os.replace(os.path.join(temporanea, "conteggio.json"), os.path.join(cartella, "conteggio.json"))
    shutil.rmtree(temporanea, ignore_errors=True)


def salva_fallita(cid, cella_id, file):
    with _blocco:
        n = tentativi_falliti(cid, cella_id) + 1
        _scrivi(os.path.join(_cartella_cella(cid, cella_id), "tentativi", str(n)), file)
    return n


FINE_NON_RECUPERABILE = ("max_tokens", "refusal")


def rielabora(cid, prova=False):
    """Rilegge le risposte già salvate delle celle non riuscite, con il recupero (snapcv/recupero.py), senza
    richiamare il modello. Per ogni cella senza conteggio prova i tentativi nell'ordine in cui sono stati fatti e
    usa il primo leggibile: lo stesso tentativo che avrebbe contato se il recupero ci fosse stato dall'inizio.
    Le celle già completate non cambiano; i tentativi restano salvati. Non si usano le risposte troncate
    (max_tokens) o rifiutate. Con prova=True non scrive nulla. Restituisce l'elenco delle celle con l'esito."""
    config = leggi_config(cid)
    if not recupero.ammesso(config):
        raise ErroreArchivio("il recupero delle risposte vale solo per le esecuzioni con Gemma")
    esiti = []
    for c in celle(config):
        cartella = _cartella_cella(cid, c["id"])
        if os.path.exists(os.path.join(cartella, "conteggio.json")):
            continue
        n = tentativi_falliti(cid, c["id"])
        if not n:
            continue
        esito = {"cella": c["id"], "recuperata": False, "tentativo": None, "motivo": ""}
        for t in range(1, n + 1):
            dir_t = os.path.join(cartella, "tentativi", str(t))
            esecuzione = leggi_json(os.path.join(dir_t, "esecuzione.json"), {}) or {}
            percorso = os.path.join(dir_t, "risposta_grezza.txt")
            if not os.path.exists(percorso):
                esito["motivo"] = esito["motivo"] or "nessuna risposta salvata"
                continue
            if esecuzione.get("stop_reason") in FINE_NON_RECUPERABILE:
                esito["motivo"] = esito["motivo"] or f"risposta {'troncata' if esecuzione['stop_reason'] == 'max_tokens' else 'rifiutata'}"
                continue
            with open(percorso, encoding="utf-8") as f:
                testo = f.read()
            try:
                dati, conteggio, correzioni, rec = recupero.leggi(testo, leggi_risposta)
            except ValueError as e:
                esito["motivo"] = esito["motivo"] or str(e)
                continue
            esito.update({"recuperata": True, "tentativo": t, "motivo": "", "correzioni": rec or []})
            if not prova:
                nuova = {k: v for k, v in esecuzione.items() if k != "errore"}
                nuova.update({"anomalie": conteggio["anomalie"],
                              "risposta_recuperata": {"tentativo": t, "rielaborata": adesso(),
                                                      "errore_originale": esecuzione.get("errore"),
                                                      "correzioni": rec or []}})
                if correzioni:
                    nuova["json_riparato"] = correzioni
                file = {"risposta_grezza.txt": testo, "risposta.json": dati, "esecuzione.json": nuova,
                        "conteggio.json": conteggio}
                for nome in ("prompt.txt", "ragionamento.txt"):
                    if os.path.exists(os.path.join(dir_t, nome)):
                        with open(os.path.join(dir_t, nome), encoding="utf-8") as f:
                            file[nome] = f.read()
                salva_riuscita(cid, c["id"], file)
            break
        esiti.append(esito)
    return esiti


def leggi_conteggio(cid, cella_id):
    return leggi_json(os.path.join(_cartella_cella(cid, cella_id), "conteggio.json"))


def stato_cella(cid, cella_id, con_elementi=False):
    """Stato della cella; per le completate gli SP per sotto-categoria nelle due misure (gli elementi solo se
    richiesti, per non appesantire lo stato dell'esecuzione)."""
    cartella = _cartella_cella(cid, cella_id)
    falliti = tentativi_falliti(cid, cella_id)
    conteggio = leggi_json(os.path.join(cartella, "conteggio.json"))
    if conteggio is not None:
        sintesi = {m: conteggio[f"sp_{m}"] for m in MISURE}
        if con_elementi:
            sintesi["elementi"] = conteggio["elementi"]
        sintesi["anomalie"] = len(conteggio.get("anomalie") or [])
        return {"stato": "completata", "conteggio": sintesi,
                "esecuzione": leggi_json(os.path.join(cartella, "esecuzione.json"), {}), "falliti": falliti}
    if falliti:
        ultimo = leggi_json(os.path.join(cartella, "tentativi", str(falliti), "esecuzione.json"), {})
        return {"stato": "bloccata" if falliti >= MAX_TENTATIVI else "errore", "conteggio": None, "esecuzione": ultimo,
                "falliti": falliti}
    return {"stato": "da_eseguire", "conteggio": None, "esecuzione": None, "falliti": 0}


def costo_cella(cid, cella_id):
    cartella = _cartella_cella(cid, cella_id)
    totale = (leggi_json(os.path.join(cartella, "esecuzione.json"), {}) or {}).get("costo_stimato") or 0
    for n in range(1, tentativi_falliti(cid, cella_id) + 1):
        totale += (leggi_json(os.path.join(cartella, "tentativi", str(n), "esecuzione.json"), {}) or {}).get("costo_stimato") or 0
    return totale


def file_cella(cid, cella_id, nome, tentativo=None):
    if nome not in FILE_CELLA:
        raise ErroreArchivio("file non disponibile")
    cartella = _cartella_cella(cid, cella_id)
    if tentativo:
        cartella = os.path.join(cartella, "tentativi", str(int(tentativo)))
    percorso = os.path.join(cartella, nome)
    if not os.path.exists(percorso):
        raise ErroreArchivio("file non disponibile")
    return percorso


def elenco():
    os.makedirs(CARTELLA, exist_ok=True)
    out = []
    for cid in sorted(os.listdir(CARTELLA), reverse=True):
        config = leggi_json(os.path.join(CARTELLA, cid, "config.json"))
        if not config:
            continue
        tutte = celle(config)
        fatte = sum(1 for c in tutte if os.path.exists(os.path.join(CARTELLA, cid, "celle", c["id"], "conteggio.json")))
        out.append({"id": cid, "nome": config["nome"], "creata": config["creata"],
                    "progetti": [config["nomi"].get(p, p) for p in config["progetti"]],
                    "esempi": [config["nomi"].get(p, p) for p in config["esempi"]],
                    "ripetizioni": config["ripetizioni"], "fasi": config["fasi"], "varianti": varianti_di(config),
                    "istruzioni": config.get("istruzioni") or ISTRUZIONI_PREDEFINITE,
                    "manuale": config.get("manuale", MANUALE),
                    "modello": config["modello"], "effort": config["effort"], "celle": len(tutte), "completate": fatte})
    return out


def elementi(cid, config, pid, fase, codice=None):
    """Gli elementi di tutte le ripetizioni riuscite di un progetto e di una fase (per variante), filtrati per
    sotto-categoria se indicata."""
    out = {v: [] for v in varianti_di(config)}
    for c in celle(config):
        if c["progetto"] != pid or c["fase"] != fase:
            continue
        conteggio = leggi_conteggio(cid, c["id"])
        if conteggio is None:
            continue
        voci = [e for e in conteggio["elementi"] if codice is None or e["codice"] == codice]
        out[c["variante"]].append({"ripetizione": c["ripetizione"], "elementi": voci,
                                   "sp_documentati": conteggio["sp_documentati"], "sp_stimati": conteggio["sp_stimati"],
                                   "anomalie": conteggio.get("anomalie") or []})
    for v in out:
        out[v].sort(key=lambda x: x["ripetizione"])
    return out


# --- metriche --------------------------------------------------------------------------------------

METODI = ("esperto", "base") + VARIANTI
NOMI_METODI = {"esperto": "Esperto della stessa fase", "base": "Regola base (mediana degli esempi)", **NOMI_VARIANTI}


def metodi_di(config):
    """I concorrenti di un'esecuzione: esperto della fase, regola base e le varianti del modello scelte."""
    return ["esperto", "base"] + varianti_di(config)


def regola_base(ist, config, pid):
    """Per sotto-categoria, la mediana degli SP finali dei progetti dello storico (escluso quello da contare);
    None se lo storico è vuoto."""
    altri = esempi_di(config, pid)
    if not altri:
        return None
    return {c: float(statistics.median([ist["progetti"][p]["finale"].get(c, 0) for p in altri])) for c in CODICI}


def misure(stima, finale):
    """Errori di una stima (SP per sotto-categoria) rispetto al finale dell'esperto.
    - totale: |Σ stima − Σ finale| / Σ finale, e con segno;
    - per sotto-categoria: Σ|stima − finale| / Σ finale = classificazione + quantità, dove classificazione sono gli SP
      delle sotto-categorie dimenticate più quelli delle sotto-categorie in più, quantità |stima − finale| sulle
      sotto-categorie riconosciute;
    - presenza (SP > 0): giuste, in più, dimenticate."""
    F = sum(finale.get(c, 0) for c in CODICI)
    S = sum(stima.get(c, 0) for c in CODICI)
    classif = quant = 0.0
    tp = fp = fn = 0
    for c in CODICI:
        s, f = stima.get(c, 0) or 0, finale.get(c, 0) or 0
        if f > 0 and s > 0:
            quant += abs(s - f)
            tp += 1
        elif f > 0:
            classif += f
            fn += 1
        elif s > 0:
            classif += s
            fp += 1
    if not F:
        return None
    return {"stima": S, "finale": F, "errore_totale": abs(S - F) / F, "errore_totale_segno": (S - F) / F,
            "errore_sottocategorie": (classif + quant) / F, "errore_classificazione": classif / F,
            "errore_quantita": quant / F, "giuste": tp, "in_piu": fp, "dimenticate": fn, **_f1(tp, fp, fn)}


def _f1(tp, fp, fn):
    return {"precisione": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


ERRORI = ("errore_totale", "errore_totale_segno", "errore_sottocategorie", "errore_classificazione", "errore_quantita")


def _media(valori):
    v = [x for x in valori if x is not None]
    return sum(v) / len(v) if v else None


def _sintesi_risposte(lista):
    """Più risposte (misure di ripetizioni diverse): media degli errori, minimo e massimo dell'errore per
    sotto-categoria, F1 della presenza sommando giuste, in più e dimenticate."""
    if not lista:
        return None
    out = {k: _media([x[k] for x in lista]) for k in ERRORI + ("stima",)}
    out["finale"] = lista[0]["finale"]
    out["errore_min"] = min(x["errore_sottocategorie"] for x in lista)
    out["errore_max"] = max(x["errore_sottocategorie"] for x in lista)
    out["totale_min"] = min(x["errore_totale"] for x in lista)
    out["totale_max"] = max(x["errore_totale"] for x in lista)
    tp, fp, fn = (sum(x[k] for x in lista) for k in ("giuste", "in_piu", "dimenticate"))
    out.update({"giuste": tp, "in_piu": fp, "dimenticate": fn, **_f1(tp, fp, fn), "risposte": len(lista)})
    return out


def _minore(a, b):
    return a < b if a is not None and b is not None else None


def risultati(config, ist, stati):
    """stati: {id cella: stato_cella}. Per ogni fase, misura (SP documentati e stimati) e progetto: esperto della fase,
    regola base e le varianti del modello (ogni risposta conta: media sulle ripetizioni, con minimo e massimo).
    Il confronto usa, in ogni fase, i progetti con tutte le ripetizioni riuscite in tutte le varianti; l'esperto
    della fase solo dove ha valori per sotto-categoria (mai in Construction, dove è il riferimento); la regola base
    solo dove c'è uno storico."""
    R, progetti, fasi = config["ripetizioni"], config["progetti"], config["fasi"]
    V = varianti_di(config)
    metodi = metodi_di(config)
    risposte = {}   # (pid, fase, variante) -> {r: {misura: {codice: sp}}}
    for c in celle(config):
        st = stati[c["id"]]
        voce = risposte.setdefault((c["progetto"], c["fase"], c["variante"]), {})
        if st["stato"] == "completata":
            voce[c["ripetizione"]] = {m: st["conteggio"][m] for m in MISURE}
    base = {pid: regola_base(ist, config, pid) for pid in progetti}
    per_fase = {}
    for fase in fasi:
        per_misura = {}
        for misura in MISURE:
            righe = []
            for pid in progetti:
                finale = ist["progetti"][pid]["finale"]
                riga = {"id": pid, "nome": ist["progetti"][pid]["nome"], "finale": finale,
                        "totale_finale": sum(finale.values()), "metodi": {}, "valori": {}}
                esp = (ist["progetti"][pid].get("esperto_fasi") or {}).get(fase) if fase in FASI_ESPERTO else None
                riga["valori"]["esperto"] = esp
                riga["metodi"]["esperto"] = {"completo": esp is not None, **(misure(esp, finale) or {})} if esp is not None \
                    else {"completo": False}
                riga["valori"]["base"] = base[pid]
                riga["metodi"]["base"] = {"completo": True, **(misure(base[pid], finale) or {})} if base[pid] is not None \
                    else {"completo": False}
                for v in V:
                    rip = risposte[(pid, fase, v)]
                    singole = {r: misure(rip[r][misura], finale) for r in sorted(rip)}
                    sint = _sintesi_risposte([x for x in singole.values() if x]) or {}
                    riga["metodi"][v] = {"completo": len(rip) == R, "ripetizioni_riuscite": len(rip), **sint,
                                         "per_ripetizione": {r: x["errore_sottocategorie"] for r, x in singole.items() if x},
                                         "totale_per_ripetizione": {r: x["errore_totale"] for r, x in singole.items() if x}}
                    riga["valori"][v] = {c: _media([rip[r][misura][c] for r in rip]) for c in CODICI} if rip else None
                    riga["valori"][f"{v}_min"] = {c: min(rip[r][misura][c] for r in rip) for c in CODICI} if rip else None
                    riga["valori"][f"{v}_max"] = {c: max(rip[r][misura][c] for r in rip) for c in CODICI} if rip else None
                    riga["valori"][f"{v}_si"] = {c: sum(1 for r in rip if rip[r][misura][c] > 0) for c in CODICI}
                righe.append(riga)
            confrontabili = [r for r in righe if all(r["metodi"][v]["completo"] for v in V) and r["totale_finale"]]
            sintesi = {}
            for m in metodi:
                usati = [r for r in confrontabili if r["metodi"][m]["completo"]]
                x = {"progetti": len(usati)}
                if usati:
                    x.update({k: _media([r["metodi"][m][k] for r in usati]) for k in ERRORI})
                    tp, fp, fn = (sum(r["metodi"][m][k] for r in usati) for k in ("giuste", "in_piu", "dimenticate"))
                    x.update({"giuste": tp, "in_piu": fp, "dimenticate": fn, **_f1(tp, fp, fn)})
                if m in V and usati:
                    per_rip = []
                    for r in range(1, R + 1):
                        per_rip.append(_media([riga["metodi"][m]["per_ripetizione"].get(r) for riga in usati]))
                    cumulata, somma = [], 0.0
                    for i, e in enumerate(per_rip, start=1):
                        somma += e or 0
                        cumulata.append(somma / i)
                    validi = [e for e in per_rip if e is not None]
                    x.update({"per_ripetizione": per_rip, "cumulata": cumulata,
                              "errore_min": min(validi) if validi else None, "errore_max": max(validi) if validi else None,
                              "risposte_per_progetto": R})
                sintesi[m] = x
            n = len(confrontabili)
            letture = None
            if n:
                e = {m: sintesi[m].get("errore_sottocategorie") if sintesi[m]["progetti"] == n else None for m in metodi}

                def migliorati(a, b):
                    return sum(1 for r in confrontabili
                               if r["metodi"][a]["errore_sottocategorie"] < r["metodi"][b]["errore_sottocategorie"])

                esperto_completo = fase in FASI_ESPERTO and sintesi["esperto"]["progetti"] == n
                letture = {"progetti": n, "esperto_confrontabile": esperto_completo,
                           "leggere_serve": _minore(e.get("senza"), e.get("base")),
                           "esempi_servono": None, "progetti_migliorati_con_esempi": None}
                if "senza" in V and "con" in V:
                    letture["progetti_migliorati_con_esempi"] = migliorati("con", "senza")
                    letture["esempi_servono"] = bool(_minore(e["con"], e["senza"]) and _minore(e["con"], e.get("base"))
                                                     and letture["progetti_migliorati_con_esempi"] > n / 2)
                for v in V:
                    letture[f"{v}_supera_esperto"] = _minore(e[v], e["esperto"]) if esperto_completo else None
                # il finale dell'esperto del progetto da contare avvicina la stima al finale? (stessa variante di esempi)
                letture["finale_esperto"] = {}
                for senza_esp, con_esp in (("senza", "senza-esperto"), ("con", "con-esperto")):
                    if senza_esp in V and con_esp in V:
                        letture["finale_esperto"][senza_esp] = {
                            "avvicina": _minore(e[con_esp], e[senza_esp]), "errore_senza": e[senza_esp],
                            "errore_con": e[con_esp], "progetti_migliorati": migliorati(con_esp, senza_esp)}
                # la stima dell'esperto nella fase: avvicina il modello al finale? e il modello migliora quella stima?
                letture["esperto_fase"], letture["rispetto_esperto_fase"] = {}, {}
                for senza_esp, con_esp in zip(("senza", "con"), VARIANTI_ESPERTO_FASE):
                    if senza_esp in V and con_esp in V:
                        letture["esperto_fase"][senza_esp] = {
                            "avvicina": _minore(e[con_esp], e[senza_esp]), "errore_senza": e[senza_esp],
                            "errore_con": e[con_esp], "progetti_migliorati": migliorati(con_esp, senza_esp)}
                    if con_esp in V and esperto_completo:
                        scarti = [r["metodi"][con_esp]["errore_sottocategorie"] - r["metodi"]["esperto"]["errore_sottocategorie"]
                                  for r in confrontabili]
                        letture["rispetto_esperto_fase"][con_esp] = {
                            "migliorati": sum(1 for x in scarti if x < -1e-9),
                            "uguali": sum(1 for x in scarti if abs(x) <= 1e-9),
                            "peggiorati": sum(1 for x in scarti if x > 1e-9)}
            sottocategorie = []
            for c in CODICI:
                voce = {"codice": c, "nome": NOMI[c], "finale": sum(r["finale"].get(c, 0) for r in confrontabili),
                        "presente_in": [r["id"] for r in confrontabili if r["finale"].get(c, 0) > 0],
                        "per_progetto": {}, "metodi": {}}
                for r in confrontabili:
                    val = r["valori"]
                    voce["per_progetto"][r["id"]] = {
                        "finale": r["finale"].get(c, 0),
                        "esperto": None if val["esperto"] is None else val["esperto"].get(c, 0),
                        "base": None if val["base"] is None else val["base"][c],
                        **{v: val[v][c] for v in V}, **{f"{v}_min": val[f"{v}_min"][c] for v in V},
                        **{f"{v}_max": val[f"{v}_max"][c] for v in V}, **{f"{v}_si": val[f"{v}_si"][c] for v in V}}
                for m in metodi:
                    usati = [r for r in confrontabili if r["valori"].get(m) is not None]
                    if not usati:
                        voce["metodi"][m] = None
                        continue
                    if m in V:
                        # scarto assoluto medio per risposta, sommato sui progetti
                        assoluto = sum(_media([abs(risposte[(r["id"], fase, m)][k][misura][c] - r["finale"].get(c, 0))
                                               for k in risposte[(r["id"], fase, m)]]) for r in usati)
                        per_rip = [sum(abs(risposte[(r["id"], fase, m)][k][misura][c] - r["finale"].get(c, 0)) for r in usati)
                                   if all(k in risposte[(r["id"], fase, m)] for r in usati) else None
                                   for k in range(1, R + 1)]
                        si = sum(r["valori"][f"{m}_si"][c] for r in usati) / R
                    else:
                        assoluto = sum(abs(r["valori"][m].get(c, 0) - r["finale"].get(c, 0)) for r in usati)
                        per_rip = None
                        si = sum(1 for r in usati if r["valori"][m].get(c, 0) > 0)
                    stimato = sum((r["valori"][m].get(c, 0) or 0) for r in usati)
                    voce["metodi"][m] = {"progetti": len(usati), "scarto_assoluto": assoluto, "stima": stimato,
                                         "presenti": si,
                                         "errore": assoluto / voce["finale"] if voce["finale"] else None,
                                         "per_ripetizione": per_rip}
                sottocategorie.append(voce)
            per_misura[misura] = {"progetti": righe, "confrontabili": [r["id"] for r in confrontabili],
                                  "sintesi": sintesi, "letture": letture, "sottocategorie": sottocategorie}
        per_fase[fase] = per_misura
    return {"fasi": fasi, "ripetizioni": R, "per_fase": per_fase, "metodi": metodi, "varianti": V,
            "nomi_metodi": NOMI_METODI, "misure": list(MISURE), "nomi_misure": NOMI_MISURE, "base": base}
