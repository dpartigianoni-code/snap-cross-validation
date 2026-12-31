# SNAP cross-validation

Applicazione locale per il **conteggio per fase con cross-validation** degli SNAP Point (IFPUG SNAP, APM 2.4) con più modelli LLM, gratuiti o a pagamento.

Per ogni fase (Proposal, Requirements, Design, Construction) il modello legge solo i documenti disponibili in quella fase. Indica gli elementi e i parametri che l'esperto conterà nel software finale. Gli SP li calcola l'applicazione con le tabelle dell'APM. Ogni progetto, a turno, è quello da contare e gli altri fanno da esempio. I concorrenti sono quattro:

- esperto della stessa fase;
- regola base (mediana degli SP finali degli esempi);
- modello senza esempi;
- modello con esempi.

È la sezione «Conteggio per fase» dell'applicazione `snap-conteggi`, separata in un progetto indipendente. Rispetto all'originale aggiunge la gestione dei progetti e della loro documentazione per fase, e la scelta tra più modelli e provider.

## Avvio

Serve Python 3.10 o successivo.

- **Windows:** doppio clic su `avvia.bat`. La prima volta prepara l'ambiente in `.venv`.
- **In alternativa:**
  ```
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
  .venv\Scripts\python app.py
  ```

Si apre il browser su http://127.0.0.1:5050. La porta 5050 è diversa da quella di `snap-conteggi`, quindi le due app possono girare insieme. Dopo una modifica a `app.py` o a `snapcv/` va riavviata; per `static/` basta ricaricare la pagina.

## Sezioni

- **Progetti:** per ogni progetto si gestiscono:
  - nome e tipo di sviluppo (SVIL o MEV);
  - confine e processi elementari;
  - la **documentazione per fase**: proposta (Proposal), requisiti (Requirements), design (Design), codice (Construction, da cartella o .zip). Formati: .md, .txt, .docx, .pdf, .html;
  - le partizioni di ogni fase;
  - gli SP dell'esperto per fase e sotto-categoria. Quelli di Construction sono il riferimento.

  Un progetto si può escludere dalla scelta del Conteggio per fase con la casella «Escludi dalla scelta dei progetti» nella sua pagina (campo `escluso_cf` di `progetto.json`): non compare più tra i progetti da stimare e dello storico delle nuove esecuzioni, le esecuzioni esistenti non cambiano. Dal 02/12/2026 è escluso P6-OpenEMR, altra versione di P6-Requisiti_1-5_v2 con gli stessi SP finali.

  Si creano progetti nuovi, vuoti o copiati da uno esistente. Un progetto usato da un'esecuzione non si può eliminare. Se lo modifichi, le celle rimaste di quell'esecuzione non partono più: per una variante usa «Duplica».
- **Conteggio per fase:** crei un'esecuzione scegliendo progetti da stimare, storico, fasi, varianti, ripetizioni, istruzioni e modello (vedi sotto). Poi controlli l'anteprima e i controlli anti-leakage, avvii tutte le celle oppure solo alcune fasi, alcuni progetti da stimare o alcune varianti, e leggi i risultati. Puoi scaricare un Excel a 5 fogli e un CSV della sintesi.
- **Modelli e chiavi API:** mostra i modelli di `modelli.json`, salva le chiavi nel file `.env` e verifica che un modello risponda.

## Scelte di un'esecuzione (dal 02/12/2026)

Tutte si fanno alla creazione e restano salvate in `config.json`:

| Scelta | Dove | Note |
|---|---|---|
| Progetti da stimare | colonna «Da stimare» | almeno 1; ognuno, a turno, è il progetto da contare |
| Storico | colonna «Storico» | progetti usati come esempi e per la regola base; possono essere anche progetti che non si stimano. Il progetto da contare non è mai nel proprio storico |
| Fasi | «Fasi da stimare» | Proposal, Requirements, Design, Construction |
| Con o senza storico | «Storico» | senza: nessun esempio; con: per ogni progetto dello storico i documenti della stessa fase (in Construction fino al Design) e gli SP finali dell'esperto per sotto-categoria |
| Dato dell'esperto sul progetto da stimare | «Dato dell'esperto sul progetto da stimare» | senza; con il risultato finale: il modello riceve anche gli SP finali dell'esperto, per sotto-categoria e totale; con la stima dell'esperto nella fase (dal 29/12/2026): al posto degli SP finali riceve quelli stimati dall'esperto nella fase da stimare |
| Ripetizioni | «Ripetizioni» | da 1 a 20; con i provider `openai` e `ollama` la ripetizione n usa seed = n |
| Istruzioni | «Istruzioni» | un file di `prompt/` (vedi sotto) |

