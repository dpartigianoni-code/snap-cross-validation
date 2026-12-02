"""Provider "ollama": API nativa di Ollama (POST /api/chat), in streaming.

Perché non l'API compatibile con OpenAI (/v1/chat/completions) di Ollama: quella non accetta num_ctx e, se la richiesta
supera il contesto con cui il modello è caricato, Ollama la taglia senza avvisare. L'API nativa riceve il contesto in
ogni richiesta (options.num_ctx) e, con "truncate": false e "shift": false (Ollama recenti), risponde con un errore
invece di tagliare. In più restituisce token e tempi di ogni fase (caricamento, lettura del prompt, generazione).

Voce di modelli.json:
  endpoint     indirizzo di Ollama, es. "http://localhost:11434" (anche con /v1 o /api in fondo: si toglie)
  modello      il nome in Ollama, es. "qwen3:30b-a3b-instruct-2507-q4_K_M" (ollama pull <nome>)
  parametri    vanno in "options" della richiesta (num_ctx, num_predict, temperature, top_p, top_k, min_p,
               repeat_penalty, presence_penalty, num_thread, seed...), tranne i campi della richiesta keep_alive,
               think e format; "max_tokens" vale come num_predict se questo manca. "truncate" e "shift" sono sempre
               false. Il seed della ripetizione lo aggiunge l'applicazione.
  timeout_secondi  attesa massima senza dati da Ollama (predefinito 21600 = 6 ore): durante la lettura di un prompt
               lungo su CPU Ollama non invia nulla, anche per ore
  tentativi_rete   tentativi automatici su errori di rete e 5xx (predefinito 1)

Tracce per la replicabilità e per i tempi: token del prompt e della risposta, durate (caricamento, prompt, generazione,
totale) e velocità in token al secondo, done_reason, data della risposta. scheda() registra digest, dettagli
(formato, quantizzazione), parametri del Modelfile, impronta del template, versione di Ollama e modelli caricati.
"""
import hashlib
import json
import time

from .base import ErroreModello, nessun_avanzamento, testo_unico

CAMPI_RICHIESTA = ("keep_alive", "think", "format")      # parametri che vanno nella richiesta, non in "options"
STATI_RIPROVABILI = {500, 502, 503, 504}
FINE = {"stop": "end_turn", "length": "max_tokens"}
TIMEOUT_PREDEFINITO = 21600


def _httpx():
    try:
        import httpx
    except ImportError:
        raise ErroreModello("Manca il pacchetto httpx: esegui pip install -r requirements.txt.")
    return httpx


def base(endpoint):
    """L'indirizzo di Ollama senza /v1 o /api finali."""
    e = (endpoint or "").rstrip("/")
    for coda in ("/v1", "/api"):
        if e.endswith(coda):
            e = e[: -len(coda)]
    return e


def _intestazioni(voce, chiave):
    h = {"Content-Type": "application/json", **(voce.get("intestazioni") or {})}
    if chiave:
        h["Authorization"] = f"Bearer {chiave}"
    return h


def opzioni(voce):
    """(options, campi della richiesta) dai parametri della voce."""
    p = dict(voce.get("parametri") or {})
    richiesta = {k: p.pop(k) for k in CAMPI_RICHIESTA if k in p}
    p.pop("truncate", None)
    p.pop("shift", None)
    if "max_tokens" in p:
        massimo = p.pop("max_tokens")
        p.setdefault("num_predict", massimo)
    return p, richiesta


def corpo(voce, blocchi, stream=True):
    options, richiesta = opzioni(voce)
    return {"model": voce["modello"], "messages": [{"role": "user", "content": testo_unico(blocchi)}],
            "stream": stream, "options": options, **richiesta, "truncate": False, "shift": False}


def _dettaglio(risposta):
    try:
        corpo_ = risposta.json()
        return str(corpo_.get("error") or corpo_)
    except Exception:
        return (risposta.text or "")[:300]


def _errore_stato(stato, dettaglio, voce):
    testo = dettaglio.lower()
    if stato == 404 or "not found" in testo:
        return ErroreModello(f"Ollama non ha il modello «{voce['modello']}»: scaricalo con «ollama pull {voce['modello']}» "
                             f"({dettaglio}).")
    if "context" in testo and ("longer" in testo or "exceed" in testo):
        return ErroreModello(f"La richiesta supera il contesto del modello (num_ctx): Ollama l'ha rifiutata invece di "
                             f"tagliarla ({dettaglio}).")
    if "memory" in testo:
        return ErroreModello(f"Memoria insufficiente per caricare il modello con questo contesto: {dettaglio}")
    if stato >= 500:
        return ErroreModello(f"Ollama ha restituito un errore ({stato}): {dettaglio}")
    return ErroreModello(f"Errore di Ollama ({stato}): {dettaglio}")


