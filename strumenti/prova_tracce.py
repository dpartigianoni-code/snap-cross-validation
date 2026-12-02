"""Prova reale dei campi di replicabilità restituiti da un servizio, senza creare esecuzioni.

Uso (dalla cartella del progetto, con l'ambiente Python dell'app):
    .venv\\Scripts\\python strumenti\\prova_tracce.py <id della voce> [<id della voce> ...]
es. .venv\\Scripts\\python strumenti\\prova_tracce.py groq-gpt-oss-120b together-muse-glimmer-30b

Per ogni voce di modelli.json manda una richiesta minima («Rispondi solo: ok», con max_tokens ridotto: costa una
frazione di centesimo) e stampa il modello restituito, le tracce (id della risposta, system_fingerprint, id della
richiesta), i token e la scheda del modello (GET /models; con Ollama digest, dettagli e versione).
Non scrive nulla in dati/.

Con --ragionamento, per ogni voce prova una domanda che richiede di ragionare con i parametri della voce e con
alcune varianti (reasoning_effort low/high, reasoning abilitato o no) e stampa token di output e caratteri di
ragionamento: serve a capire quale parametro regola davvero il ragionamento di un modello.
    .venv\\Scripts\\python strumenti\\prova_tracce.py --ragionamento together-muse-glimmer-30b

Con --seed, per ogni voce manda la stessa richiesta (con i parametri della voce) quattro volte: due con seed 1, una
con seed 2 e una senza seed, e confronta risposta e ragionamento (impronta SHA-1). Se le due con seed 1 coincidono e
quella con seed 2 è diversa, il servizio applica il seed.
    .venv\\Scripts\\python strumenti\\prova_tracce.py --seed together-gpt-oss-120b together-muse-glimmer-30b

Con --campionamento, per ogni voce manda due volte la stessa richiesta con impostazioni estreme (temperature 0,
top_p 0.01, top_k 1) e con i parametri della voce. Se un parametro è applicato, con il valore estremo le due risposte
sono uguali (o quasi) mentre con la voce cambiano; se è ignorato, cambiano anche con il valore estremo.
    .venv\\Scripts\\python strumenti\\prova_tracce.py --campionamento together-gpt-oss-120b together-muse-glimmer-30b
"""
import json
import os
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
os.chdir(RADICE)

from snapcv import modelli  # noqa: E402
from snapcv.client import ErroreModello, client, scheda  # noqa: E402


