"""Verifica del riuso della cache in una prova pilota (llama-server o Ollama), con le velocità misurate.

Uso (dalla cartella del progetto, con l'ambiente Python dell'app):
    .venv\\Scripts\\python strumenti\\verifica_cache.py <id dell'esecuzione> [--log <file di log di llama-server>]
L'id è quello dell'esecuzione (es. cf20261203-183000-ab12), visibile nella pagina dell'esecuzione e in dati\\cf.

Per ogni chiamata, nell'ordine in cui è stata eseguita, confronta il prompt con quello della chiamata precedente
(prefisso comune, dai file prompt.txt delle celle) e mostra quanti token il server ha riletto davvero:
- llama-server: timings.prompt_n (token riletti) e timings.cache_n (token ripresi dalla cache), esatti;
- Ollama: prompt_eval_count (token riletti); il totale si stima dai caratteri, con il rapporto caratteri/token della
  chiamata con più token riletti (di norma una lettura completa).
Rilettura minima = token del prompt dopo il prefisso comune con la chiamata precedente.
Esito: «ottimo» se i token riletti superano la rilettura minima di non più di 2.000 token (margine per i checkpoint
dei modelli ibridi), «nessuno» se è stato riletto oltre il 90% di un prompt che si poteva riusare in buona parte,
«parziale» negli altri casi; «necessario» quando il prompt cambia quasi dall'inizio (rilettura completa inevitabile).

Alla fine: riepilogo per tipo di passaggio (ripetizione dello stesso prompt, aggiunta del risultato dell'esperto,
aggiunta dello storico, cambio di fase), velocità di lettura e di generazione, lunghezza media delle risposte e
ragionamento (con le voci di Qwen3.5 deve essere assente).
Le celle non ancora riuscite mostrano l'errore dell'ultimo tentativo e non fanno da riferimento per la chiamata
successiva: una chiamata dopo un riavvio del server rilegge comunque tutto (esito «nessuno» senza colpa della cache).
Con --log riporta dal log di llama-server (--log-file) le impostazioni dei thread dell'ultimo avvio (da confrontare tra
le prove di ottimizzazione e da citare nella tesi) e conta le righe sulla rilettura completa e sui checkpoint del
contesto.
Non scrive nulla.
"""
import os
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
os.chdir(RADICE)

from snapcv import cf  # noqa: E402
from snapcv.util import leggi_json  # noqa: E402

MARGINE = 2000
RIGHE_LOG = {"rilettura completa forzata": "full prompt re-processing",
             "righe sui checkpoint": "checkpoint",
             "richieste annullate": "cancel task"}
THREAD_LOG = ("n_threads", "system_info")


def _stampa(testo=""):
    try:
        print(testo)
    except UnicodeEncodeError:
        print(testo.encode("ascii", "replace").decode("ascii"))


def _leggi_cella(cid, cella_id):
    """(esecuzione, prompt) dell'ultimo tentativo della cella, riuscito o no; None se la cella non è mai partita."""
    cartella = os.path.join(cf.CARTELLA, cid, "celle", cella_id)
    if os.path.exists(os.path.join(cartella, "esecuzione.json")):
        scelta = cartella
    else:
        tentativi = os.path.join(cartella, "tentativi")
        numeri = sorted(int(n) for n in os.listdir(tentativi) if n.isdigit()) if os.path.isdir(tentativi) else []
        if not numeri:
            return None
        scelta = os.path.join(tentativi, str(numeri[-1]))
    esecuzione = leggi_json(os.path.join(scelta, "esecuzione.json"), {})
    percorso = os.path.join(scelta, "prompt.txt")
    prompt = open(percorso, encoding="utf-8").read() if os.path.exists(percorso) else None
    return esecuzione, prompt


def _misure(esecuzione):
    """Token riletti, ripresi dalla cache (None se non noto), secondi di lettura, token generati, secondi di
    generazione, ragionamento presente."""
    t = esecuzione.get("tracce") or {}
    if "timings" in t:   # llama-server
        g = t["timings"]
        return (g.get("prompt_n"), g.get("cache_n"), (g.get("prompt_ms") or 0) / 1000, g.get("predicted_n"),
                (g.get("predicted_ms") or 0) / 1000, t.get("caratteri_ragionamento") or (1 if t.get("impronta_ragionamento") else 0))
    if "token_prompt" in t or "secondi_prompt" in t:   # Ollama
        return (t.get("token_prompt"), None, t.get("secondi_prompt") or 0, t.get("token_risposta"),
                t.get("secondi_generazione") or 0, t.get("caratteri_ragionamento") or 0)
    return None