def _secondi(ns):
    return round(ns / 1e9, 3) if isinstance(ns, (int, float)) else None


def _velocita(n, ns):
    return round(n / (ns / 1e9), 2) if isinstance(n, (int, float)) and isinstance(ns, (int, float)) and ns > 0 else None


def _leggi_stream(r, avanzamento):
    testo, ragionamento, finale, modello = [], 0, {}, None
    impronta = hashlib.sha1()
    stato = None
    for riga in r.iter_lines():
        riga = riga.strip()
        if not riga:
            continue
        try:
            pezzo = json.loads(riga)
        except json.JSONDecodeError:
            continue
        if pezzo.get("error"):
            raise ErroreModello(f"Errore di Ollama durante la risposta: {pezzo['error']}")
        modello = pezzo.get("model") or modello
        messaggio = pezzo.get("message") or {}
        if messaggio.get("thinking"):
            ragionamento += len(messaggio["thinking"])
            impronta.update(messaggio["thinking"].encode("utf-8"))
            if stato != "ragionamento":
                stato = "ragionamento"
                avanzamento("ragionamento")
        if messaggio.get("content"):
            testo.append(messaggio["content"])
            stato = "scrittura"
            avanzamento("scrittura", sum(len(t) for t in testo))
        if pezzo.get("done"):
            finale = pezzo
            break
    if not finale:
        raise ErroreModello("La risposta di Ollama si è interrotta prima della fine.")
    tracce = {"done_reason": finale.get("done_reason"), "data_risposta": finale.get("created_at"),
              "token_prompt": finale.get("prompt_eval_count"), "token_risposta": finale.get("eval_count"),
              "secondi_caricamento": _secondi(finale.get("load_duration")),
              "secondi_prompt": _secondi(finale.get("prompt_eval_duration")),
              "secondi_generazione": _secondi(finale.get("eval_duration")),
              "secondi_totali": _secondi(finale.get("total_duration")),
              "token_al_secondo_prompt": _velocita(finale.get("prompt_eval_count"), finale.get("prompt_eval_duration")),
              "token_al_secondo_generazione": _velocita(finale.get("eval_count"), finale.get("eval_duration"))}
    if ragionamento:
        tracce["caratteri_ragionamento"] = ragionamento
        tracce["impronta_ragionamento"] = impronta.hexdigest()
    return "".join(testo), finale, modello, {k: v for k, v in tracce.items() if v is not None}


def _invia(voce, chiave, dati, avanzamento):
    httpx = _httpx()
    url = base(voce["endpoint"]) + "/api/chat"
    intestazioni = _intestazioni(voce, chiave)
    timeout = httpx.Timeout(float(voce.get("timeout_secondi", TIMEOUT_PREDEFINITO)), connect=30.0)
    tentativi = int(voce.get("tentativi_rete", 1))
    for tentativo in range(tentativi + 1):
        try:
            with httpx.stream("POST", url, headers=intestazioni, json=dati, timeout=timeout) as r:
                if r.status_code != 200:
                    r.read()
                    if r.status_code in STATI_RIPROVABILI and tentativo < tentativi:
                        avanzamento("invio", f"attesa per {r.status_code}")
                        time.sleep(min(60.0, 5.0 * 2 ** tentativo))
                        continue
                    raise _errore_stato(r.status_code, _dettaglio(r), voce)
                return _leggi_stream(r, avanzamento)
        except (httpx.ReadTimeout, httpx.WriteTimeout) as e:
            # nessun nuovo tentativo: ripartirebbe da capo la lettura del prompt
            raise ErroreModello(f"Ollama non ha inviato dati per {int(timeout.read)} secondi ({e.__class__.__name__}): "
                                "per prompt molto lunghi su CPU aumenta timeout_secondi in una voce nuova di modelli.json.")
        except httpx.TransportError as e:
            if tentativo < tentativi:
                time.sleep(min(60.0, 5.0 * 2 ** tentativo))
                continue
            raise ErroreModello(f"Impossibile raggiungere Ollama ({voce['endpoint']}): {e.__class__.__name__} ({e}). "
                                "Controlla che Ollama sia avviato.")
    raise ErroreModello("Tentativi esauriti.")