Le scelte su storico ed esperto si combinano in un massimo di 6 **varianti**, che sono i concorrenti del modello:

| Variante (id) | Esempi | Dato dell'esperto del progetto |
|---|---|---|
| `senza` | no | nessuno |
| `con` | sì | nessuno |
| `senza-esperto` | no | SP finali |
| `con-esperto` | sì | SP finali |
| `senza-esempi-esperto-fase` | no | SP stimati nella fase |
| `con-esempi-esperto-fase` | sì | SP stimati nella fase |

Per creare un'esecuzione con le sole varianti con l'esperto nella fase, in «Dato dell'esperto sul progetto da stimare» si lascia spuntata solo «Con la stima dell'esperto nella fase».

Le esecuzioni create prima hanno le varianti `senza` e `con`, e le loro richieste restano identiche (verificato sulle 400 celle di «Fable_x10_v1_3.1»: stesse richieste, controlli, risultati, CSV ed Excel).

- **Risultato finale dell'esperto:** il blocco `<risultato_esperto>` va tra `<progetto>` e `<domanda>`. Il testo è in `prompt/risultato_esperto.txt`, con il segnaposto `{RISULTATO_ESPERTO}` dove l'applicazione scrive gli SP. È una bozza da rivedere prima di creare le esecuzioni: la sua impronta si salva nell'esecuzione e, se cambia, le celle rimaste non partono. Un controllo anti-leakage verifica che del progetto ci siano solo gli SP finali, una volta e solo in quel blocco, e che le altre varianti non li abbiano.
- **Stima dell'esperto nella fase:** è lo stesso blocco `<risultato_esperto>`, nella stessa posizione, con il testo di `prompt/stima_esperto_fase.txt` (segnaposti `{FASE}` e `{STIMA_ESPERTO_FASE}`); il resto della richiesta è identico alle varianti con il finale. Ha una sua impronta. Il controllo anti-leakage verifica che del progetto ci siano solo gli SP dell'esperto in quella fase, non quelli finali né quelli delle altre fasi. In Construction la stima della fase è il valore finale. Servono gli SP dell'esperto per sotto-categoria in ogni fase scelta. Nei risultati si legge anche quanti progetti il modello migliora, lascia uguali o peggiora rispetto all'esperto della fase.
- **Istruzioni:** ogni file `.txt` di `prompt/` con i marcatori `<esempi>`, `<progetto>` e `<domanda>` si può scegliere (esclusi `risultato_esperto.txt` e `stima_esperto_fase.txt`). Il manuale ridotto entra nella richiesta solo se le istruzioni hanno il segnaposto `{MANUALE_SNAP}`: per un contesto ridotto basta un file di istruzioni senza segnaposto. `cv_conteggio_fasi.txt` è quello delle esecuzioni di Fable: non va modificato.
- **Regola base:** mediana degli SP finali dello storico; senza storico non c'è.
- **Avvio:** nella scheda Esecuzione, per fasi, progetti da stimare e varianti con celle da eseguire compaiono le caselle con il numero di celle. Togliendo una spunta partono solo le celle scelte; le scelte si combinano. Le API: `POST /api/cf/<id>/avvia` con `{"fasi": [...], "progetti": [...], "varianti": [...]}` (tutti facoltativi) e `GET /api/cf/<id>/stima?fasi=…&progetti=…&varianti=…`.
- **Ordine delle celle:** fase, progetto, variante (`senza`, `senza-esperto`, `senza-esempi-esperto-fase`, `con`, `con-esperto`, `con-esempi-esperto-fase`), ripetizione: ogni variante riusa il prefisso più lungo della precedente nella cache del servizio (anche quella dei server locali).
- **Risultati:** un progetto entra nel confronto di una fase quando ha tutte le ripetizioni riuscite in tutte le varianti. Oltre alle letture di prima, per ogni coppia `senza`/`senza-esperto` e `con`/`con-esperto` si legge se il finale dell'esperto avvicina la stima al finale.