def _ragionamento_atteso(config):
    """True o False se la voce del modello attiva o disattiva il ragionamento, None se non lo dice."""
    p = (config.get("modello_config") or {}).get("parametri") or {}
    for v in ((p.get("chat_template_kwargs") or {}).get("enable_thinking"), p.get("think")):
        if isinstance(v, bool):
            return v
    return None


def _base(variante):
    """"senza" o "con" esempi, qualunque sia il dato dell'esperto."""
    return "con" if cf.con_esempi(variante) else "senza"


def _ha_esperto(variante):
    return cf.con_esperto(variante) or cf.con_esperto_fase(variante)


def _passaggio(prec, c):
    if prec is None:
        return "prima chiamata"
    if prec["fase"] != c["fase"]:
        return "cambio di fase"
    if prec["variante"] == c["variante"]:
        return "ripetizione (stesso prompt)"
    if _base(prec["variante"]) == _base(c["variante"]) and _ha_esperto(c["variante"]) and not _ha_esperto(prec["variante"]):
        return "aggiunta del risultato dell'esperto"
    if _base(c["variante"]) == "con" and _base(prec["variante"]) == "senza":
        return "aggiunta dello storico"
    return "altro cambio di variante"


def main(argv):
    if not argv or argv[0].startswith("-"):
        _stampa(__doc__)
        return 1
    cid, log = argv[0], None
    if "--log" in argv:
        i = argv.index("--log")
        log = argv[i + 1] if i + 1 < len(argv) else None
    try:
        config = cf.leggi_config(cid)
    except Exception as e:
        _stampa(f"Esecuzione «{cid}» non leggibile: {e}. Gli id sono le cartelle in dati\\cf.")
        return 1
    ordine = {c["id"]: i for i, c in enumerate(cf.celle(config))}
    righe = []
    for c in cf.celle(config):
        letto = _leggi_cella(cid, c["id"])
        if letto is None:
            continue
        esecuzione, prompt = letto
        righe.append({**c, "esecuzione": esecuzione, "prompt": prompt, "misure": _misure(esecuzione)})
    if not righe:
        _stampa("Nessuna cella eseguita in questa esecuzione.")
        return 1
    righe.sort(key=lambda r: (r["esecuzione"].get("inizio") or "", ordine[r["id"]]))

    # caratteri per token per Ollama: dalla chiamata con più token riletti (di norma una lettura completa)
    piene = [r for r in righe if r["misure"] and r["misure"][0] and r["misure"][1] is None and r["prompt"]]
    cpt_ollama = None
    if piene:
        r = max(piene, key=lambda r: r["misure"][0])
        cpt_ollama = len(r["prompt"]) / r["misure"][0]

    _stampa(f"Esecuzione {cid}: modello {config['modello']}, {len(righe)} chiamate con dati.")
    _stampa(f"{'n':>2} {'fase':<12} {'variante':<14} {'rip':>3} {'passaggio':<36} {'totale':>7} {'minimo':>7} "
            f"{'riletti':>7} {'cache':>7} {'s lett.':>7} {'tok/s':>6} {'risp.':>6} {'tok/s':>6} {'ragion.':>7}  esito")
    prec, gruppi, lettura, generazione, risposte, ragionamento, car_ragionamento = None, {}, [0, 0.0], [0, 0.0], [], 0, []
    for n, r in enumerate(righe, 1):
        e, m, passaggio = r["esecuzione"], r["misure"], _passaggio(prec, r)
        if m is None:
            _stampa(f"{n:>2} {r['fase']:<12} {r['variante']:<14} {r['ripetizione']:>3} {'(tentativo non riuscito)':<36} "
                    f"nessuna misura: {(e.get('errore') or 'cella non conclusa')[:90]}")
            continue
        riletti, in_cache, s_lett, risp, s_gen, ragiona = m
        if in_cache is not None:
            totale = (riletti or 0) + in_cache
            cpt = len(r["prompt"]) / totale if r["prompt"] and totale else 3.0
        else:
            cpt = cpt_ollama or 3.0
            totale = round(len(r["prompt"]) / cpt) if r["prompt"] else None
        comune = len(os.path.commonprefix([prec["prompt"], r["prompt"]])) if prec and prec.get("prompt") and r["prompt"] else 0
        minimo = max(0, round(totale - comune / cpt)) if totale else None
        if riletti is None or totale is None:
            esito = "?"
        elif minimo >= 0.9 * totale:
            esito = "necessario"
        elif riletti <= minimo + MARGINE:
            esito = "ottimo"
        elif riletti >= 0.9 * totale:
            esito = "nessuno"
        else:
            esito = "parziale"
        if e.get("errore"):
            esito += " (cella in errore)"
        _stampa(f"{n:>2} {r['fase']:<12} {r['variante']:<14} {r['ripetizione']:>3} {passaggio:<36} {totale or 0:>7} "
                f"{minimo or 0:>7} {riletti or 0:>7} {in_cache if in_cache is not None else '-':>7} {s_lett:>7.0f} "
                f"{(riletti or 0) / s_lett if s_lett else 0:>6.1f} {risp or 0:>6} {(risp or 0) / s_gen if s_gen else 0:>6.1f} "
                f"{'sì' if ragiona else 'no':>7}  {esito}")
        gruppi.setdefault(passaggio, []).append((esito, riletti or 0, minimo or 0, totale or 0))
        if riletti and riletti >= 2000 and s_lett:
            lettura[0] += riletti
            lettura[1] += s_lett
        if risp and s_gen:
            generazione[0] += risp
            generazione[1] += s_gen
            risposte.append(risp)
        ragionamento += bool(ragiona)
        if ragiona and ragiona > 1:
            car_ragionamento.append((ragiona, cpt))
        prec = r

    _stampa()
    _stampa("Riepilogo per tipo di passaggio (token riletti in media / rilettura minima / totale del prompt):")
    for passaggio, voci in gruppi.items():
        esiti = {}
        for x in voci:
            esiti[x[0]] = esiti.get(x[0], 0) + 1
        media = lambda i: round(sum(x[i] for x in voci) / len(voci))  # noqa: E731
        _stampa(f"  {passaggio:<36} {len(voci):>2} chiamate: {media(1):>7} / {media(2):>7} / {media(3):>7}   "
                + ", ".join(f"{k} {v}" for k, v in sorted(esiti.items())))
    _stampa()
    if lettura[1]:
        _stampa(f"Velocità di lettura (chiamate con almeno 2.000 token riletti): {lettura[0] / lettura[1]:.1f} token/s")
    if generazione[1]:
        _stampa(f"Velocità di generazione: {generazione[0] / generazione[1]:.1f} token/s; "
                f"risposte di {round(sum(risposte) / len(risposte))} token in media (da {min(risposte)} a {max(risposte)})")
    atteso, chiamate = _ragionamento_atteso(config), sum(len(v) for v in gruppi.values())
    avviso = ""
    if atteso is False and ragionamento:
        avviso = " (la voce lo disattiva: controlla il server)"
    elif atteso is True and ragionamento < chiamate:
        avviso = " (la voce lo attiva: alcune chiamate non hanno ragionato)"
    _stampa(f"Ragionamento presente in {ragionamento} chiamate su {chiamate}" + avviso)
    if car_ragionamento:
        media_car = sum(c for c, _ in car_ragionamento) / len(car_ragionamento)
        media_tok = sum(c / cpt for c, cpt in car_ragionamento) / len(car_ragionamento)
        _stampa(f"Ragionamento: {media_car:,.0f} caratteri in media, circa {media_tok:,.0f} token "
                "(con il ragionamento la colonna «risp.» conta ragionamento e risposta insieme)")
    if cpt_ollama and any(r["misure"] and r["misure"][1] is None for r in righe):
        _stampa(f"Ollama: totale dei token stimato con {cpt_ollama:.2f} caratteri per token.")

    if log:
        _stampa()
        if not os.path.exists(log):
            _stampa(f"Log non trovato: {log}")
        else:
            conti, thread = {k: 0 for k in RIGHE_LOG}, []
            with open(log, encoding="utf-8", errors="replace") as f:
                for riga in f:
                    if any(x in riga for x in THREAD_LOG):
                        thread.append(riga.strip())
                    for k, testo in RIGHE_LOG.items():
                        if testo in riga:
                            conti[k] += 1
            _stampa("Log di llama-server: " + ", ".join(f"{k} {v}" for k, v in conti.items()))
            _stampa("Thread (ultime righe del log che li riportano, cioè dell'ultimo avvio del server):")
            for riga in thread[-3:] or ["(nessuna riga con n_threads o system_info nel log)"]:
                _stampa("  " + riga[:220])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