def esegui(voce, chiave, blocchi, avanzamento=nessun_avanzamento):
    avanzamento("invio")
    testo, finale, modello, tracce = _invia(voce, chiave, corpo(voce, blocchi), avanzamento)
    fine = finale.get("done_reason") or "stop"
    uso = {"modello": modello or voce["modello"], "stop_reason": FINE.get(fine, fine),
           "input_tokens": int(finale.get("prompt_eval_count") or 0), "output_tokens": int(finale.get("eval_count") or 0),
           "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "tracce": tracce}
    return testo, uso


def conta_token(voce, chiave, blocchi):
    return None   # Ollama non ha un endpoint per contare i token: l'app usa una stima


def verifica(voce, chiave):
    """Il modello è in Ollama (/api/show) e risponde a una richiesta minima con lo stesso contesto della voce, così
    resta caricato e una memoria insufficiente si vede subito."""
    httpx = _httpx()
    b = base(voce["endpoint"])
    try:
        r = httpx.post(b + "/api/show", headers=_intestazioni(voce, chiave), json={"model": voce["modello"]}, timeout=30.0)
        if r.status_code != 200:
            raise _errore_stato(r.status_code, _dettaglio(r), voce)
        options, richiesta = opzioni(voce)
        options = {**options, "num_predict": 1}
        dati = {"model": voce["modello"], "messages": [{"role": "user", "content": "Rispondi solo: ok"}], "stream": False,
                "options": options, **richiesta, "truncate": False, "shift": False}
        r = httpx.post(b + "/api/chat", headers=_intestazioni(voce, chiave), json=dati,
                       timeout=httpx.Timeout(900.0, connect=15.0))
        if r.status_code != 200:
            raise _errore_stato(r.status_code, _dettaglio(r), voce)
    except httpx.TimeoutException:
        raise ErroreModello("Ollama non ha risposto entro 15 minuti: forse sta eseguendo un'altra richiesta o sta ancora "
                            "caricando il modello.")
    except httpx.TransportError as e:
        raise ErroreModello(f"Impossibile raggiungere Ollama ({voce['endpoint']}): {e.__class__.__name__}. "
                            "Controlla che Ollama sia avviato.")


def scheda(voce, chiave):
    """Il modello come lo descrive Ollama al momento: digest e dimensione (/api/tags), dettagli, parametri del
    Modelfile, impronta del template e informazioni del modello (/api/show), versione (/api/version) e modelli
    caricati con il loro contesto (/api/ps). Non solleva errori: li riporta."""
    from datetime import datetime
    httpx = _httpx()
    b = base(voce["endpoint"])
    h = _intestazioni(voce, chiave)
    out = {"letta": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "endpoint": voce["endpoint"], "modello": voce["modello"],
           "richiesta": {k: v for k, v in corpo(voce, [("", False)], stream=True).items() if k != "messages"}}
    try:
        tags = httpx.get(b + "/api/tags", headers=h, timeout=30.0).json().get("models", [])
        nomi = {voce["modello"], voce["modello"] + ":latest"}
        trovati = [t for t in tags if t.get("name") in nomi or t.get("model") in nomi]
        if trovati:
            out.update({"ollama_digest": trovati[0].get("digest"), "ollama_dimensione": trovati[0].get("size"),
                        "ollama_modificato": trovati[0].get("modified_at")})
        else:
            out["avviso"] = "il modello non compare in /api/tags: scaricalo con ollama pull"
        show = httpx.post(b + "/api/show", headers=h, json={"model": voce["modello"]}, timeout=30.0).json()
        out["ollama_dettagli"] = show.get("details")
        out["ollama_parametri"] = show.get("parameters")
        out["ollama_capacita"] = show.get("capabilities")
        if show.get("template"):
            out["ollama_template_sha1"] = hashlib.sha1(show["template"].encode("utf-8")).hexdigest()
        info = show.get("model_info") or {}
        out["ollama_info"] = {k: v for k, v in info.items() if not isinstance(v, (list, dict))}
        out["ollama_versione"] = httpx.get(b + "/api/version", headers=h, timeout=30.0).json().get("version")
        out["ollama_caricati"] = httpx.get(b + "/api/ps", headers=h, timeout=30.0).json().get("models")
    except Exception as e:
        out["errore_ollama"] = f"{e.__class__.__name__}: {e}"
    return out
