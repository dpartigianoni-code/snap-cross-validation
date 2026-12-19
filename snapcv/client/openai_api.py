"""Provider "openai": API Chat Completions compatibili con OpenAI, in streaming.

Vale per molti servizi, gratuiti o a pagamento, cambiando solo endpoint e modello nella voce di modelli.json:
  Groq        https://api.groq.com/openai/v1         (es. openai/gpt-oss-120b, qwen/...)
  OpenRouter  https://openrouter.ai/api/v1           (anche modelli «:free»)
  Ollama      http://localhost:11434/v1              (modelli locali, es. llama3.1:8b; chiave non necessaria)
  vLLM, LM Studio, OpenAI, Together, DeepInfra...

La richiesta ha un solo messaggio dell'utente con il testo completo (i blocchi uniti, identici a quelli di Claude);
questi servizi non hanno blocchi in cache da indicare: alcuni mettono in cache da soli i prefissi uguali.

Parametri della voce (modelli.json → parametri): passati così come sono nel corpo della richiesta, con i nomi del
servizio, es. max_tokens, temperature, top_p, reasoning_effort, seed. Altri campi della voce:
  intestazioni     intestazioni HTTP in più
  timeout_secondi  attesa massima tra due pezzi della risposta (predefinito 600: i modelli locali sono lenti)
  tentativi_rete   tentativi automatici su errori di rete, 408, 409, 429 e 5xx (predefinito 3), con l'attesa
                   indicata dal servizio (retry-after) o crescente

Tracce per la replicabilità: per ogni risposta si conservano l'«id» della risposta, il «system_fingerprint» (la
configurazione del server, se il servizio lo restituisce), l'identificativo della richiesta dalle intestazioni HTTP e,
con llama-server (llama.cpp), i «timings» (token e tempi del prompt e della risposta). scheda() restituisce la voce
del modello in /models e, con Ollama, il digest del file, i dettagli e la versione; con llama-server le proprietà del
server (/props: file del modello, contesto, slot, versione).

llama.cpp in locale (llama-server): il contesto si decide all'avvio del server (-c) ed è diviso tra gli slot (-np):
con un solo slot (-np 1) ogni richiesta ha tutto il contesto. Una richiesta più lunga riceve un errore 400, non viene
tagliata. Con Ollama conviene il provider "ollama" (API nativa), perché /v1 di Ollama ignora num_ctx.
"""
import hashlib
import json
import time

from .base import ErroreModello, nessun_avanzamento, testo_unico

STATI_RIPROVABILI = {408, 409, 429, 500, 502, 503, 504, 529}
FINE = {"stop": "end_turn", "length": "max_tokens", "content_filter": "refusal"}
INTESTAZIONI_RICHIESTA = ("x-request-id", "request-id", "x-groq-id", "together-request-id")


def _httpx():
    try:
        import httpx
    except ImportError:
        raise ErroreModello("Manca il pacchetto httpx: esegui pip install -r requirements.txt.")
    return httpx


def _intestazioni(voce, chiave):
    h = {"Content-Type": "application/json", **(voce.get("intestazioni") or {})}
    if voce.get("chiave_env") and not chiave:
        raise ErroreModello(f"Manca la chiave API ({voce['chiave_env']}): inseriscila nella pagina Modelli.")
    if chiave:
        h["Authorization"] = f"Bearer {chiave}"
    return h


def _dettaglio(risposta):
    try:
        corpo = risposta.json()
        err = corpo.get("error", corpo)
        return err.get("message") if isinstance(err, dict) else str(err)
    except Exception:
        return (risposta.text or "")[:300]


def _errore_stato(stato, dettaglio):
    if stato == 401:
        return ErroreModello(f"La chiave API non è valida. Controllala nella pagina Modelli ({dettaglio}).")
    if stato == 403:
        return ErroreModello(f"La chiave non ha i permessi necessari: {dettaglio}")
    if stato == 404:
        return ErroreModello(f"Modello o endpoint non trovato: controlla «modello» ed «endpoint» in modelli.json ({dettaglio}).")
    if stato == 413:
        return ErroreModello(f"Richiesta troppo grande per il modello o per i limiti del piano: {dettaglio}")
    if stato == 429:
        return ErroreModello(f"Limite di richieste o di token raggiunto: {dettaglio}")
    if stato >= 500:
        return ErroreModello(f"Il servizio non è disponibile ({stato}): {dettaglio}")
    return ErroreModello(f"Errore dell'API ({stato}): {dettaglio}")


def _attesa(risposta, tentativo):
    valore = risposta.headers.get("retry-after") if risposta is not None else None
    try:
        return min(120.0, max(1.0, float(valore)))
    except (TypeError, ValueError):
        return min(60.0, 2.0 * 2 ** tentativo)