def prova(mid):
    voce = modelli.trova(mid)
    chiave = modelli.chiave(voce["chiave_env"])[0]
    print(f"\n=== {mid}: {voce['modello']} su {voce['endpoint']}")
    ridotta = {**voce, "parametri": {**voce.get("parametri", {}), "max_tokens": 512}}
    try:
        testo, uso = client(voce).esegui(ridotta, chiave, [("Rispondi solo: ok", False)])
        print("risposta:", repr(testo[:80]))
        print("modello restituito:", uso.get("modello"))
        print("tracce:", json.dumps(uso.get("tracce"), ensure_ascii=False))
        print("token:", {k: uso.get(k) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens")})
        mancanti = [k for k in ("id_risposta", "system_fingerprint", "id_richiesta") if not (uso.get("tracce") or {}).get(k)]
        if mancanti:
            print("non restituiti dal servizio:", ", ".join(mancanti))
    except ErroreModello as e:
        print("ERRORE nella richiesta:", e)
    print("scheda:", json.dumps(scheda(voce, chiave), ensure_ascii=False, indent=1))


DOMANDA = ("Un progetto ha 7 processi elementari; ognuno ha 3 campi in più rispetto al precedente e il primo ne ha 4. "
           "Quanti campi in tutto? Rispondi solo con il numero.")
VARIANTI = [("parametri della voce", {}), ("reasoning_effort low", {"reasoning_effort": "low"}),
            ("reasoning_effort high", {"reasoning_effort": "high"}), ("reasoning disabilitato", {"reasoning": {"enabled": False}}),
            ("reasoning abilitato", {"reasoning": {"enabled": True}})]


def prova_ragionamento(mid):
    voce = modelli.trova(mid)
    chiave = modelli.chiave(voce["chiave_env"])[0]
    print(f"\n=== {mid}: ragionamento (risposta attesa: 91)")
    for nome, extra in VARIANTI:
        v = {**voce, "parametri": {**voce.get("parametri", {}), "max_tokens": 4096, **extra}}
        try:
            testo, uso = client(voce).esegui(v, chiave, [(DOMANDA, False)])
            t = uso.get("tracce") or {}
            print(f"{nome:24} risposta {testo.strip()[:20]!r:24} token di output {uso.get('output_tokens'):>5}   "
                  f"caratteri di ragionamento {t.get('caratteri_ragionamento', 0):>6}")
        except ErroreModello as e:
            print(f"{nome:24} ERRORE: {e}")


DOMANDA_SEED = ("Inventa il nome e una breve descrizione (circa 30 parole) di un'applicazione web immaginaria per "
                "gestire una piccola biblioteca di quartiere.")


def prova_seed(mid):
    voce = modelli.trova(mid)
    chiave = modelli.chiave(voce["chiave_env"])[0]
    print(f"\n=== {mid}: seed (parametri della voce: {json.dumps(voce.get('parametri'), ensure_ascii=False)})")
    risultati = {}
    for nome, seed in (("seed 1 (a)", 1), ("seed 1 (b)", 1), ("seed 2", 2), ("senza seed", None)):
        parametri = {**voce.get("parametri", {}), "max_tokens": 2048}
        if seed is not None:
            parametri["seed"] = seed
        try:
            testo, uso = client(voce).esegui({**voce, "parametri": parametri}, chiave, [(DOMANDA_SEED, False)])
        except ErroreModello as e:
            print(f"{nome:12} ERRORE: {e}")
            continue
        t = uso.get("tracce") or {}
        risultati[nome] = (testo.strip(), t.get("impronta_ragionamento"))
        print(f"{nome:12} output {uso.get('output_tokens'):>5} token  ragionamento {t.get('caratteri_ragionamento', 0):>5} car. "
              f"impronta {str(t.get('impronta_ragionamento'))[:10]}  fingerprint {t.get('system_fingerprint')}")
        print(f"{'':12} «{testo.strip()[:110]}»")
    a, b, c = (risultati.get(k) for k in ("seed 1 (a)", "seed 1 (b)", "seed 2"))
    if a and b:
        print("stesso seed  ->", "IDENTICHE (testo e ragionamento)" if a == b else
              "testo identico, ragionamento diverso" if a[0] == b[0] else "DIVERSE")
    if a and c:
        print("seed diverso ->", "diverse, come atteso" if a != c else "identiche: il seed sembra ignorato o il modello è deterministico")


def _inizio_comune(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def prova_campionamento(mid):
    voce = modelli.trova(mid)
    chiave = modelli.chiave(voce["chiave_env"])[0]
    print(f"\n=== {mid}: campionamento (parametri della voce: {json.dumps(voce.get('parametri'), ensure_ascii=False)})")
    base = {k: v for k, v in voce.get("parametri", {}).items() if k not in ("temperature", "top_p", "top_k", "seed")}
    prove = [("parametri della voce", dict(voce.get("parametri", {}))),
             ("temperature 0", {**base, "temperature": 0}),
             ("top_p 0.01", {**base, "temperature": 1, "top_p": 0.01}),
             ("top_k 1", {**base, "temperature": 1, "top_k": 1})]
    for nome, parametri in prove:
        parametri = {**parametri, "max_tokens": 2048}
        risposte = []
        for _ in range(2):
            try:
                testo, uso = client(voce).esegui({**voce, "parametri": parametri}, chiave, [(DOMANDA_SEED, False)])
                risposte.append((testo.strip(), (uso.get("tracce") or {}).get("impronta_ragionamento")))
            except ErroreModello as e:
                print(f"{nome:22} ERRORE: {e}")
                break
        if len(risposte) == 2:
            (ta, ra), (tb, rb) = risposte
            comune = _inizio_comune(ta, tb)
            esito = ("IDENTICHE (testo e ragionamento)" if (ta, ra) == (tb, rb) else
                     "testo identico, ragionamento diverso" if ta == tb else f"diverse dopo {comune} caratteri in comune")
            print(f"{nome:22} {esito}")
            print(f"{'':22} «{ta[:70]}»\n{'':22} «{tb[:70]}»")


if __name__ == "__main__":
    argomenti = sys.argv[1:]
    if not argomenti:
        sys.exit(__doc__)
    if argomenti[0] == "--ragionamento":
        for mid in argomenti[1:]:
            prova_ragionamento(mid)
    elif argomenti[0] == "--seed":
        for mid in argomenti[1:]:
            prova_seed(mid)
    elif argomenti[0] == "--campionamento":
        for mid in argomenti[1:]:
            prova_campionamento(mid)
    else:
        for mid in argomenti:
            prova(mid)