## Qwen3-30B-A3B-Instruct-2507 in locale (02/12/2026)

Due voci in `modelli.json`, gratuite, per lo stesso modello (Qwen, pesi aperti Apache 2.0, MoE con 30,5 miliardi di parametri e 3,3 attivi, senza ragionamento, contesto nativo di 262.144 token):

- `ollama-qwen3-30b-a3b-instruct-2507-q4km`: provider `ollama` (nuovo), modello `qwen3:30b-a3b-instruct-2507-q4_K_M` della libreria di Ollama.
- `llamacpp-qwen3-30b-a3b-instruct-2507-q4km`: provider `openai` verso `llama-server` di llama.cpp, con un GGUF Q4_K_M.

Parametri di entrambe: contesto 262.144, risposta massima 16.384 token, campionamento raccomandato da Qwen per l'Instruct-2507 (temperature 0.7, top_p 0.8, top_k 20, min_p 0) scritto esplicitamente, penalità neutre (repeat_penalty 1, presence_penalty 0, per non penalizzare le parti ripetute del JSON), seed = numero della ripetizione. Con questo contesto entrano anche le richieste più lunghe (Construction di P2 con esempi: circa 614.000 caratteri, circa 190.000 token).

**Con Ollama:**
1. `ollama pull qwen3:30b-a3b-instruct-2507-q4_K_M` (19 GB).
2. Conviene `OLLAMA_NUM_PARALLEL=1` (una richiesta alla volta: la cache KV non si moltiplica). La cache KV a 262.144 token occupa circa 24 GiB in f16: con i pesi servono circa 48 GB di RAM liberi.
3. Pagina Modelli → «Verifica»: controlla che il modello ci sia e lo carica con il contesto della voce.

Il provider `ollama` usa l'API nativa (`/api/chat`), non `/v1`: invia `num_ctx` in ogni richiesta e `"truncate": false`, `"shift": false`, così una richiesta troppo lunga riceve un errore invece di essere tagliata (l'API `/v1` di Ollama ignora `num_ctx` e taglia senza avvisare). In ogni `esecuzione.json` restano token e durate del caricamento, del prompt e della generazione, con le velocità in token al secondo; `modello.json` dell'esecuzione registra digest, quantizzazione, parametri del Modelfile, impronta del template, versione di Ollama e modelli caricati.

**Con llama.cpp:** avviare prima il server con un solo slot e tutto il contesto, per esempio
```
llama-server -m Qwen3-30B-A3B-Instruct-2507-Q4_K_M.gguf -c 262144 -np 1 --jinja -to 86400 --port 8080
```
Con `-np` maggiore di 1 il contesto si divide tra gli slot. In ogni `esecuzione.json` restano i `timings` di llama-server (token e millisecondi del prompt, anche quelli ripresi dalla cache, e della risposta); `modello.json` registra file del modello, contesto, slot e versione (`/props`).

**Contesto e tempi:**
- Una cella non parte se la richiesta stimata più la risposta massima supera `contesto_token`. La stima usa `caratteri_per_token` della voce: 3 per Qwen, prudente rispetto ai circa 3,2 misurati sui prompt di Fable.
- `timeout_secondi` è 6 ore: su CPU la lettura di un prompt lungo può durare ore senza che il server invii dati. Dopo un timeout la cella non si ripete da sola.
- Senza GPU una cella può durare da pochi minuti a qualche ora (stime in `claude/jamba_tempi_lenovo.md` del progetto).

## Modelli: `modelli.json`

Una voce per modello:

