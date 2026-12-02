"""Provider "anthropic": API Messages di Claude con l'SDK ufficiale.

La richiesta è la stessa dell'applicazione «Conteggio SNAP»: un messaggio dell'utente diviso in blocchi, i blocchi
in cache con cache_control ephemeral di 1 ora, risposta in streaming, nessuno strumento.

Parametri della voce (modelli.json → parametri):
  max_tokens   token massimi della risposta (predefinito 64000)
  effort       "low" … "max": va in output_config.effort
  cache_ttl    durata della cache dei blocchi: "1h" (predefinito) oppure "5m"
  altri        passati così come sono nel corpo della richiesta (es. temperature)
Altri campi della voce: intestazioni (es. {"anthropic-workspace-id": "..."}), tentativi_rete (predefinito 3, sono
i tentativi automatici dell'SDK su errori di rete, 429 e 5xx).

Tracce per la replicabilità: per ogni risposta si conservano l'«id» del messaggio e l'identificativo della richiesta
(request-id); scheda() restituisce la descrizione del modello dell'API (GET /v1/models/<id>).
"""
from .base import ErroreModello, nessun_avanzamento


def _client(voce, chiave):
    if not chiave:
        raise ErroreModello(f"Manca la chiave API ({voce.get('chiave_env') or 'chiave_env non indicata'}): "
                            "inseriscila nella pagina Modelli.")
    try:
        import anthropic
    except ImportError:
        raise ErroreModello("Manca il pacchetto anthropic: esegui pip install -r requirements.txt.")
    return anthropic.Anthropic(api_key=chiave, base_url=voce["endpoint"], max_retries=int(voce.get("tentativi_rete", 3)),
                               default_headers=voce.get("intestazioni") or None)


def _traduci(e):
    import anthropic

    if isinstance(e, ErroreModello):
        return e
    if isinstance(e, anthropic.APIConnectionError):
        return ErroreModello("Impossibile raggiungere l'API di Claude: controlla la connessione a internet.")
    if isinstance(e, anthropic.APIStatusError):
        try:
            dettaglio = e.body["error"]["message"]
        except (TypeError, KeyError):
            dettaglio = str(e)
        stato = e.status_code
        if stato == 401:
            return ErroreModello("La chiave API non è valida o è stata revocata. Controllala nella pagina Modelli.")
        if stato == 403:
            return ErroreModello(f"La chiave non ha i permessi necessari: {dettaglio}")
        if stato == 404:
            return ErroreModello(f"Modello non trovato: controlla «modello» in modelli.json ({dettaglio}).")
        if stato == 429:
            return ErroreModello(f"Limite di richieste raggiunto: riprova tra qualche minuto ({dettaglio}).")
        if "credit balance" in dettaglio.lower():
            return ErroreModello("Crediti API esauriti: controlla il saldo nella pagina Billing della Console "
                                 "(platform.claude.com/settings/billing).")
        if "workspace" in dettaglio.lower():
            return ErroreModello(f"La chiave richiede l'ID del workspace: aggiungi alla voce di modelli.json "
                                 f"\"intestazioni\": {{\"anthropic-workspace-id\": \"...\"}} ({dettaglio}).")
        if stato in (500, 502, 503, 529):
            return ErroreModello(f"L'API è momentaneamente sovraccarica o non disponibile: riprova più tardi ({dettaglio}).")
        return ErroreModello(f"Errore dell'API ({stato}): {dettaglio}")
    return ErroreModello(f"Errore imprevisto: {e}")


def _messaggi(blocchi, ttl):
    contenuto = []
    for testo, cache in blocchi:
        b = {"type": "text", "text": testo}
        if cache:
            b["cache_control"] = {"type": "ephemeral", "ttl": ttl}
        contenuto.append(b)
    return [{"role": "user", "content": contenuto}]


def _opzioni(voce):
    p = dict(voce.get("parametri") or {})
    max_tokens = int(p.pop("max_tokens", 64000))
    effort = p.pop("effort", None)
    ttl = p.pop("cache_ttl", "1h")
    corpo = dict(p)
    if effort:
        corpo["output_config"] = {**(corpo.get("output_config") or {}), "effort": effort}
    return max_tokens, ttl, ({"extra_body": corpo} if corpo else {})


def verifica(voce, chiave):
    try:
        _client(voce, chiave).messages.count_tokens(model=voce["modello"], messages=[{"role": "user", "content": "ok"}])
    except Exception as e:
        raise _traduci(e)


def conta_token(voce, chiave, blocchi):
    _, ttl, _ = _opzioni(voce)
    try:
        return _client(voce, chiave).messages.count_tokens(model=voce["modello"], messages=_messaggi(blocchi, ttl)).input_tokens
    except Exception as e:
        raise _traduci(e)


def esegui(voce, chiave, blocchi, avanzamento=nessun_avanzamento):
    max_tokens, ttl, opzioni = _opzioni(voce)
    client = _client(voce, chiave)
    try:
        avanzamento("invio")
        caratteri = 0
        with client.messages.stream(model=voce["modello"], max_tokens=max_tokens, messages=_messaggi(blocchi, ttl),
                                    **opzioni) as stream:
            for evento in stream:
                if evento.type == "content_block_start":
                    tipo = getattr(evento.content_block, "type", "")
                    if tipo in ("thinking", "redacted_thinking"):
                        avanzamento("ragionamento")
                    elif tipo == "text":
                        avanzamento("scrittura", caratteri)
                elif evento.type == "content_block_delta" and getattr(evento.delta, "type", "") == "text_delta":
                    caratteri += len(evento.delta.text)
                    avanzamento("scrittura", caratteri)
            messaggio = stream.get_final_message()
            id_richiesta = _id_richiesta(stream)
    except Exception as e:
        raise _traduci(e)
    risposta = "".join(b.text for b in messaggio.content if b.type == "text")
    uso = {"modello": messaggio.model, "stop_reason": messaggio.stop_reason,
           "tracce": {k: v for k, v in (("id_risposta", getattr(messaggio, "id", None)),
                                        ("id_richiesta", getattr(messaggio, "_request_id", None) or id_richiesta)) if v}}
    for campo in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
        uso[campo] = getattr(messaggio.usage, campo, None) or 0
    return risposta, uso


def _id_richiesta(stream):
    """request-id della risposta in streaming, se l'SDK lo espone (dipende dalla versione)."""
    for nome in ("request_id", "_request_id"):
        v = getattr(stream, nome, None)
        if isinstance(v, str) and v:
            return v
    risposta = getattr(stream, "response", None)
    try:
        return risposta.headers.get("request-id") if risposta is not None else None
    except Exception:
        return None


def scheda(voce, chiave):
    """La descrizione del modello restituita dall'API al momento (id, nome, data). Non solleva errori: li riporta."""
    from datetime import datetime
    out = {"letta": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "endpoint": voce["endpoint"], "modello": voce["modello"]}
    try:
        m = _client(voce, chiave).models.retrieve(voce["modello"])
        out["models"] = m.model_dump(mode="json") if hasattr(m, "model_dump") else dict(m)
    except Exception as e:
        out["errore_models"] = str(_traduci(e))
    return out