def _corpo(voce, blocchi, stream=True):
    corpo = {"model": voce["modello"], "messages": [{"role": "user", "content": testo_unico(blocchi)}],
             **(voce.get("parametri") or {})}
    if stream:
        corpo["stream"] = True
        corpo["stream_options"] = {"include_usage": True}
    return corpo


def _invia(voce, chiave, corpo, avanzamento):
    """Invia in streaming e restituisce (testo, ragionamento, finish_reason, usage, modello, tracce)."""
    httpx = _httpx()
    url = voce["endpoint"].rstrip("/") + "/chat/completions"
    intestazioni = _intestazioni(voce, chiave)
    timeout = httpx.Timeout(float(voce.get("timeout_secondi", 600)), connect=30.0)
    tentativi = int(voce.get("tentativi_rete", 3))
    for tentativo in range(tentativi + 1):
        try:
            with httpx.stream("POST", url, headers=intestazioni, json=corpo, timeout=timeout) as r:
                if r.status_code != 200:
                    r.read()
                    if r.status_code in STATI_RIPROVABILI and tentativo < tentativi:
                        avanzamento("invio", f"attesa per {r.status_code}")
                        time.sleep(_attesa(r, tentativo))
                        continue
                    raise _errore_stato(r.status_code, _dettaglio(r))
                testo, ragionamento, fine, uso, modello, tracce = _leggi_stream(r, avanzamento)
                for nome in INTESTAZIONI_RICHIESTA:
                    if r.headers.get(nome):
                        tracce.setdefault("id_richiesta", r.headers[nome])
                        break
                return testo, ragionamento, fine, uso, modello, tracce
        except httpx.TransportError as e:
            if tentativo < tentativi:
                time.sleep(_attesa(None, tentativo))
                continue
            raise ErroreModello(f"Impossibile raggiungere {voce['endpoint']}: {e.__class__.__name__} ({e}).")
    raise ErroreModello("Tentativi esauriti.")


def _leggi_stream(r, avanzamento):
    testo, ragionamento, fine, uso, modello, tracce = [], 0, None, {}, None, {}
    impronta = hashlib.sha1()
    pezzi_ragionamento = []
    stato = None
    for riga in r.iter_lines():
        if not riga.startswith("data:"):
            continue
        dati = riga[5:].strip()
        if dati == "[DONE]":
            break
        try:
            pezzo = json.loads(dati)
        except json.JSONDecodeError:
            continue
        if pezzo.get("error"):
            err = pezzo["error"]
            raise ErroreModello(f"Errore del servizio durante la risposta: {err.get('message') if isinstance(err, dict) else err}")
        modello = pezzo.get("model") or modello
        if pezzo.get("id"):
            tracce.setdefault("id_risposta", pezzo["id"])
        if pezzo.get("system_fingerprint"):
            tracce["system_fingerprint"] = pezzo["system_fingerprint"]
        if (pezzo.get("x_groq") or {}).get("id"):
            tracce.setdefault("id_groq", pezzo["x_groq"]["id"])
        u = pezzo.get("usage") or (pezzo.get("x_groq") or {}).get("usage")
        if u:
            uso = u
        if isinstance(pezzo.get("timings"), dict):
            # llama-server (llama.cpp): token e millisecondi del prompt (con quelli ripresi dalla cache) e della risposta
            tracce["timings"] = pezzo["timings"]
        for scelta in pezzo.get("choices") or []:
            delta = scelta.get("delta") or {}
            if delta.get("reasoning") or delta.get("reasoning_content"):
                pezzo_r = delta.get("reasoning") or delta.get("reasoning_content") or ""
                ragionamento += len(pezzo_r)
                impronta.update(pezzo_r.encode("utf-8"))
                pezzi_ragionamento.append(pezzo_r)
                if stato != "ragionamento":
                    stato = "ragionamento"
                    avanzamento("ragionamento")
            if delta.get("content"):
                testo.append(delta["content"])
                stato = "scrittura"
                avanzamento("scrittura", sum(len(t) for t in testo))
            if scelta.get("finish_reason"):
                fine = scelta["finish_reason"]
    if ragionamento:
        # impronta del ragionamento: si può verificare se due risposte hanno ragionato in modo identico (per esempio
        # con lo stesso seed). Il testo lo toglie dalle tracce chi salva la cella, che lo scrive in ragionamento.txt
        tracce["impronta_ragionamento"] = impronta.hexdigest()
        tracce["testo_ragionamento"] = "".join(pezzi_ragionamento)
    return "".join(testo), ragionamento, fine, uso, modello, tracce


def _uso(u, modello, fine, tracce=None):
    prompt = int(u.get("prompt_tokens") or 0)
    in_cache = int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    return {"modello": modello, "stop_reason": FINE.get(fine, fine or "sconosciuto"),
            "input_tokens": prompt - in_cache, "output_tokens": int(u.get("completion_tokens") or 0),
            "cache_creation_input_tokens": 0, "cache_read_input_tokens": in_cache, "tracce": tracce or {}}