| Campo | Significato |
|---|---|
| `id` | identificativo salvato nelle esecuzioni: non cambiarlo dopo l'uso |
| `nome` | nome mostrato |
| `provider` | client che fa la chiamata: `anthropic`, `openai` oppure `ollama` |
| `modello` | nome del modello per il provider |
| `endpoint` | indirizzo base dell'API |
| `chiave_env` | nome della chiave nel file `.env` o nell'ambiente; `""` se non serve |
| `parametri` | parametri della richiesta, con i nomi del provider; passati così come sono |
| `prezzi` | USD per milione di token: `input`, `output`, `cache_scrittura`, `cache_lettura` |
| `contesto_token` | facoltativo: non partono le celle la cui richiesta (stima) più la risposta massima (`max_tokens` o `num_predict`) lo supera |
| `caratteri_per_token` | facoltativo: caratteri per token della stima (predefinito 3,5; più basso = più prudente) |
| `gratuito`, `note` | descrittivi |
| `intestazioni`, `timeout_secondi`, `tentativi_rete` | facoltativi |

**Aggiungere un modello di un provider supportato** richiede solo una voce nuova. Per esempio, un modello gratuito di OpenRouter:

```json
{"id": "openrouter-llama-free", "nome": "Llama (OpenRouter, free)", "provider": "openai",
 "modello": "meta-llama/<nome-del-modello>:free", "endpoint": "https://openrouter.ai/api/v1",
 "chiave_env": "OPENROUTER_API_KEY", "parametri": {"max_tokens": 16000},
 "prezzi": {}, "contesto_token": 131072, "gratuito": true}
```

**Provider supportati** (`snapcv/client/`):

- `anthropic` (`anthropic_api.py`): API Messages di Claude. Il messaggio è diviso in blocchi; istruzioni, esempi e progetto vanno nella cache di 1 ora. `effort` va in `output_config`. La richiesta è identica a quella di `snap-conteggi`.
- `openai` (`openai_api.py`): qualsiasi servizio compatibile con le Chat Completions di OpenAI, per esempio Groq, OpenRouter, llama.cpp (`llama-server`), vLLM, LM Studio o OpenAI. Il testo è lo stesso, in un unico messaggio. Su errori di rete, 429 e 5xx il client riprova da solo, rispettando `retry-after`.
- `ollama` (`ollama_api.py`): API nativa di Ollama. I parametri della voce vanno in `options` (tranne `keep_alive`, `think` e `format`); `num_ctx` in ogni richiesta, `truncate` e `shift` sempre false.

**Un provider diverso** richiede un modulo nuovo in `snapcv/client/` con le funzioni `esegui`, `conta_token` e `verifica`, registrato in `snapcv/client/__init__.py`. Il resto dell'applicazione non cambia.

**Riproducibilità:** alla creazione l'esecuzione salva `provider`, `modello`, `endpoint` e `parametri` della voce. Se poi la voce cambia, le celle rimaste non partono. Per un'impostazione diversa conviene aggiungere una voce nuova con un altro `id`.

**Tracce per documentare la replicabilità (22/11/2026):**

