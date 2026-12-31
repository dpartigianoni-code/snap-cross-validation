#!/usr/bin/env python3
"""SNAP cross-validation: conteggio per fase con più modelli LLM.

Avvio:  python app.py   (si apre il browser su http://127.0.0.1:5050)
Sezioni: Progetti (documenti per fase, confine, processi, partizioni, SP dell'esperto), Conteggio per fase
(esecuzioni della cross-validation), Modelli (modelli.json e chiavi API nel file .env).
"""
import csv
import io
import json
import logging
import os
import queue
import socket
import sys
import threading
import time
import traceback
import webbrowser

from flask import Flask, Response, jsonify, request, send_file, send_from_directory

from snapcv import DOCUMENTI_FASE, FASI, NOMI_DOCUMENTI, RADICE, archivio, cf, excel, manuale, modelli, recupero
from snapcv.catalogo import CATEGORIE, SOTTOCATEGORIE
from snapcv.client import ErroreModello, client, scheda
from snapcv.documenti import ErroreDocumento, codice_ammesso, estrai_testo, file_da_zip, togli_radice_comune
from snapcv.util import ErroreArchivio, adesso, estrai_json

app = Flask(__name__, static_folder=os.path.join(RADICE, "static"), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024
app.config["MAX_FORM_PARTS"] = 50_000             # cartelle di codice con molti file
app.config["MAX_FORM_MEMORY_SIZE"] = 50 * 1024 * 1024
app.json.ensure_ascii = False
app.json.sort_keys = False

CARATTERI_PER_TOKEN = 3.5   # stima dei token quando il provider non li conta (la voce può indicarne un'altra)


class ErroreRichiesta(Exception):
    def __init__(self, messaggio, stato=400, dati=None):
        super().__init__(messaggio)
        self.stato, self.dati = stato, dati or {}


@app.errorhandler(ErroreRichiesta)
def _errore_richiesta(e):
    return jsonify({"errore": str(e), **e.dati}), e.stato


@app.errorhandler(ErroreArchivio)
@app.errorhandler(ErroreDocumento)
@app.errorhandler(ErroreModello)
@app.errorhandler(ValueError)
def _errore_noto(e):
    return jsonify({"errore": str(e)}), 400


@app.errorhandler(413)
def _troppo_grande(e):
    return jsonify({"errore": "file troppo grande (massimo 300 MB per caricamento)"}), 413


@app.get("/")
def pagina():
    return send_from_directory(os.path.join(RADICE, "static"), "index.html")


@app.get("/api/info")
def info():
    try:
        cf.leggi_modello()
        prompt_ok, prompt_errore = True, None
    except ValueError as e:
        prompt_ok, prompt_errore = False, str(e)
    return jsonify({"fasi": FASI, "documenti_fase": DOCUMENTI_FASE, "nomi_documenti": NOMI_DOCUMENTI,
                    "sottocategorie": SOTTOCATEGORIE, "categorie": CATEGORIE, "tipi_sviluppo": archivio.TIPI_SVILUPPO,
                    "manuale": manuale.stato(), "prompt": {"file": os.path.basename(cf.FILE_MODELLO), "ok": prompt_ok,
                                                          "errore": prompt_errore}, "istruzioni": cf.elenco_istruzioni()})


# --- progetti ----------------------------------------------------------------------------------

def _esecuzioni_del_progetto(pid):
    """Esecuzioni del conteggio per fase che usano il progetto, da contare o come esempio, con le celle rimaste:
    se il progetto cambia, quelle celle non si possono più eseguire."""
    out = []
    for e in cf.elenco():
        config = cf.leggi_config(e["id"])
        if pid in config["progetti"] or pid in config["esempi"]:
            out.append({"id": e["id"], "nome": e["nome"], "rimaste": e["celle"] - e["completate"],
                        "ruolo": "da contare" + (" ed esempio" if pid in config["esempi"] else "")
                        if pid in config["progetti"] else "esempio"})
    return out


@app.get("/api/progetti")
def elenco_progetti():
    return jsonify(archivio.elenco())


@app.post("/api/progetti")
def crea_progetto():
    dati = request.get_json(force=True)
    progetto = archivio.crea(dati.get("nome"), copia_da=dati.get("copia_da") or None)
    return jsonify(progetto), 201


@app.get("/api/progetti/<pid>")
def leggi_progetto(pid):
    progetto = archivio.leggi(pid)
    inclusi, esclusi = archivio.info_codice(pid, progetto.get("includi_test", False))
    return jsonify({"progetto": progetto, "codice": {"inclusi": inclusi, "esclusi": esclusi},
                    "esperto": archivio.leggi_esperto(pid), "esecuzioni": _esecuzioni_del_progetto(pid)})


@app.put("/api/progetti/<pid>")
def aggiorna_progetto(pid):
    archivio.aggiorna(pid, request.get_json(force=True))
    return leggi_progetto(pid)


@app.delete("/api/progetti/<pid>")
def elimina_progetto(pid):
    usato = _esecuzioni_del_progetto(pid)
    if usato:
        raise ErroreRichiesta("il progetto è usato dalle esecuzioni " + ", ".join(f"«{e['nome']}»" for e in usato)
                              + ": per non perderne i dati non si può eliminare")
    archivio.elimina(pid)
    return jsonify({"ok": True})


@app.post("/api/progetti/<pid>/documenti/<tipo>")
def carica_documento(pid, tipo):
    if tipo not in archivio.TIPI_TESTO:
        raise ErroreRichiesta("documento non valido")
    if "file" in request.files:
        f = request.files["file"]
        testo = estrai_testo(f.filename, f.read())
        nome = f.filename
    else:
        dati = request.get_json(force=True)
        testo = (dati.get("testo") or "").replace("\r\n", "\n").strip()
        nome = "testo incollato"
        if not testo:
            raise ErroreRichiesta("il testo è vuoto")
    archivio.salva_documento(pid, tipo, nome, testo)
    return leggi_progetto(pid)


@app.get("/api/progetti/<pid>/documenti/<tipo>")
def leggi_documento(pid, tipo):
    if tipo == "codice":
        progetto = archivio.leggi(pid)
        inclusi, esclusi = archivio.info_codice(pid, progetto.get("includi_test", False))
        return jsonify({"inclusi": inclusi, "esclusi": esclusi})
    if tipo not in archivio.TIPI_TESTO:
        raise ErroreRichiesta("documento non valido")
    return jsonify({"testo": archivio.testo_documento(pid, tipo)})


@app.delete("/api/progetti/<pid>/documenti/<tipo>")
def elimina_documento(pid, tipo):
    archivio.elimina_documento(pid, tipo)
    return leggi_progetto(pid)


@app.post("/api/progetti/<pid>/codice")
def carica_codice(pid):
    archivio.leggi(pid)
    if "zip" in request.files:
        z = request.files["zip"]
        archivio.salva_codice(pid, file_da_zip(z.read()), z.filename)
    else:
        file = request.files.getlist("file")
        percorsi = json.loads(request.form.get("percorsi") or "[]")
        if not file or len(percorsi) != len(file):
            raise ErroreRichiesta("nessun file ricevuto")
        percorsi = togli_radice_comune(percorsi)
        origine = request.form.get("origine") or "cartella"
        coppie = ((p, f.read()) for p, f in zip(percorsi, file) if codice_ammesso(p))
        archivio.salva_codice(pid, coppie, origine)
    return leggi_progetto(pid)


@app.put("/api/progetti/<pid>/esperto/<fase>")
def salva_esperto(pid, fase):
    return jsonify(archivio.salva_esperto(pid, fase, request.get_json(force=True) or {}))


# --- modelli e chiavi --------------------------------------------------------------------------

@app.get("/api/modelli")
def elenco_modelli():
    chiavi = modelli.stato_chiavi()
    voci = []
    for v in modelli.elenco():
        voci.append({"id": v["id"], "nome": v["nome"], "provider": v["provider"], "modello": v["modello"],
                     "endpoint": v["endpoint"], "chiave_env": v["chiave_env"], "parametri": v["parametri"],
                     "prezzi": v["prezzi"], "contesto_token": v.get("contesto_token"), "gratuito": v.get("gratuito"),
                     "note": v.get("note", ""), "effort": modelli.effort(v),
                     "chiave_presente": (not v["chiave_env"]) or chiavi.get(v["chiave_env"], {}).get("presente", False)})
    return jsonify({"modelli": voci, "chiavi": chiavi, "file": os.path.basename(modelli.FILE_MODELLI)})


@app.put("/api/chiavi/<nome>")
def salva_chiave(nome):
    modelli.salva_chiave(nome, (request.get_json(force=True) or {}).get("valore"))
    return elenco_modelli()


@app.post("/api/modelli/<mid>/verifica")
def verifica_modello(mid):
    voce = modelli.trova(mid)
    client(voce).verifica(voce, modelli.chiave(voce["chiave_env"])[0])
    return jsonify({"ok": True, "messaggio": f"{voce['nome']} risponde."})


# --- esecutore: una coda per provider ed endpoint ----------------------------------------------
# Le celle dello stesso servizio partono una alla volta, nell'ordine di avvio, così le ripetizioni di una cella
# riusano la cache dei prefissi; servizi diversi (es. Claude e un modello locale) lavorano in parallelo.
blocco_lavori = threading.Lock()
_corsie = {}


def _corsia(voce):
    return f"{voce['provider']}|{voce['endpoint']}"


def _ciclo(coda):
    while True:
        funzione, argomenti = coda.get()
        try:
            funzione(*argomenti)
        except Exception:
            traceback.print_exc()
        finally:
            coda.task_done()


def _accoda(corsia, funzione, argomenti):
    with blocco_lavori:
        if corsia not in _corsie:
            _corsie[corsia] = queue.Queue()
            threading.Thread(target=_ciclo, args=(_corsie[corsia],), daemon=True).start()
        coda = _corsie[corsia]
    coda.put((funzione, argomenti))


# --- conteggio per fase con cross-validation -----------------------------------------------------
STATI_ATTIVI = ("in_coda", "preparazione", "invio", "ragionamento", "scrittura", "elaborazione")
lavori_cf = {}
generazione_cf = {}


def _cf_aggiorna(cid, cella_id, **campi):
    with blocco_lavori:
        lavori_cf[(cid, cella_id)] = {**lavori_cf.get((cid, cella_id), {}), **campi}


def _cf_cambiamenti(config, ist):
    cambiati = cf.cambiamenti(ist)
    istruzioni = config.get("istruzioni") or cf.ISTRUZIONI_PREDEFINITE
    try:
        attuali = cf.impronte_comuni(istruzioni)
    except ValueError as e:
        return cambiati + [f"istruzioni non valide: {e}"]
    nomi = {"istruzioni": f"istruzioni e catalogo (prompt/{istruzioni})", "manuale": "manuale ridotto",
            "esperto": f"blocco del risultato dell'esperto (prompt/{os.path.basename(cf.FILE_ESPERTO)})",
            "esperto_fase": f"blocco della stima dell'esperto nella fase (prompt/{os.path.basename(cf.FILE_ESPERTO_FASE)})"}
    return cambiati + [nomi.get(k, k) for k, v in config["impronte"].items() if attuali.get(k) != v] \
        + cf.cambiamenti_modello(config)


def _cf_richiesta(config, ist, c):
    pacc = cf.pacchetto(ist, config, c["progetto"], c["variante"], c["fase"])
    testo_man = cf.manuale_di(config)
    testo, blocchi = cf.componi(pacc, testo_man, config.get("istruzioni"))
    comuni = cf.testi_comuni(testo_man, config.get("istruzioni"), esperto="esperto_finale" in pacc,
                             esperto_fase="stima_esperto_fase" in pacc)
    controlli = cf.controlli(pacc, blocchi, ist, config, comuni)
    return pacc, testo, blocchi, controlli


def _token_stimati(caratteri, voce=None):
    """Token stimati dai caratteri: la voce del modello può indicare «caratteri_per_token» (più basso = stima più
    prudente); altrimenti 3,5."""
    return round(caratteri / float((voce or {}).get("caratteri_per_token") or CARATTERI_PER_TOKEN))


def _riserva_output(voce):
    """Token massimi della risposta secondo i parametri della voce: occupano anche loro il contesto."""
    p = voce.get("parametri") or {}
    for k in ("num_predict", "max_tokens", "max_completion_tokens"):
        if isinstance(p.get(k), (int, float)) and p[k] > 0:
            return int(p[k])
    return 0


def _oltre_contesto(voce, caratteri):
    """Messaggio se la richiesta (stima dei token) più la risposta massima supera il contesto della voce, altrimenti
    None. Con un modello locale il contesto lo decide il server (num_ctx di Ollama, -c di llama-server): se la
    richiesta non ci sta, il server può tagliarla senza avvisare."""
    contesto = voce.get("contesto_token")
    if not contesto:
        return None
    token, riserva = _token_stimati(caratteri, voce), _riserva_output(voce)
    if token + riserva <= contesto:
        return None
    n = lambda x: f"{x:,}".replace(",", ".")   # noqa: E731
    return (f"circa {n(token)} token di richiesta" + (f" più {n(riserva)} di risposta massima" if riserva else "")
            + f", oltre il contesto del modello ({n(contesto)} token)")


def _lavoro_cf(cid, cella_id, generazione):
    if generazione_cf.get(cid) != generazione:
        with blocco_lavori:
            if lavori_cf.get((cid, cella_id), {}).get("generazione") == generazione:
                lavori_cf.pop((cid, cella_id), None)
        return
    inizio = time.time()
    _cf_aggiorna(cid, cella_id, stato="preparazione", partito=inizio)
    esecuzione = {"inizio": adesso()}
    testo = risposta = ragionamento = None
    try:
        config, ist = cf.leggi_config(cid), cf.leggi_istantanea(cid)
        voce = cf.voce_modello(config)
        esecuzione.update({"modello_id": voce["id"], "provider": voce["provider"], "endpoint": voce["endpoint"],
                           "modello_richiesto": voce["modello"], "parametri": voce["parametri"],
                           "effort": modelli.effort(voce), "max_tokens": voce["parametri"].get("max_tokens")})
        c = cf.cella(config, cella_id)
        seed = cf.seed_della_cella(config, c["ripetizione"])
        esecuzione["seed"] = seed
        stato = cf.stato_cella(cid, cella_id)["stato"]
        if stato in ("completata", "bloccata"):
            _cf_aggiorna(cid, cella_id, stato="completato" if stato == "completata" else "errore", fine=time.time())
            return
        cambiati = cf.cambiamenti_modello(config)
        if cambiati:
            raise ErroreModello("Richiesta non inviata: " + "; ".join(cambiati) + ".")
        _, testo, blocchi, controlli = _cf_richiesta(config, ist, c)
        esecuzione.update({"controlli": controlli, "caratteri_prompt": len(testo), "tentativo": cf.tentativi_falliti(cid, cella_id) + 1})
        falliti = [x for x in controlli if not x["ok"]]
        if falliti:
            raise ErroreModello("Richiesta non inviata: controlli anti-leakage non superati ("
                                + "; ".join(f"{x['voce']}: {x['dettaglio']}" for x in falliti) + ").")
        oltre = _oltre_contesto(voce, len(testo))
        if oltre:
            raise ErroreModello(f"Richiesta non inviata: {oltre}.")
        esecuzione["token_stimati"] = _token_stimati(len(testo), voce)

        def avanzamento(stato, dettaglio=""):
            _cf_aggiorna(cid, cella_id, stato=stato, dettaglio=dettaglio)

        # il seed della ripetizione si aggiunge solo alla richiesta: la voce salvata e i controlli non cambiano
        voce_richiesta = {**voce, "parametri": {**voce["parametri"], "seed": seed}} if seed is not None else voce
        risposta, uso = client(voce).esegui(voce_richiesta, modelli.chiave(voce["chiave_env"])[0], blocchi, avanzamento)
        tracce = uso.pop("tracce", None) or {}
        ragionamento = tracce.pop("testo_ragionamento", None)   # in un file a parte: ragionamento.txt
        esecuzione.update({"modello": uso.pop("modello"), "stop_reason": uso.pop("stop_reason"),
                           "tracce": tracce, "uso": uso,
                           "costo_stimato": modelli.costo(uso, voce["prezzi"])})
        _cf_aggiorna(cid, cella_id, stato="elaborazione")
        if esecuzione["stop_reason"] == "max_tokens":
            raise ErroreModello("La risposta è stata troncata perché ha superato max_tokens: per un valore più alto "
                                "aggiungi in modelli.json una voce nuova e crea un'esecuzione nuova.")
        if esecuzione["stop_reason"] == "refusal":
            raise ErroreModello("Il modello ha rifiutato la richiesta.")
        try:
            # lettura normale e, solo se fallisce, recupero della chiave del codice e delle parentesi
            if recupero.ammesso(voce):   # solo Gemma
                dati, conteggio, correzioni, recuperata = recupero.leggi(risposta, cf.leggi_risposta)
            else:
                (dati, correzioni), recuperata = estrai_json(risposta), None
                conteggio = cf.leggi_risposta(dati)
        except ValueError as e:
            raise ErroreModello(f"Risposta non utilizzabile: {e}. La risposta è salvata nel tentativo.")
        esecuzione.update({"fine": adesso(), "durata_secondi": round(time.time() - inizio),
                           "anomalie": conteggio["anomalie"]})
        if correzioni:
            esecuzione["json_riparato"] = correzioni
        if recuperata:
            esecuzione["risposta_recuperata"] = {"tentativo": esecuzione.get("tentativo"), "correzioni": recuperata}
        cf.salva_riuscita(cid, cella_id, {"prompt.txt": testo, "risposta_grezza.txt": risposta, "risposta.json": dati,
                                          "esecuzione.json": esecuzione, "conteggio.json": conteggio,
                                          **({"ragionamento.txt": ragionamento} if ragionamento else {})})
        _cf_aggiorna(cid, cella_id, stato="completato", fine=time.time())
    except Exception as e:
        noto = isinstance(e, (ErroreModello, ErroreArchivio, ValueError))
        messaggio = str(e) if noto else f"Errore imprevisto: {e}"
        if not noto:
            traceback.print_exc()
        esecuzione.update({"fine": adesso(), "durata_secondi": round(time.time() - inizio), "errore": messaggio})
        file = {"esecuzione.json": esecuzione}
        if testo:
            file["prompt.txt"] = testo
        if risposta is not None:
            file["risposta_grezza.txt"] = risposta
        if ragionamento:
            file["ragionamento.txt"] = ragionamento
        try:
            cf.salva_fallita(cid, cella_id, file)
        except Exception:
            traceback.print_exc()
        _cf_aggiorna(cid, cella_id, stato="errore", errore=messaggio, fine=time.time())


def _cf_stato(cid):
    config, ist = cf.leggi_config(cid), cf.leggi_istantanea(cid)
    with blocco_lavori:
        attivi = dict(lavori_cf)
    in_coda = sorted((v["accodato"], k) for k, v in attivi.items() if v.get("stato") == "in_coda")
    posizioni = {k: i + 1 for i, (_, k) in enumerate(in_coda)}
    generazione = generazione_cf.get(cid)
    stati, celle, costo = {}, [], 0.0
    conteggio = {"completata": 0, "errore": 0, "bloccata": 0, "in_corso": 0, "da_eseguire": 0}
    anomalie = 0
    for c in cf.celle(config):
        st = cf.stato_cella(cid, c["id"])
        stati[c["id"]] = st
        e = st["esecuzione"] or {}
        stato = st["stato"]
        lav = attivi.get((cid, c["id"]))
        if lav and lav.get("stato") in STATI_ATTIVI and (lav["stato"] != "in_coda" or lav.get("generazione") == generazione):
            stato = lav["stato"]
        conteggio[stato if stato in conteggio else "in_corso"] += 1
        costo_cella = cf.costo_cella(cid, c["id"])
        costo += costo_cella
        n_anomalie = (st["conteggio"] or {}).get("anomalie") or 0
        anomalie += n_anomalie
        celle.append({**c, "stato": stato, "errore": e.get("errore") if st["stato"] in ("errore", "bloccata") else None,
                      "falliti": st["falliti"], "costo": costo_cella or None, "durata": e.get("durata_secondi"),
                      "anomalie": n_anomalie, "posizione": posizioni.get((cid, c["id"])),
                      "recuperata": bool(st["stato"] == "completata" and e.get("risposta_recuperata")),
                      "totale_documentati": sum((st["conteggio"] or {}).get("documentati", {}).values()) if st["conteggio"] else None,
                      "secondi": round(time.time() - lav["partito"]) if lav and lav.get("partito") and stato in STATI_ATTIVI else None})
    tipi = {}
    for pid in config["progetti"]:
        try:
            tipi[pid] = archivio.leggi(pid)["tipo_sviluppo"]
        except ErroreArchivio:
            tipi[pid] = ""
    return {"config": config, "modello": modelli.del_config(config), "celle": celle, "conteggio": conteggio,
            "costo_totale": round(costo, 4), "in_corso": conteggio["in_corso"] > 0,
            "cambiamenti": _cf_cambiamenti(config, ist), "anomalie": anomalie, "recupero": recupero.ammesso(config), "max_tentativi": cf.MAX_TENTATIVI,
            "tipi_sviluppo": tipi, "risultati": cf.risultati(config, ist, stati)}


@app.get("/api/cf/verifica")
def cf_verifica():
    def stato_blocco(leggi, percorso):
        try:
            leggi()
            return {"ok": True, "file": os.path.basename(percorso)}
        except ValueError as e:
            return {"ok": False, "file": os.path.basename(percorso), "errore": str(e)}

    return jsonify({**cf.verifica(), "ripetizioni_max": cf.RIPETIZIONI_MAX,
                    "ripetizioni_predefinite": cf.RIPETIZIONI_PREDEFINITE, "min_progetti": cf.MIN_PROGETTI,
                    "min_esempi": cf.MIN_ESEMPI, "fasi": list(cf.FASI), "varianti": list(cf.VARIANTI),
                    "varianti_predefinite": list(cf.VARIANTI_PREDEFINITE), "nomi_varianti": cf.NOMI_VARIANTI,
                    "istruzioni": cf.elenco_istruzioni(), "istruzioni_predefinite": cf.ISTRUZIONI_PREDEFINITE,
                    "blocco_esperto": stato_blocco(cf.leggi_blocco_esperto, cf.FILE_ESPERTO),
                    "blocco_esperto_fase": stato_blocco(cf.leggi_blocco_esperto_fase, cf.FILE_ESPERTO_FASE)})


@app.get("/api/cf")
def cf_elenco():
    return jsonify(cf.elenco())


@app.post("/api/cf")
def cf_crea():
    d = request.get_json(force=True) or {}
    if not d.get("modello"):
        raise ErroreRichiesta("scegli il modello")
    config = cf.crea(d.get("nome"), d.get("progetti"), d.get("ripetizioni", cf.RIPETIZIONI_PREDEFINITE),
                     d.get("modello"), d.get("fasi"), d.get("esempi"), d.get("varianti"), d.get("istruzioni"))
    # descrizione del modello data dal servizio al momento della creazione (id, quantizzazione, digest con Ollama):
    # documenta l'esecuzione e non la blocca se il servizio non risponde
    voce = cf.voce_modello(config)
    cf.salva_scheda_modello(config["id"], scheda(voce, modelli.chiave(voce["chiave_env"])[0]))
    return jsonify(config), 201


@app.get("/api/cf/<cid>")
def cf_leggi(cid):
    return jsonify(_cf_stato(cid))


@app.put("/api/cf/<cid>")
def cf_rinomina(cid):
    return jsonify(cf.rinomina(cid, (request.get_json(force=True) or {}).get("nome")))


@app.delete("/api/cf/<cid>")
def cf_elimina(cid):
    if _cf_stato(cid)["in_corso"]:
        raise ErroreRichiesta("ferma l'esecuzione e attendi la fine della cella in corso prima di eliminarla")
    generazione_cf[cid] = generazione_cf.get(cid, 0) + 1
    cf.elimina(cid)
    return jsonify({"eliminata": True})


def _cf_filtro(config, dati):
    """Fasi, progetti da stimare e varianti da eseguire scelti dall'utente (None = tutti), da un dizionario con
    liste o stringhe separate da virgole."""
    out = {}
    for chiave, ammessi, nome in (("fasi", config["fasi"], "fasi"), ("progetti", config["progetti"], "progetti"),
                                  ("varianti", cf.varianti_di(config), "varianti")):
        valore = (dati or {}).get(chiave)
        if valore is None:
            out[chiave] = None
            continue
        if isinstance(valore, str):
            valore = [x for x in valore.split(",") if x]
        if not isinstance(valore, list) or not valore or any(x not in ammessi for x in valore):
            raise ErroreRichiesta(f"{nome} non valide: scegline almeno una tra quelle dell'esecuzione"
                                  if nome != "progetti" else
                                  "progetti non validi: scegline almeno uno tra quelli dell'esecuzione")
        out[chiave] = [x for x in ammessi if x in valore]
    return out


def _cf_da_eseguire(cid, config, filtro=None):
    return [c for c in cf.filtra_celle(config, cf.celle(config), **(filtro or {}))
            if cf.stato_cella(cid, c["id"])["stato"] in ("da_eseguire", "errore")]


def _cf_lunghezze(config, ist, da_fare):
    """Lunghezza dei blocchi di ogni gruppo (progetto, fase, variante), uguali in tutte le ripetizioni, con il nome
    di ogni blocco."""
    lunghezze = {}
    for c in da_fare:
        chiave = (c["progetto"], c["fase"], c["variante"])
        if chiave not in lunghezze:
            pacc, _, blocchi, _ = _cf_richiesta(config, ist, c)
            lunghezze[chiave] = list(zip(cf.nomi_blocchi(pacc), (len(t) for t, _ in blocchi)))
    return lunghezze


def _cf_troppo_lunghe(config, lunghezze):
    """Gruppi di celle oltre il contesto del modello (stima dei token più la risposta massima)."""
    try:
        voce = cf.voce_modello(config)
    except ErroreArchivio:
        return []
    out = []
    for (p, f, v), blocchi in lunghezze.items():
        oltre = _oltre_contesto(voce, sum(n for _, n in blocchi))
        if oltre:
            out.append(f"{config['nomi'].get(p, p)} {f} {cf.nome_breve_variante(v)} ({oltre})")
    return out


def _chiave_cache(nome, c):
    """Chiave del prefisso in cache di un blocco: blocchi uguali con lo stesso prefisso si rileggono dalla cache."""
    esempi = cf.con_esempi(c["variante"])
    return {"istruzioni": "fissa", "esempi": ("esempi", c["progetto"], c["fase"]),
            "progetto": ("progetto", c["progetto"], c["fase"], esempi),
            "esperto": ("esperto", c["progetto"], c["fase"], esempi),
            "esperto_fase": ("esperto_fase", c["progetto"], c["fase"], esempi), "domanda": None}[nome]


@app.get("/api/cf/<cid>/stima")
def cf_stima(cid):
    """Costo stimato delle celle da eseguire: input con la cache, output a 5.000 e 15.000 token per cella."""
    config, ist = cf.leggi_config(cid), cf.leggi_istantanea(cid)
    da_fare = _cf_da_eseguire(cid, config, _cf_filtro(config, request.args))
    lunghezze, per_cella = _cf_lunghezze(config, ist, da_fare), []
    con_cache = modelli.del_config(config)["provider"] == "anthropic"
    for c in da_fare:
        blocchi = lunghezze[(c["progetto"], c["fase"], c["variante"])]
        per_cella.append([(n, _chiave_cache(nome, c) if con_cache else None) for nome, n in blocchi])
    p = cf.prezzi(config)
    stima = cf.stima_costo(per_cella, p)
    try:
        voce = cf.voce_modello(config)
    except ErroreArchivio:
        voce = {}
    caratteri = sum(sum(n for _, n in lunghezze[(c["progetto"], c["fase"], c["variante"])]) for c in da_fare)
    return jsonify({"celle": len(da_fare), **stima, "costo_output_5k": round(len(da_fare) * 5_000 * p["output"] / 1e6, 2),
                    "costo_output_15k": round(len(da_fare) * 15_000 * p["output"] / 1e6, 2), "con_cache": con_cache,
                    "troppo_lunghe": _cf_troppo_lunghe(config, lunghezze),
                    "modello": config.get("modello_nome") or config["modello"], "effort": config.get("effort"),
                    "prezzi": p, "provider": modelli.del_config(config)["provider"],
                    "token_stimati_modello": _token_stimati(caratteri, voce) if voce else None,
                    "gratuito": bool(voce.get("gratuito"))})


@app.post("/api/cf/<cid>/avvia")
def cf_avvia(cid):
    """Accoda le celle da eseguire o da riprovare; il corpo può limitare fasi, progetti da stimare e varianti
    ({"fasi": [...], "progetti": [...], "varianti": [...]}; senza, tutte)."""
    config, ist = cf.leggi_config(cid), cf.leggi_istantanea(cid)
    voce = cf.voce_modello(config)
    if voce["chiave_env"] and not modelli.chiave(voce["chiave_env"])[0]:
        raise ErroreRichiesta(f"manca la chiave API {voce['chiave_env']}: inseriscila nella pagina Modelli",
                              dati={"manca_chiave": voce["chiave_env"]})
    cf.manuale_di(config)
    cambiati = _cf_cambiamenti(config, ist)
    if cambiati:
        raise ErroreRichiesta("I dati sono cambiati dopo la creazione dell'esecuzione (" + "; ".join(cambiati)
                              + "): per risultati confrontabili crea una nuova esecuzione.")
    if _cf_stato(cid)["in_corso"]:
        raise ErroreRichiesta("l'esecuzione è già in corso")
    filtro = _cf_filtro(config, request.get_json(silent=True) or {})
    da_fare = _cf_da_eseguire(cid, config, filtro)
    if not da_fare:
        raise ErroreRichiesta("nessuna cella da eseguire" + (" con le scelte fatte" if any(filtro.values()) else "")
                              + ": le celle sono completate o hanno esaurito i tentativi")
    lunghe = _cf_troppo_lunghe(config, _cf_lunghezze(config, ist, da_fare))
    if lunghe:
        raise ErroreRichiesta(f"alcune richieste superano il contesto di {voce['nome']}: " + "; ".join(lunghe)
                              + ". Escludile dall'avvio (fase, progetto o variante).")
    with blocco_lavori:
        generazione = generazione_cf.get(cid, 0) + 1
        generazione_cf[cid] = generazione
        ora = time.time()
        for i, c in enumerate(da_fare):
            lavori_cf[(cid, c["id"])] = {"stato": "in_coda", "accodato": ora + i * 1e-6, "generazione": generazione}
    for c in da_fare:
        _accoda(_corsia(voce), _lavoro_cf, (cid, c["id"], generazione))
    return jsonify({"accodate": len(da_fare)}), 202


@app.post("/api/cf/<cid>/rielabora")
def cf_rielabora(cid):
    """Rilegge con il recupero le risposte già salvate delle celle non riuscite, senza richiamare il modello.
    Con {"prova": true} dice solo che cosa recupererebbe."""
    if _cf_stato(cid)["in_corso"]:
        raise ErroreRichiesta("ferma l'esecuzione e attendi la fine della cella in corso prima di rielaborare")
    prova = bool((request.get_json(silent=True) or {}).get("prova"))
    esiti = cf.rielabora(cid, prova=prova)
    return jsonify({"prova": prova, "celle": len(esiti), "recuperate": sum(e["recuperata"] for e in esiti),
                    "non_recuperate": [e for e in esiti if not e["recuperata"]]})


@app.post("/api/cf/<cid>/ferma")
def cf_ferma(cid):
    cf.leggi_config(cid)
    with blocco_lavori:
        generazione_cf[cid] = generazione_cf.get(cid, 0) + 1
        for chiave in [k for k, v in lavori_cf.items() if k[0] == cid and v.get("stato") == "in_coda"]:
            lavori_cf.pop(chiave)
    return jsonify({"fermata": True})


@app.get("/api/cf/<cid>/anteprima")
def cf_anteprima(cid):
    """La richiesta esatta di una cella, divisa nelle sue parti, con i controlli anti-leakage e i token."""
    config, ist = cf.leggi_config(cid), cf.leggi_istantanea(cid)
    c = cf.cella(config, request.args.get("cella", ""))
    pacc, testo, blocchi, controlli = _cf_richiesta(config, ist, c)
    testo_man = (cf.manuale_di(config) or "").strip()
    etichette = {"istruzioni": "Istruzioni, catalogo e manuale ridotto" if testo_man else "Istruzioni e catalogo",
                 "esempi": "Esempi (altri progetti)", "progetto": "Progetto da contare",
                 "esperto": "Risultato finale dell'esperto (progetto da contare)",
                 "esperto_fase": f"Stima dell'esperto nella fase {c['fase']} (progetto da contare)", "domanda": "Domanda"}
    nomi = [etichette[n] for n in cf.nomi_blocchi(pacc)]
    parti = []
    for n, (t, cache) in zip(nomi, blocchi):
        breve = t.replace(testo_man, f"[manuale ridotto: {len(testo_man):,} caratteri]".replace(",", ".")) if testo_man else t
        if n == "Progetto da contare" and "codice" in pacc["progetto"]["documenti"]:
            codice = pacc["progetto"]["documenti"]["codice"].strip()
            breve = breve.replace(codice, f"[codice del progetto: {len(codice):,} caratteri, "
                                          f"{codice.count('<file path=')} file]".replace(",", "."))
        parti.append({"nome": n, "testo": breve, "caratteri": len(t), "cache": cache})
    risposta = {"cella": c, "parti": parti, "controlli": controlli, "caratteri": len(testo), "token": None, "esatta": False,
                "esempi": [{"etichetta": e["etichetta"], "progetto": e["pid"]} for e in pacc["esempi"]]}
    voce = None
    try:
        voce = cf.voce_modello(config)
        risposta["contesto_token"] = voce.get("contesto_token")
        risposta["oltre_contesto"] = _oltre_contesto(voce, len(testo))
        chiave_api = modelli.chiave(voce["chiave_env"])[0]
        if chiave_api or not voce["chiave_env"]:
            risposta["token"] = client(voce).conta_token(voce, chiave_api, blocchi)
            risposta["esatta"] = risposta["token"] is not None
    except (ErroreModello, ErroreArchivio) as e:
        risposta["avviso"] = f"conteggio esatto dei token non disponibile: {e}"
    if risposta["token"] is None:
        risposta["token"] = _token_stimati(len(testo), voce)
    return jsonify(risposta)


@app.get("/api/cf/<cid>/celle/<cella>/file/<nome>")
def cf_file(cid, cella, nome):
    tentativo = request.args.get("tentativo") or None
    prefisso = f"{cid}_{cella}" + (f"_tentativo{tentativo}" if tentativo else "")
    return send_file(cf.file_cella(cid, cella, nome, tentativo), as_attachment=True, download_name=f"{prefisso}_{nome}")


@app.get("/api/cf/<cid>/elementi")
def cf_elementi(cid):
    """Gli elementi delle ripetizioni riuscite di un progetto e una fase, per variante (filtro per sotto-categoria)."""
    config = cf.leggi_config(cid)
    pid, fase, codice = request.args.get("progetto", ""), request.args.get("fase", ""), request.args.get("codice") or None
    if pid not in config["progetti"] or fase not in config["fasi"] or (codice and codice not in cf.CODICI):
        raise ErroreRichiesta("progetto, fase o sotto-categoria non validi")
    return jsonify(cf.elementi(cid, config, pid, fase, codice))


def _decimale(x):
    return f"{x:g}".replace(".", ",") if isinstance(x, (int, float)) else ""


def _cf_num(x):
    return "" if x is None else _decimale(round(x, 4))


def _csv(righe, intestazione, nome_file):
    buffer = io.StringIO()
    w = csv.writer(buffer, delimiter=";")
    w.writerow(intestazione)
    w.writerows(righe)
    return Response("﻿" + buffer.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nome_file}"'})


@app.get("/api/cf/<cid>/sintesi.csv")
def cf_csv_sintesi(cid):
    """Per fase, misura e concorrente: errori medi sui progetti confrontabili, poi per progetto."""
    s = _cf_stato(cid)
    R = s["risultati"]
    righe = []
    for fase in R["fasi"]:
        for misura in R["misure"]:
            F = R["per_fase"][fase][misura]
            for m in R["metodi"]:
                x = F["sintesi"][m]
                righe.append([fase, cf.NOMI_MISURE[misura], "Tutti i progetti confrontabili", cf.NOMI_METODI[m], x["progetti"],
                              *[_cf_num(x.get(k)) for k in cf.ERRORI], _cf_num(x.get("f1")),
                              _cf_num(x.get("errore_min")), _cf_num(x.get("errore_max")), "", ""])
            for p in F["progetti"]:
                for m in R["metodi"]:
                    x = p["metodi"][m]
                    if not x.get("completo") or "errore_sottocategorie" not in x:
                        righe.append([fase, cf.NOMI_MISURE[misura], p["nome"], cf.NOMI_METODI[m], "", "", "", "", "", "",
                                      "", "", "", "", "non disponibile" if m in ("esperto", "base") else "risposte incomplete"])
                        continue
                    righe.append([fase, cf.NOMI_MISURE[misura], p["nome"], cf.NOMI_METODI[m], 1,
                                  *[_cf_num(x.get(k)) for k in cf.ERRORI], _cf_num(x.get("f1")),
                                  _cf_num(x.get("errore_min")), _cf_num(x.get("errore_max")),
                                  _cf_num(x.get("stima")), ""])
    intestazione = ["Fase", "Misura", "Progetto", "Concorrente", "Progetti", "Errore sul totale",
                    "Errore sul totale con segno", "Errore per sotto-categoria", "di cui classificazione",
                    "di cui quantità", "F1 della presenza", "Errore minimo tra le ripetizioni",
                    "Errore massimo tra le ripetizioni", "SP stimati (media)", "Nota"]
    return _csv(righe, intestazione, f"conteggio_fasi_{cid}_sintesi.csv")


@app.get("/api/cf/<cid>/risposte.xlsx")
def cf_excel(cid):
    """Excel delle risposte. Fogli «Sì/No», «SP documentati», «SP stimati»: per ripetizione, variante, progetto e fase
    una riga con i valori per sotto-categoria (Sì/No = SP documentati > 0); celle non ancora riuscite vuote.
    «Esperto»: per progetto una riga per fase con gli SP dell'esperto, poi «Software finale» (Construction), colorata.
    «Elementi»: un elemento per riga, con parametri, stimati, fonte, evidenza e SP nelle due misure."""
    config, ist = cf.leggi_config(cid), cf.leggi_istantanea(cid)
    nomi = excel.nomi_progetti([{"id": p, "nome": config["nomi"].get(p, p)} for p in config["progetti"]])
    stati = {c["id"]: cf.stato_cella(cid, c["id"], con_elementi=True) for c in cf.celle(config)}

    def tot(valori):
        return None if valori is None else round(sum(valori), 4)

    sino, documentati, stimati, elementi, recuperate = [], [], [], [], []
    for r in range(1, config["ripetizioni"] + 1):
        for v in cf.varianti_di(config):
            variante = cf.NOMI_VARIANTI[v].replace("Modello ", "").capitalize()
            for pid in config["progetti"]:
                for fase in config["fasi"]:
                    cella_id = f"r{r}__{pid}__{fase}__{v}"
                    st = stati[cella_id]
                    k = st["conteggio"] if st["stato"] == "completata" else None
                    testa = [nomi[pid], config["modello"], variante, r, fase]
                    if k is None:
                        vuoto = [None] * (len(cf.CODICI) + 1)
                        sino.append(testa + vuoto[:-1])
                        documentati.append(testa + vuoto)
                        stimati.append(testa + vuoto)
                        continue
                    rec = (st["esecuzione"] or {}).get("risposta_recuperata")
                    if rec:
                        recuperate.append(testa + [rec.get("tentativo"), "; ".join(rec.get("correzioni") or []),
                                                   rec.get("errore_originale") or ""])
                    sino.append(testa + ["Sì" if k["documentati"][c] > 0 else "No" for c in cf.CODICI])
                    documentati.append(testa + [round(k["documentati"][c], 4) for c in cf.CODICI]
                                       + [tot(k["documentati"].values())])
                    stimati.append(testa + [round(k["stimati"][c], 4) for c in cf.CODICI] + [tot(k["stimati"].values())])
                    for e in k["elementi"]:
                        elementi.append(testa + [e["codice"], e["scu"], ", ".join(e["requisiti"]),
                                                 json.dumps(e["parametri"], ensure_ascii=False),
                                                 ", ".join(e["stimati"]), e["fonte"], e["evidenza"],
                                                 round(e["sp_documentati"], 4), round(e["sp_stimati"], 4)])
    esperto, colorate = [], []
    for pid in config["progetti"]:
        d = ist["progetti"][pid]
        for fase in config["fasi"]:
            if fase == cf.FASE_FINALE:
                continue
            valori = (d.get("esperto_fasi") or {}).get(fase)
            riga = [None] * len(cf.CODICI) + [None] if valori is None else \
                [valori.get(c, 0) for c in cf.CODICI] + [tot(valori.values())]
            esperto.append([nomi[pid], "Esperto", "", "", fase, *riga])
        colorate.append(len(esperto))
        esperto.append([nomi[pid], "Esperto", "", "", "Software finale",
                        *[d["finale"].get(c, 0) for c in cf.CODICI], tot(d["finale"].values())])
    testa = ["Project", "LLM", "Variante", "Run", "Fase"]
    larghezze = [12, 18, 14, 6, 16]
    fogli = [("Sì-No", testa + cf.CODICI, sino, larghezze + [6] * len(cf.CODICI)),
             ("SP documentati", testa + cf.CODICI + ["Totale"], documentati, larghezze + [7] * len(cf.CODICI) + [9]),
             ("SP stimati", testa + cf.CODICI + ["Totale"], stimati, larghezze + [7] * len(cf.CODICI) + [9]),
             ("Esperto", testa + cf.CODICI + ["Totale"], esperto, larghezze + [7] * len(cf.CODICI) + [9], colorate),
             ("Elementi", testa + ["Sotto-categoria", "SCU", "Requisiti", "Parametri", "Stimati", "Fonte", "Evidenza",
                                   "SP documentati", "SP stimati"], elementi,
              larghezze + [9, 30, 16, 40, 18, 18, 60, 10, 10]),
             ("Risposte recuperate", testa + ["Tentativo", "Correzioni", "Errore della lettura normale"], recuperate,
              larghezze + [10, 70, 70])]
    dati = excel.xlsx(fogli)
    nome = "".join(ch if (ch.isascii() and ch.isalnum()) or ch in "-_" else "_" for ch in config["nome"]).strip("_") or cid
    return Response(dati, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="conteggio_fasi_{nome}.xlsx"'})


# --- avvio -------------------------------------------------------------------------------------

def porta_libera(preferita):
    for porta in range(preferita, preferita + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", porta)) != 0:
                return porta
    raise SystemExit(f"Nessuna porta libera tra {preferita} e {preferita + 19}.")


def main():
    porta = porta_libera(int(os.environ.get("SNAP_PORTA", "5050")))
    indirizzo = f"http://127.0.0.1:{porta}"
    print(f"\nSNAP cross-validation è in esecuzione: apri {indirizzo} nel browser.")
    print("Per fermarlo premi Ctrl+C (o il pulsante Stop di VS Code).\n")
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    import flask.cli
    flask.cli.show_server_banner = lambda *a, **k: None
    if os.environ.get("SNAP_NO_BROWSER") != "1":
        threading.Timer(1.2, webbrowser.open, args=(indirizzo,)).start()
    app.run(host="127.0.0.1", port=porta, debug=False, threaded=True, use_reloader=False)


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        raise SystemExit("Serve Python 3.10 o successivo.")
    main()
