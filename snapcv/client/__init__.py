"""Client dei provider LLM. Ogni modulo espone le stesse tre funzioni:

  esegui(voce, chiave, blocchi, avanzamento) -> (testo della risposta, uso)
      blocchi: [(testo, in_cache)] in un unico messaggio dell'utente, senza strumenti né altro contesto.
      uso: modello, stop_reason ("end_turn", "max_tokens", "refusal" o quello del provider), input_tokens,
           output_tokens, cache_creation_input_tokens, cache_read_input_tokens, tracce (identificativi della risposta
           e della richiesta, system_fingerprint se c'è: servono a documentare la replicabilità).
      avanzamento(stato, dettaglio): "invio", "ragionamento", "scrittura" (con i caratteri ricevuti).
  conta_token(voce, chiave, blocchi) -> numero esatto di token della richiesta, oppure None se il provider non lo dice
  verifica(voce, chiave) -> None, oppure solleva ErroreModello (chiave o modello non validi)
  scheda(voce, chiave) -> descrizione del modello data dal servizio al momento (facoltativa; non solleva errori)

voce è la voce di modelli.json. Per un provider nuovo si aggiunge qui un modulo con queste funzioni.
"""
from . import anthropic_api, ollama_api, openai_api
from .base import ErroreModello

PROVIDER = {
    "anthropic": anthropic_api,   # API Messages di Anthropic (Claude), con la cache dei blocchi
    "openai": openai_api,         # Chat Completions compatibili con OpenAI: Groq, OpenRouter, llama.cpp, vLLM, OpenAI...
    "ollama": ollama_api,         # API nativa di Ollama: contesto (num_ctx) in ogni richiesta, niente tagli silenziosi
}


def client(voce):
    try:
        return PROVIDER[voce["provider"]]
    except KeyError:
        raise ErroreModello(f"provider non supportato: {voce.get('provider')}")


def scheda(voce, chiave):
    """Descrizione del modello data dal servizio al momento, per documentare l'esecuzione; mai un errore."""
    try:
        funzione = getattr(client(voce), "scheda", None)
        return funzione(voce, chiave) if funzione else {"errore": "il client non fornisce la scheda del modello"}
    except Exception as e:
        return {"errore": f"{e.__class__.__name__}: {e}"}


__all__ = ["PROVIDER", "ErroreModello", "client", "scheda"]