- In ogni `esecuzione.json`, accanto a `modello_richiesto` e `modello` (restituito dal servizio), il campo `tracce` contiene ciò che il servizio restituisce: `id_risposta`, `system_fingerprint` (configurazione del server; non tutti i servizi lo danno), `id_richiesta` (intestazione HTTP `x-request-id` o `request-id`) e, con Groq, `id_groq`. Le esecuzioni precedenti non hanno questo campo.
- Alla creazione di un'esecuzione, `dati/cf/<id>/modello.json` conserva il modello come lo descrive il servizio in quel momento: la voce di `GET /models` (con Together anche quantizzazione e contesto, se li indica) e, con Ollama, digest del file, dettagli (formato, quantizzazione, dimensione), parametri e versione di Ollama. Con Claude la risposta di `GET /v1/models/<id>`. Se il servizio non risponde, il file riporta l'errore e la creazione procede. È solo documentazione: non entra nei controlli né nei calcoli.
- **Seed per ripetizione:** con i provider `openai` (Together, Groq, llama.cpp...) e `ollama` la ripetizione n invia `seed` = n, registrato in `esecuzione.json`; l'esecuzione lo dichiara in `config.json` con `"seed": "ripetizione"`. Ogni ripetizione resta un'estrazione diversa e chi replica usa gli stessi seed: con Ollama, a parità di digest, versione e GPU, le risposte si riottengono identiche; sui servizi cloud il seed è «best effort». Una voce con un `seed` fisso nei parametri viene rifiutata alla creazione. L'API di Anthropic non ha il seed (`"seed": null`). Le esecuzioni precedenti non inviano il seed.
- **Verifica del 22/11/2026 su Together (serverless), con `strumenti/prova_tracce.py --seed`:** per gpt-oss-120b e Muse Glimmer 30B due richieste identiche con seed 1 hanno dato risposte e ragionamenti diversi, con lo stesso `system_fingerprint`. Non si distingue se il seed è ignorato o se prevale il non determinismo del servizio (con `--campionamento`, anche a temperatura 0 le risposte cambiano, pur concentrandosi su poche varianti): in ogni caso su Together la generazione è replicabile solo in senso statistico. Il seed resta inviato e registrato (è il comportamento documentato e serve con Ollama).
- `strumenti/prova_tracce.py <id della voce> ...` fa una richiesta minima e stampa i campi che un servizio restituisce davvero, senza creare esecuzioni.
- `strumenti/verifica_cache.py <id dell'esecuzione> [--log <log di llama-server>]` mostra, chiamata per chiamata, quanti token del prompt il server ha riletto rispetto al minimo possibile (prefisso comune con la chiamata precedente), le velocità di lettura e di generazione e se il modello ha ragionato. Con `--log` riporta anche i thread con cui è stato avviato llama-server. Serve per le prove pilota dei modelli ibridi (Qwen3.5), che riprendono il prompt dalla cache solo da un checkpoint.

**Limiti pratici dei modelli gratuiti:**

- Le richieste vanno da circa 42.000 token Qwen (Proposal) a circa 190.000 (Construction di P2 con esempi); con il tokenizzatore di Claude da circa 60.000 a circa 292.000.
- Il piano gratuito di Groq ha, per gpt-oss-120b, un limite di 8.000 token al minuto: troppo poco. Il piano Developer costa 0,15 $ e 0,60 $ per milione di token e ha 131.072 token di contesto, quindi alcune richieste di Construction non entrano.
- Con Ollama in locale serve un contesto lungo e molta memoria. La voce `ollama-llama3.1-8b` usa l'API `/v1`, che ignora `num_ctx`: serve `OLLAMA_CONTEXT_LENGTH`, altrimenti Ollama taglia la richiesta senza avvisare. Le voci di Qwen usano il provider `ollama`, che non ha questo problema.

## Struttura

| Percorso | Contenuto |
|---|---|
| `app.py` | server Flask e API |
| `snapcv/cf.py` | conteggio per fase: prompt, controlli anti-leakage, lettura delle risposte, calcolo degli SP, metriche |
| `snapcv/archivio.py` | progetti, documenti, codice, SP dell'esperto |
| `snapcv/modelli.py` | `modelli.json` e chiavi API |
| `snapcv/client/` | un client per provider (`anthropic_api.py`, `openai_api.py`, `ollama_api.py`) |
| `strumenti/prova_tracce.py` | prova dei campi di replicabilità restituiti da un servizio |
| `strumenti/verifica_cache.py` | riuso della cache e velocità misurate in un'esecuzione locale (llama-server o Ollama) |
| `snapcv/catalogo.py`, `documenti.py`, `excel.py`, `manuale.py`, `util.py` | tabelle APM, lettura dei documenti, Excel, manuale, utilità |
| `prompt/cv_conteggio_fasi.txt` | istruzioni e catalogo (quelle delle esecuzioni di Fable) |
| `prompt/risultato_esperto.txt` | blocco del risultato finale dell'esperto, per le varianti `senza-esperto` e `con-esperto` |
| `prompt/stima_esperto_fase.txt` | blocco della stima dell'esperto nella fase, per le varianti `senza-esempi-esperto-fase` e `con-esempi-esperto-fase` |
| `manuale/manuale_ridotto.txt` | estratto dell'APM 2.4 (IFPUG, CC BY-NC-SA 3.0) |
| `static/` | interfaccia (JavaScript senza librerie) |
| `dati/progetti/<id>/` | progetti |
| `dati/cf/<id>/` | esecuzioni |

