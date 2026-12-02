"""Configurazione dei modelli LLM (file modelli.json) e chiavi API (file .env).

Ogni voce di modelli.json descrive un modello:
  id             identificativo usato dall'applicazione e salvato nelle esecuzioni (unico, non cambiarlo dopo l'uso)
  nome           nome mostrato nell'interfaccia
  provider       quale client effettua la chiamata (vedi snapcv/client): "anthropic", "openai" (qualsiasi servizio
                 compatibile con le Chat Completions di OpenAI: Groq, OpenRouter, llama.cpp, vLLM...) oppure "ollama"
                 (API nativa di Ollama, con il contesto num_ctx in ogni richiesta)
  modello        il nome del modello per il provider (es. "claude-opus-5-5", "openai/gpt-oss-120b", "llama3.1:8b")
  endpoint       indirizzo base dell'API (es. "https://api.groq.com/openai/v1", "http://localhost:11434/v1")
  chiave_env     nome della variabile con la chiave API (nel file .env o nell'ambiente); "" se non serve
  parametri      parametri della richiesta, con i nomi del provider; il client li passa così come sono
                 (per "anthropic": max_tokens ed effort hanno un trattamento dedicato, vedi client/anthropic_api.py)
  prezzi         USD per milione di token: input, output, cache_scrittura, cache_lettura (0 per i modelli gratuiti)
  contesto_token facoltativo: contesto del modello in token; non partono le celle la cui richiesta (stima) più la
                 risposta massima (max_tokens o num_predict) lo supera
  caratteri_per_token  facoltativo: caratteri per token della stima (predefinito 3,5; più basso = più prudente)
  gratuito, note facoltativi, solo descrittivi
  intestazioni, timeout_secondi, tentativi_rete   facoltativi (vedi i client)

Aggiungere un modello di un provider già supportato = aggiungere una voce. Un provider nuovo = un nuovo client in
snapcv/client/ registrato in snapcv/client/__init__.py.

Riproducibilità: alla creazione un'esecuzione salva provider, modello, endpoint e parametri della voce. Se la voce
cambia, le celle rimaste di quell'esecuzione non partono (per risultati confrontabili si crea una nuova esecuzione).
"""
import json
import os
import threading

from . import RADICE
from .util import ErroreArchivio

FILE_MODELLI = os.path.join(RADICE, "modelli.json")
FILE_ENV = os.path.join(RADICE, ".env")
CAMPI_RIPRODUCIBILI = ("provider", "modello", "endpoint", "parametri")
PREZZI_ZERO = {"input": 0.0, "output": 0.0, "cache_scrittura": 0.0, "cache_lettura": 0.0}
ENDPOINT_ANTHROPIC = "https://api.anthropic.com"
_cache = {"mtime": None, "dati": None}
_blocco = threading.Lock()


def _valida(voci):
    from .client import PROVIDER
    if not isinstance(voci, list) or not voci:
        raise ErroreArchivio("modelli.json: serve un elenco \"modelli\" con almeno una voce")
    visti = set()
    out = []
    for i, v in enumerate(voci, start=1):
        if not isinstance(v, dict):
            raise ErroreArchivio(f"modelli.json: la voce {i} non è un oggetto")
        mid = str(v.get("id") or "").strip()
        if not mid:
            raise ErroreArchivio(f"modelli.json: la voce {i} non ha l'id")
        if mid in visti:
            raise ErroreArchivio(f"modelli.json: l'id «{mid}» compare più volte")
        visti.add(mid)
        if v.get("provider") not in PROVIDER:
            raise ErroreArchivio(f"modelli.json, «{mid}»: provider «{v.get('provider')}» non supportato "
                                 f"(disponibili: {', '.join(PROVIDER)})")
        if not str(v.get("modello") or "").strip():
            raise ErroreArchivio(f"modelli.json, «{mid}»: manca «modello»")
        if not str(v.get("endpoint") or "").strip():
            raise ErroreArchivio(f"modelli.json, «{mid}»: manca «endpoint»")
        parametri = v.get("parametri") or {}
        if not isinstance(parametri, dict):
            raise ErroreArchivio(f"modelli.json, «{mid}»: «parametri» deve essere un oggetto")
        prezzi = {**PREZZI_ZERO, **{k: float(x) for k, x in (v.get("prezzi") or {}).items() if k in PREZZI_ZERO}}
        out.append({**v, "id": mid, "nome": v.get("nome") or mid, "parametri": parametri, "prezzi": prezzi,
                    "endpoint": str(v["endpoint"]).rstrip("/"), "chiave_env": str(v.get("chiave_env") or "").strip()})
    return out


