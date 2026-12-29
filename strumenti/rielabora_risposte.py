"""Rilegge con il recupero (snapcv/recupero.py) le risposte già salvate delle celle non riuscite, senza richiamare
il modello, e le registra come riuscite; poi l'Excel e i risultati dell'app le comprendono.

Uso (dalla cartella del progetto, con l'app ferma o senza esecuzioni in corso):
  .venv\\Scripts\\python strumenti\\rielabora_risposte.py --prova --tutte      solo il resoconto, non scrive nulla
  .venv\\Scripts\\python strumenti\\rielabora_risposte.py cf20261213-115614-956e
  .venv\\Scripts\\python strumenti\\rielabora_risposte.py --tutte               tutte le esecuzioni con Gemma

Vale solo per le esecuzioni con Gemma: per gli altri modelli lo strumento si rifiuta.
"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from snapcv import cf, recupero  # noqa: E402


TIPI = {"chiave del codice": "chiave del codice scritta male", "elenco degli elementi": "elenco degli elementi riaperto",
        "parentesi": "parentesi corrette o riordinate", "": ""}
TIPI.pop("")


def main(argomenti):
    prova = "--prova" in argomenti
    ids = [a for a in argomenti if not a.startswith("--")]
    if "--tutte" in argomenti:
        ids = sorted(d for d in os.listdir(cf.CARTELLA) if os.path.exists(os.path.join(cf.CARTELLA, d, "config.json"))
                     and recupero.ammesso(cf.leggi_config(d)))
    if not ids:
        print(__doc__)
        return 1
    for cid in ids:
        esiti = cf.rielabora(cid, prova=prova)
        rec = [e for e in esiti if e["recuperata"]]
        nome = cf.leggi_config(cid).get("nome", "")
        print(f"\n{cid} ({nome}): {len(esiti)} celle non riuscite, {len(rec)} "
              f"{'recuperabili' if prova else 'recuperate'}")
        tipi = Counter(t for e in rec for t in {TIPI[k] for c in e["correzioni"] for k in TIPI if c.startswith(k)})
        for tipo, n in tipi.most_common():
            print(f"   {n:4} celle con {tipo}")
        for e in esiti:
            if not e["recuperata"]:
                print(f"   non recuperata  {e['cella']}: {e['motivo'][:110]}")
    if prova:
        print("\nProva: nessun file scritto. Togli --prova per registrare le celle recuperate.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