Prompt e manuale hanno un'impronta salvata in ogni esecuzione: se li modifichi, le esecuzioni esistenti non si possono più riprendere.

## Construction ridotta (05/12/2026)

Per il conteggio con i modelli in locale il codice di Construction è ridotto ai file utili al conteggio SNAP. Questi file sono fuori dal repository (`.gitignore`), quindi non entrano nel prompt di Construction di chi clona:

| Progetto | File | Motivo |
|---|---|---|
| P1-SpeseCasa | `app/static/vendor/chart.umd.js` (205.615 byte) | libreria di terzi (Chart.js), non scritta per il progetto |
| P1-SpeseCasa | `pytest.ini` (88 byte) | configurazione dei test, che l'app già esclude dal prompt |
| P2-PrenotaCampo | `src/main/resources/static/` (`index.html` e `assets/`, 199.601 byte) | frontend compilato da Vite: duplica i sorgenti in `frontend/` |

- Il prompt di Construction scende di circa 70.000 token per P1 e di circa 67.000 per P2 (stima con il tokenizzatore Qwen2.5); gli altri progetti non cambiano.
- Sono fuori dal repository anche le cartelle `node_modules` e `target` e i file `package-lock.json` del codice (dipendenze e risultati della compilazione di P2 e P5). L'app non li legge mai (`CARTELLE_ESCLUSE` e `FILE_ESCLUSI` in `snapcv/documenti.py`), quindi per questi i prompt non cambiano.
- L'app legge il codice dal disco: in una copia di lavoro che ha ancora questi file (quella da cui sono stati tolti dal repository) entrano ancora nel prompt, finché non si spostano fuori da `documenti/codice`.
- Le esecuzioni fatte prima con il codice completo (Fable) restano documentate: i prompt sono salvati nelle celle (`prompt.txt`) e i file sono nel commit `e85935e`. In un clone senza questi file l'app segnala per quelle esecuzioni che il codice di P1 e P2 è cambiato.

## Thread di llama-server (05/12/2026)

llama-server decide quanti thread della CPU usare per leggere il prompt (`-tb`) e per generare la risposta (`-t`); di default usa lo stesso numero per tutte e due. Su una CPU con core veloci e core efficienti (Intel i9-14900K: 8 + 16 core, 32 thread) la generazione, che dipende soprattutto dalla banda della memoria, è spesso più rapida con meno thread, mentre la lettura del prompt guadagna da più thread. La scelta si fa con `llama-bench` (nella stessa cartella di `llama-server`), a server fermo e senza altri programmi pesanti:

```
llama-bench -hf unsloth/Qwen3.5-35B-A3B-GGUF:Q4_K_M -t 8,16,24 -p 0 -n 128 -d 40000 -r 1
llama-bench -hf unsloth/Qwen3.5-35B-A3B-GGUF:Q4_K_M -t 8,16,24 -p 4096 -n 0 -r 1
```

- Il primo comando misura la generazione (`tg128`) con 40.000 token già in contesto, cioè nelle condizioni delle celle; il secondo la lettura (`pp4096`).
- Si avvia poi llama-server con `-t` uguale al valore più veloce in generazione e `-tb` al più veloce in lettura.
- Il numero di thread resta lo stesso per tutta l'esecuzione completa. La riga del comando usato va nella nota della voce di `modelli.json`; `strumenti/verifica_cache.py --log` riporta dal log le impostazioni dei thread dell'ultimo avvio.

Misure del 05/12/2026 sul Lenovo (i9-14900K, 64 GB, solo CPU), llama.cpp b12939, Qwen3.5-35B-A3B Q4_K_M, `llama-bench -r 1`:

| Thread | Generazione `tg128 @ d40000` (token/s) | Lettura `pp4096` (token/s) |
|---|---|---|
| 8 | 5,07 | 146,51 |
| 16 | 6,52 | 105,78 |
| 24 | 7,57 | 122,87 |
| 32 | 7,74 | – |