def verifica(voce, chiave):
    corpo = {"model": voce["modello"], "messages": [{"role": "user", "content": "Rispondi solo: ok"}], "max_tokens": 16}
    httpx = _httpx()
    try:
        r = httpx.post(voce["endpoint"].rstrip("/") + "/chat/completions", headers=_intestazioni(voce, chiave),
                       json=corpo, timeout=httpx.Timeout(120.0, connect=15.0))
    except httpx.TransportError as e:
        raise ErroreModello(f"Impossibile raggiungere {voce['endpoint']}: {e.__class__.__name__} ({e}).")
    if r.status_code != 200:
        raise _errore_stato(r.status_code, _dettaglio(r))


def conta_token(voce, chiave, blocchi):
    return None   # le API compatibili con OpenAI non hanno un conteggio dei token: l'app usa una stima


def esegui(voce, chiave, blocchi, avanzamento=nessun_avanzamento):
    avanzamento("invio")
    testo, ragionamento, fine, u, modello, tracce = _invia(voce, chiave, _corpo(voce, blocchi), avanzamento)
    if ragionamento:
        tracce["caratteri_ragionamento"] = ragionamento
    return testo, _uso(u, modello or voce["modello"], fine, tracce)


def _base_ollama(endpoint):
    """Indirizzo base di Ollama (senza /v1) se l'endpoint è quello di Ollama, altrimenti None."""
    e = endpoint.rstrip("/")
    if ":11434" not in e:
        return None
    return e[:-3] if e.endswith("/v1") else e


def _props_llamacpp(voce, intestazioni):
    """Proprietà di llama-server (GET /props), se l'endpoint è un server di llama.cpp; altrimenti None."""
    httpx = _httpx()
    e = voce["endpoint"].rstrip("/")
    base = e[:-3] if e.endswith("/v1") else e
    try:
        r = httpx.get(base + "/props", headers=intestazioni, timeout=15.0)
        if r.status_code != 200:
            return None
        p = r.json()
    except Exception:
        return None
    if not isinstance(p, dict) or "default_generation_settings" not in p:
        return None
    gen = p.get("default_generation_settings") or {}
    out = {k: p.get(k) for k in ("model_path", "total_slots", "build_info", "modalities") if k in p}
    out["n_ctx"] = gen.get("n_ctx")
    if p.get("chat_template"):
        out["chat_template_sha1"] = hashlib.sha1(p["chat_template"].encode("utf-8")).hexdigest()
    return out


def scheda(voce, chiave):
    """La voce del modello come la descrive il servizio al momento (GET /models) e, con Ollama, digest del file,
    dettagli (formato, quantizzazione, parametri) e versione di Ollama. Non solleva errori: li riporta."""
    httpx = _httpx()
    out = {"letta": None, "endpoint": voce["endpoint"], "modello": voce["modello"]}
    try:
        h = _intestazioni(voce, chiave)
    except ErroreModello as e:
        return {**out, "errore": str(e)}
    try:
        r = httpx.get(voce["endpoint"].rstrip("/") + "/models", headers=h, timeout=30.0)
        if r.status_code == 200:
            corpo = r.json()
            elenco = corpo.get("data", corpo) if isinstance(corpo, dict) else corpo
            trovata = [m for m in (elenco or []) if isinstance(m, dict) and m.get("id") == voce["modello"]]
            out["models"] = trovata[0] if trovata else None
            if not trovata:
                out["avviso"] = "il modello non compare nell'elenco /models del servizio"
        else:
            out["errore_models"] = f"{r.status_code}: {_dettaglio(r)}"
    except Exception as e:
        out["errore_models"] = f"{e.__class__.__name__}: {e}"
    props = _props_llamacpp(voce, h)
    if props:
        out["llamacpp_props"] = props
    base = _base_ollama(voce["endpoint"])
    if base:
        try:
            tags = httpx.get(base + "/api/tags", timeout=30.0).json().get("models", [])
            nomi = {voce["modello"], voce["modello"] + ":latest"}
            m = [t for t in tags if t.get("name") in nomi or t.get("model") in nomi]
            if m:
                out["ollama_digest"] = m[0].get("digest")
                out["ollama_dimensione"] = m[0].get("size")
                out["ollama_modificato"] = m[0].get("modified_at")
            show = httpx.post(base + "/api/show", json={"model": voce["modello"]}, timeout=30.0).json()
            out["ollama_dettagli"] = show.get("details")
            out["ollama_parametri"] = show.get("parameters")
            info = show.get("model_info") or {}
            out["ollama_info"] = {k: v for k, v in info.items() if not isinstance(v, (list, dict))}
            out["ollama_versione"] = httpx.get(base + "/api/version", timeout=30.0).json().get("version")
        except Exception as e:
            out["errore_ollama"] = f"{e.__class__.__name__}: {e}"
    from datetime import datetime
    out["letta"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return out