def elenco():
    """Le voci di modelli.json (si rilegge se il file cambia)."""
    with _blocco:
        if not os.path.exists(FILE_MODELLI):
            raise ErroreArchivio("manca il file modelli.json nella cartella dell'applicazione")
        mtime = os.path.getmtime(FILE_MODELLI)
        if _cache["mtime"] != mtime:
            with open(FILE_MODELLI, encoding="utf-8") as f:
                try:
                    dati = json.load(f)
                except json.JSONDecodeError as e:
                    raise ErroreArchivio(f"modelli.json non è un JSON valido: {e}")
            _cache["dati"] = _valida(dati.get("modelli") if isinstance(dati, dict) else None)
            _cache["mtime"] = mtime
        return [dict(v) for v in _cache["dati"]]


def trova(mid):
    for v in elenco():
        if v["id"] == mid:
            return v
    raise ErroreArchivio(f"il modello «{mid}» non è in modelli.json")


def riproducibile(voce):
    """La parte della voce che decide la richiesta: si salva nell'esecuzione e si confronta prima di ogni avvio."""
    return {k: voce.get(k) for k in CAMPI_RIPRODUCIBILI}


def del_config(config):
    """Provider, modello, endpoint e parametri usati dall'esecuzione. Le esecuzioni dell'applicazione precedente
    non li salvavano: usavano l'API di Anthropic con max_tokens 64000 e l'effort salvato nella configurazione."""
    if config.get("modello_config"):
        return config["modello_config"]
    return {"provider": "anthropic", "modello": config["modello"], "endpoint": ENDPOINT_ANTHROPIC,
            "parametri": {"max_tokens": 64000, "effort": config.get("effort") or "high"}}


def effort(voce):
    p = voce.get("parametri") or {}
    return str(p.get("effort") or p.get("reasoning_effort") or "")


# --- chiavi API --------------------------------------------------------------------------------

def _leggi_env():
    valori = {}
    if os.path.exists(FILE_ENV):
        with open(FILE_ENV, encoding="utf-8-sig") as f:
            for riga in f:
                riga = riga.strip()
                if riga and not riga.startswith("#") and "=" in riga:
                    k, v = riga.split("=", 1)
                    valori[k.strip()] = v.strip().strip('"').strip("'")
    return valori


def chiave(nome_env):
    """(chiave, fonte) con fonte "file .env", "variabile d'ambiente" oppure None."""
    if not nome_env:
        return "", None
    dal_file = _leggi_env().get(nome_env, "")
    if dal_file:
        return dal_file, "file .env"
    dall_ambiente = os.environ.get(nome_env, "").strip()
    if dall_ambiente:
        return dall_ambiente, "variabile d'ambiente"
    return "", None


def nomi_chiavi():
    return sorted({v["chiave_env"] for v in elenco() if v["chiave_env"]})


def salva_chiave(nome_env, valore):
    if nome_env not in nomi_chiavi():
        raise ErroreArchivio(f"{nome_env} non è la chiave di nessun modello in modelli.json")
    valore = (valore or "").strip()
    if any(c in valore for c in "\r\n"):
        raise ErroreArchivio("la chiave non può contenere a capo")
    valori = _leggi_env()
    if valore:
        valori[nome_env] = valore
    else:
        valori.pop(nome_env, None)
    righe = ["# Chiavi API dei modelli (vedi modelli.json, campo chiave_env). Non condividere questo file."]
    righe += [f"{k}={v}" for k, v in valori.items()]
    with open(FILE_ENV, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


def mascherata(valore):
    if not valore:
        return ""
    return valore[:7] + "…" + valore[-4:] if len(valore) > 16 else "…"


def stato_chiavi():
    out = {}
    for nome in nomi_chiavi():
        valore, fonte = chiave(nome)
        out[nome] = {"presente": bool(valore), "fonte": fonte, "mascherata": mascherata(valore)}
    return out


def costo(uso, prezzi):
    """Costo stimato in USD dai token usati e dai prezzi per milione di token."""
    return round((
        (uso.get("input_tokens") or 0) * prezzi.get("input", 0)
        + (uso.get("cache_creation_input_tokens") or 0) * prezzi.get("cache_scrittura", 0)
        + (uso.get("cache_read_input_tokens") or 0) * prezzi.get("cache_lettura", 0)
        + (uso.get("output_tokens") or 0) * prezzi.get("output", 0)
    ) / 1_000_000, 4)