Scelta: 24 thread sia per la generazione sia per la lettura (`-t 24 -tb 24`), il valore che llama-server usa da solo su questa CPU e quello della prova pilota. 32 thread generano solo il 2% più in fretta (una sola misura); 8 thread leggono il 19% più in fretta, ma la lettura è circa un quarto del tempo totale e il guadagno (1–1,5 ore su circa 38) non giustifica un'impostazione diversa da quella della prova pilota.

## Gemma 4 26B-A4B in locale (13/12/2026)

Secondo modello a pesi aperti, di un fornitore diverso da Qwen (Google, Apache 2.0): MoE da 25,2B con 3,8B attivi, contesto nativo 256K. Voci in `modelli.json`: `llamacpp-gemma-4-26b-a4b-q4km` (senza ragionamento, da confrontare con l'esecuzione completa di Qwen3.5-35B-A3B) e `llamacpp-gemma-4-26b-a4b-q4km-ragionamento`.

Avvio di llama-server sul Lenovo (stessa versione usata per Qwen3.5, b12939, o più recente):

```
llama-server -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q4_K_M --no-mmproj -c 262144 -np 1 --jinja -to 86400 --ctx-checkpoints 32 -t 24 -tb 24 --port 8080 --log-file gemma4.log
```

- File UD-Q4_K_M di unsloth (16,9 GB): unsloth non pubblica un Q4_K_M semplice; è la quantizzazione a 4 bit più vicina a quella di Qwen3.5.
- Campionamento della scheda del modello (temperature 1.0, top_p 0.95, top_k 64) più min_p 0, repeat_penalty 1, presence_penalty 0; ragionamento spento con `chat_template_kwargs.enable_thinking` false. Il blocco di ragionamento vuoto che il modello può scrivere prima della risposta non disturba: la lettura prende l'oggetto JSON.
- Attenzione a finestra scorrevole (1024 token) in gran parte degli strati: come con Qwen3.5 il prompt si riprende dalla cache solo da un checkpoint (`--ctx-checkpoints`); verificarlo con `strumenti/verifica_cache.py`.
- Limite da dichiarare: la scheda riporta 44,1% su MRCR v2 a 8 aghi a 128K; Gemma 4 non è misurato in RULER.

Prova pilota prima dell'esecuzione completa (stesse celle della prova di Qwen3.5 più la cella più lunga): P7 Requirements e Construction, varianti senza e con, 2 ripetizioni (8 celle), più P2 Construction con-esperto, ripetizione 1 (circa 115K token con il tokenizzatore di Qwen). Controllare: celle completate, nessun ragionamento registrato, riuso della cache tra le ripetizioni, velocità di lettura e generazione, lunghezza delle risposte. Se la prova va bene, l'esecuzione completa ha le stesse scelte di `cf20261205-125718-099a`: 5 progetti da stimare e nello storico, 4 fasi, varianti senza, con, senza-esperto, con-esperto, 10 ripetizioni (800 celle).

Con il seed uguale alla ripetizione, una cella fallita per formato o troncamento fallisce identica a ogni nuovo tentativo (verificato con Qwen3.5 il 13/12/2026): rilanciarla non serve.

## Parametri dati come elenco (05/12/2026)

Nella prima esecuzione completa con Qwen3.5-35B-A3B le celle di P1 in Proposal sono fallite con «Risposta non utilizzabile: 2.1 «elementi_ui»: ['text box', 'button'] non è un numero»: il catalogo descrive `elementi_ui` come i «tipi di elemento impattati (…), ogni tipo contato una volta» e il modello ha scritto l'elenco dei tipi invece del loro numero. Da questa data la lettura delle risposte (`leggi_risposta` in `snapcv/cf.py`) accetta un parametro di conteggio dato come elenco:

- un elenco di nomi vale il numero di nomi distinti (senza distinguere maiuscole e spazi);
- un elenco con un solo numero vale quel numero;
- un elenco vuoto vale null, cioè non documentato (regola minima);
- ogni conversione resta tra le anomalie della cella; gli altri casi (per esempio `[2, 3]`) restano un errore.

Non riguarda `livelli_annidamento`, che è una profondità. Le 362 risposte riuscite di Fable rilette con la nuova lettura danno conteggi identici a quelli salvati. Le risposte non cambiano: cambia solo come l'app le legge, nello stesso modo per tutti i modelli.

## Dati copiati da `snap-conteggi` (21/11/2026)

- **Progetti:** P1-SpeseCasa, P2-PrenotaCampo, P5-GiroPalestre, P6-OpenEMR, P6-Requisiti_1-5_v2 e P7-FMStock. Per ognuno sono stati copiati `progetto.json`, `esperto.json`, i documenti di testo e il codice. Del codice solo i file che entrano nelle richieste: senza `node_modules`, `target` e cartelle simili.
- **Esecuzioni del Conteggio per fase**, complete, con tutti i tentativi:
  - «Fable_x10_v1» (`cf20261114-160351-f761`);
  - «Fable_x10_v1_3.1» (`cf20261115-152513-8b46`), quella da riprendere: 38 celle di Construction.
- **Prompt** `cv_conteggio_fasi.txt` e **manuale ridotto**, identici all'originale.

Verifiche fatte:

- tutti i 4.246 file copiati hanno lo stesso sha1 dell'originale;
- l'applicazione ricompone in modo identico le richieste già inviate. Unica differenza: la 3.1 di P2 negli esempi, corretta il 15/11 dopo le chiamate, come già registrato;
- risultati uguali a quelli dell'app originale;
- nessun «dato cambiato» per «Fable_x10_v1_3.1».

L'esecuzione originale «Fable_x10_v1» segnala, come prima, che sono cambiati gli SP dell'esperto di P2.

Non sono stati copiati le altre sezioni (conteggi per prompt, classificazione, CV sulle stime, prove, chat), note, interventi e anticipazione. Restano in `snap-conteggi`, che non è stato modificato.

## Git

Repository: https://github.com/dpartigianoni-code/snap-cross-validation

- `.env` (chiavi API) e `.venv` sono esclusi in `.gitignore`, come le copie di lavoro (`_copia_*/`) e i pacchetti di trasferimento (`_trasferimento*.tgz`).
- `.gitattributes` (`* -text`) disattiva la conversione dei fine riga: i file nel repository sono byte per byte quelli del PC, quindi valgono le stesse impronte md5. L'applicazione normalizza comunque i fine riga quando legge prompt, documenti e codice.
- `dati/` occupa circa 220 MB, quasi tutti nelle due esecuzioni. Puoi versionarla per conservare i risultati della tesi, oppure aggiungerla a `.gitignore` e tenerne una copia a parte.

## Recupero delle risposte non leggibili (29/12/2026)
Alcune risposte, soprattutto di Gemma 4, hanno il contenuto completo ma non si leggono: la chiave `"codice"` di una sotto-categoria scritta male (`"codcode"`, `"codico"`, `"codिको"`…) o parentesi sbagliate. `snapcv/recupero.py` le recupera solo nelle esecuzioni con Gemma e solo quando la lettura normale fallisce, con regole fisse (dettaglio nel file); gli altri modelli si leggono come prima: la chiave si corregge solo se inizia con «cod», apre la sotto-categoria, ha come valore un codice del catalogo e quel codice manca dalla risposta; altre chiavi come `"codiceLetto"` restano come sono. Nessuna sotto-categoria viene aggiunta: una sotto-categoria mancante o ripetuta e una risposta troncata restano errori.
- Nelle nuove celle con Gemma il recupero è automatico.
- Per le risposte già salvate: pulsante «Rielabora le risposte salvate» nella scheda Esecuzione (solo esecuzioni con Gemma), oppure `.venv\Scripts\python strumenti\rielabora_risposte.py --prova --tutte` (resoconto) e senza `--prova` per registrare. Il modello non viene richiamato; per ogni cella conta il primo tentativo leggibile; i tentativi restano salvati.
- Le correzioni sono in `esecuzione.json` («risposta_recuperata») e nel foglio «Risposte recuperate» dell'Excel.
