/* SNAP cross-validation – interfaccia. JavaScript senza librerie: stato, render e chiamate all'API locale.
   Sezioni: Progetti (documentazione per fase e SP dell'esperto), Conteggio per fase, Modelli. */
"use strict";

const S = {
  info: null,        // fasi, documenti per fase, sotto-categorie, tipi di sviluppo, manuale, prompt
  progetti: [],
  modelli: [],       // voci di modelli.json con lo stato della chiave
  chiavi: {},        // stato delle chiavi API, per nome della variabile
  vista: "home",     // home | progetto | cf | modelli
  pid: null,
  p: null,           // dati del progetto aperto: progetto, codice, esperto, esecuzioni
  // conteggio per fase: esecuzioni, verifica dei progetti, esecuzione aperta (dati dal server), scheda, anteprima di
  // una cella, cella scelta per l'anteprima, fase e misura mostrate nei risultati, scelte della nuova esecuzione
  cf: { elenco: [], verifica: null, id: null, dati: null, scheda: "esecuzione", anteprima: null, scelta: null, faseRisultati: null,
        misura: "documentati",
        nuova: { progetti: [], esempi: [], toccata: false, ripetizioni: 10, fasi: ["Proposal", "Requirements", "Design", "Construction"], modello: "", nome: "",
                 storico: ["senza", "con"], esperto: ["senza", "con"], istruzioni: "" } },
};

const ESTENSIONI_CODICE = new Set(".java .kt .scala .py .js .jsx .ts .tsx .cs .vb .c .h .cpp .hpp .go .rb .php .swift .rs .cbl .cob .sql .html .htm .css .scss .vue .xml .json .yaml .yml .properties .toml .ini .cfg .gradle .sh .bat .ps1".split(" "));
const CARTELLE_ESCLUSE = new Set(".git .svn .idea .vscode node_modules target build dist out bin obj __pycache__ .venv venv .gradle .mvn coverage".split(" "));
const DOCUMENTO_DELLA_FASE = { Proposal: "proposta", Requirements: "requisiti", Design: "design", Construction: "codice" };

/* --- utilità ------------------------------------------------------------------------------- */
const $ = (sel, radice = document) => radice.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nf = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 3 });
const num = (x) => (typeof x === "number" ? nf.format(x) : "—");
const intero = new Intl.NumberFormat("it-IT");
const usd = (x) => (typeof x === "number" ? new Intl.NumberFormat("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 3 }).format(x) + " $" : "—");
const nf1 = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1, signDisplay: "exceptZero" });
const pct = (x) => (typeof x === "number" ? `${nf1.format(Math.round(x * 1000) / 10).replace(/^\+/, "")}%` : "—");
const pctSegno = (x) => (typeof x === "number" ? `${nf1.format(Math.round(x * 1000) / 10)}%` : "—");
const percentuale = (x) => (typeof x === "number" ? `${Math.round(x * 100)}%` : "—");
const CATEGORIE = { 1: "Data Operations", 2: "Interface Design", 3: "Technical Environment", 4: "Architecture" };
const STATI_CELLA_CL = { completata: "completata", errore: "non riuscita", bloccata: "tentativi esauriti", da_eseguire: "da eseguire", in_coda: "in coda", preparazione: "preparazione", invio: "invio", ragionamento: "il modello ragiona", scrittura: "scrittura", elaborazione: "lettura della risposta" };
const ATTIVI_CV = new Set(["in_coda", "preparazione", "invio", "ragionamento", "scrittura", "elaborazione"]);
const voceControllo = (ok, testo, forse = false) => `<li class="${ok ? "si" : forse ? "forse" : "no"}"><span class="segno">${ok ? "✓" : forse ? "!" : "✗"}</span><span>${testo}</span></li>`;
const nomeTipo = (t) => (t ? S.info?.tipi_sviluppo?.[t] || t : "Tipo non indicato");
const etichettaSvil = (t) => (t ? `<span class="etichetta svil svil-${t.toLowerCase()}" title="${esc(nomeTipo(t))}">${esc(t)}</span>` : "");
const nomeDoc = (t) => S.info?.nomi_documenti?.[t] || t;
const nomeModello = (id, riserva) => S.modelli.find((m) => m.id === id)?.nome || riserva || id;
function infoModello(m) {
  if (!m) return "Nessun modello in modelli.json.";
  const parti = [`${m.provider}, ${m.modello}`];
  if (m.effort) parti.push(`effort ${m.effort}`);
  if (m.contesto_token) parti.push(`contesto ${intero.format(m.contesto_token)} token`);
  parti.push(m.gratuito ? "gratuito" : `input ${m.prezzi.input} $, output ${m.prezzi.output} $ per milione di token`);
  return `${esc(parti.join(" · "))}.${m.chiave_presente ? "" : ` <strong class="cv-manca">Manca la chiave ${esc(m.chiave_env)}.</strong>`}`;
}
function data(s) {
  if (!s) return "—";
  const [g, o] = s.split(" ");
  const [a, m, d] = g.split("-");
  return `${d}/${m}/${a} ${o ? o.slice(0, 5) : ""}`.trim();
}
function durata(sec) {
  sec = Math.max(0, Math.round(sec || 0));
  const m = Math.floor(sec / 60), s = sec % 60;
  return m ? `${m} min ${String(s).padStart(2, "0")} s` : `${s} s`;
}

async function api(metodo, url, corpo, opzioni = {}) {
  const init = { method: metodo, headers: {} };
  if (corpo instanceof FormData) init.body = corpo;
  else if (corpo !== undefined) { init.body = JSON.stringify(corpo); init.headers["Content-Type"] = "application/json"; }
  let r;
  try { r = await fetch(url, init); }
  catch { throw Object.assign(new Error("L'applicazione non risponde: controlla che sia ancora in esecuzione."), { dati: {} }); }
  if (opzioni.testo) {
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).errore || `Errore ${r.status}`);
    return r.text();
  }
  const dati = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(dati.errore || `Errore ${r.status}`), { dati, stato: r.status });
  if (metodo === "POST" && r.status === 202) setTimeout(aggiornaSubito, 0); // è partito un lavoro: aggiornamento ravvicinato
  return dati;
}

function avviso(testo, tipo = "") {
  const el = document.createElement("div");
  el.className = `avviso ${tipo}`;
  el.textContent = testo;
  const contenitore = $("#avvisi");
  contenitore.append(el);
  while (contenitore.children.length > 3) contenitore.firstElementChild.remove();
  setTimeout(() => el.remove(), tipo === "errore" ? 9000 : 4000);
}
const errore = (e) => avviso(e.message || String(e), "errore");

function scarica(url, nome) {
  const a = document.createElement("a");
  a.href = url; if (nome) a.download = nome;
  document.body.append(a); a.click(); a.remove();
}

function apriFinestra(html, { larga = false } = {}) {
  const d = $("#finestra");
  d.onclick = null; d.oncancel = null;
  d.className = "finestra" + (larga ? " larga" : "");
  d.innerHTML = html;
  if (!d.open) d.showModal();
  const primo = d.querySelector("[autofocus]") || d.querySelector("input, textarea, select, button");
  primo?.focus();
  return d;
}
function chiudiFinestra() { const d = $("#finestra"); if (d.open) d.close(); d.innerHTML = ""; }

function conferma({ titolo, testo, azioni }) {
  return new Promise((risolvi) => {
    const pulsanti = azioni.map((a, i) => `<button type="button" class="pulsante ${a.stile || ""}" data-scelta="${i}">${esc(a.etichetta)}</button>`).join("");
    const d = apriFinestra(`<div class="corpo"><h2>${esc(titolo)}</h2><div>${testo}</div><div class="piede">${pulsanti}</div></div>`);
    d.onclick = (ev) => {
      const b = ev.target.closest("[data-scelta]");
      if (!b) return;
      d.onclick = null; chiudiFinestra(); risolvi(azioni[+b.dataset.scelta].valore);
    };
    d.oncancel = () => { d.onclick = null; risolvi(null); };
  });
}

function scegliFile({ accept = "", cartella = false } = {}) {
  return new Promise((risolvi) => {
    const input = document.createElement("input");
    input.type = "file"; input.accept = accept;
    if (cartella) { input.webkitdirectory = true; input.multiple = true; }
    input.onchange = () => risolvi([...input.files]);
    input.click();
  });
}

function codiceAmmesso(percorso) {
  const parti = percorso.split("/").filter(Boolean);
  const nome = parti[parti.length - 1] || "";
  if (parti.slice(0, -1).some((p) => CARTELLE_ESCLUSE.has(p))) return false;
  const i = nome.lastIndexOf(".");
  return i >= 0 && ESTENSIONI_CODICE.has(nome.slice(i).toLowerCase());
}

async function conAttesa(pulsante, testo, fn) {
  const prima = pulsante?.innerHTML;
  if (pulsante) { pulsante.disabled = true; pulsante.innerHTML = `<span class="rotella"></span> ${testo}`; }
  try { return await fn(); }
  finally { if (pulsante && document.body.contains(pulsante)) { pulsante.disabled = false; pulsante.innerHTML = prima; } }
}

/* --- caricamento dati e barra laterale ------------------------------------------------------ */
async function caricaProgetti() { S.progetti = await api("GET", "/api/progetti"); renderBarra(); }
async function caricaModelli() { const r = await api("GET", "/api/modelli"); S.modelli = r.modelli; S.chiavi = r.chiavi; renderBarra(); return r; }
async function caricaProgetto() { if (S.pid) S.p = await api("GET", `/api/progetti/${S.pid}`); }

async function apriProgetto(pid) {
  S.vista = "progetto"; S.pid = pid; S.p = null;
  try { await caricaProgetto(); } catch (e) { errore(e); S.vista = "home"; S.pid = null; }
  render();
}
async function apriModelli() {
  S.vista = "modelli";
  try { await caricaModelli(); } catch (e) { errore(e); }
  render();
}

function renderBarra() {
  const ul = $("#elenco-progetti");
  if (!S.progetti.length) ul.innerHTML = `<li class="barra-vuota">Nessun progetto.</li>`;
  else {
    ul.innerHTML = S.progetti.map((p) => {
      const tacche = (S.info?.fasi || []).map((f) => `<span class="${p.documenti[DOCUMENTO_DELLA_FASE[f]] ? "fatta" : ""}" title="${esc(f)}: ${p.documenti[DOCUMENTO_DELLA_FASE[f]] ? `${nomeDoc(DOCUMENTO_DELLA_FASE[f])} caricato` : `manca ${nomeDoc(DOCUMENTO_DELLA_FASE[f]).toLowerCase()}`}"></span>`).join("");
      return `<li><button data-azione="apri-progetto" data-pid="${esc(p.id)}" aria-current="${S.vista === "progetto" && S.pid === p.id}">
        <span class="nome">${esc(p.nome)}${p.tipo_sviluppo ? ` ${etichettaSvil(p.tipo_sviluppo)}` : ""}</span><span class="tacche" aria-hidden="true">${tacche}</span></button></li>`;
    }).join("");
  }
  $(".link-cf").setAttribute("aria-current", S.vista === "cf");
  $(".link-modelli").setAttribute("aria-current", S.vista === "modelli");
  const mancanti = S.modelli.filter((m) => !m.chiave_presente).length;
  const st = $("#stato-chiave");
  st.className = `stato-chiave ${S.modelli.length && mancanti < S.modelli.length ? "presente" : "assente"}`;
  st.textContent = S.modelli.length ? `${S.modelli.length - mancanti} di ${S.modelli.length} modelli pronti` : "";
}

function render() {
  renderBarra();
  const m = $("#principale");
  if (S.vista === "progetto" && S.p) m.innerHTML = vistaProgetto();
  else if (S.vista === "cf") m.innerHTML = vistaCf();
  else if (S.vista === "modelli") m.innerHTML = vistaModelli();
  else m.innerHTML = vistaHome();
}

/* --- home ---------------------------------------------------------------------------------- */
function vistaHome() {
  const I = S.info;
  const problemi = [];
  if (!I.manuale.presente) problemi.push(`Manca il manuale ridotto (${esc(I.manuale.file)} nella cartella manuale).`);
  if (!I.prompt.ok) problemi.push(`Prompt ${esc(I.prompt.file)}: ${esc(I.prompt.errore)}`);
  return `<div class="intestazione"><div><span class="etichetta-sezione">SNAP cross-validation</span><h1>Conteggio per fase con più modelli</h1>
      <div class="sotto">In ogni fase, leggendo solo i documenti disponibili in quella fase, quanti SNAP Point per sotto-categoria l'esperto conterà nel software finale? Ogni progetto, a turno, è quello da contare; gli altri fanno da esempio.</div></div></div>
    ${problemi.map((p) => `<div class="messaggio errore"><p>${p}</p></div>`).join("")}
    <section class="pannello"><h2>Come si usa</h2>
      <ol class="elenco-semplice">
        <li><strong>Progetti</strong>: per ogni progetto carica la documentazione delle fasi (proposta, requisiti, design, codice), confine, processi elementari e partizioni, e gli SP dell'esperto per sotto-categoria. Quelli in Construction sono il riferimento della cross-validation. <button class="link" data-azione="nuovo-progetto">Nuovo progetto</button></li>
        <li><strong>Modelli</strong>: scegli i modelli in <code>modelli.json</code> e inserisci le chiavi API. <button class="link" data-azione="modelli">Apri Modelli</button></li>
        <li><strong>Conteggio per fase</strong>: crea un'esecuzione con i progetti, le fasi, il modello e le ripetizioni, controlla l'anteprima, avviala e leggi i risultati. <button class="link" data-azione="cf">Apri il Conteggio per fase</button></li>
      </ol></section>
    <section class="pannello"><h2>Progetti</h2>${tabellaProgetti()}</section>`;
}

function tabellaProgetti() {
  if (!S.progetti.length) return `<p class="tenue">Nessun progetto: creane uno con «Nuovo progetto».</p>`;
  const righe = S.progetti.map((p) => `<tr><td><button class="link" data-azione="apri-progetto" data-pid="${esc(p.id)}">${esc(p.nome)}</button>${p.tipo_sviluppo ? ` ${etichettaSvil(p.tipo_sviluppo)}` : ""}</td>
      ${["proposta", "requisiti", "design", "codice"].map((t) => `<td class="num">${p.documenti[t] ? "✓" : `<span class="cv-manca">manca</span>`}</td>`).join("")}
      ${S.info.fasi.map((f) => `<td class="num">${typeof p.esperto[f] === "number" ? num(p.esperto[f]) : `<span class="tenue">—</span>`}</td>`).join("")}</tr>`).join("");
  return `<div class="tabella-scorre"><table><thead><tr><th>Progetto</th><th class="num">Proposta</th><th class="num">Requisiti</th><th class="num">Design</th><th class="num">Codice</th>
      ${S.info.fasi.map((f) => `<th class="num">Esperto ${esc(f)}</th>`).join("")}</tr></thead><tbody>${righe}</tbody></table></div>`;
}

/* --- progetto ------------------------------------------------------------------------------ */
function vistaProgetto() {
  const D = S.p, p = D.progetto;
  const usate = D.esecuzioni.filter((e) => e.rimaste > 0);
  const avviso = D.esecuzioni.length
    ? `<div class="messaggio ${usate.length ? "attenzione" : ""}"><p>Il progetto è usato da ${D.esecuzioni.map((e) => `<button class="link" data-azione="cf-apri" data-cid="${esc(e.id)}">${esc(e.nome)}</button> (${esc(e.ruolo)}${e.rimaste ? `, ${intero.format(e.rimaste)} celle da eseguire` : ""})`).join(", ")}.
        ${usate.length ? " Se cambi documenti, confine, processi, partizioni o SP dell'esperto, le celle rimaste di quelle esecuzioni non si potranno più eseguire: per un progetto diverso, duplicalo." : " Le esecuzioni sono complete: le modifiche non cambiano i loro risultati."}</p></div>` : "";
  return `<div class="intestazione"><div><span class="etichetta-sezione">Progetto</span><h1>${esc(p.nome)}</h1>
      <div class="sotto">Creato il ${data(p.creato)} · modificato il ${data(p.modificato)}</div></div>
      <div class="intestazione-azioni">
        <button class="pulsante secondario piccolo" data-azione="rinomina-progetto">Rinomina</button>
        <button class="pulsante secondario piccolo" data-azione="duplica-progetto">Duplica</button>
        <button class="pulsante pericolo piccolo" data-azione="elimina-progetto" ${D.esecuzioni.length ? `disabled title="È usato da un'esecuzione"` : ""}>Elimina</button></div></div>
    ${avviso}
    ${pannelloDatiProgetto(p)}
    ${pannelloFasi(D)}
    ${pannelloEsperto(D)}`;
}

function pannelloDatiProgetto(p) {
  const voci = [["SVIL", "Nuovo sviluppo (SVIL)"], ["MEV", "Modifica evolutiva (MEV)"], ["", "Non indicato"]];
  const nProcessi = p.processi.split("\n").filter((r) => r.trim()).length;
  return `<section class="pannello">
      <div class="pannello-testa"><h2>Dati del progetto</h2><span class="salvato" id="salvato"></span></div>
      <p class="descrizione">Entrano nelle richieste di tutte le fasi. Si salvano da soli mentre scrivi.</p>
      <fieldset class="tipo-sviluppo"><legend>Tipo di sviluppo</legend><div class="scelte">
        ${voci.map(([v, n]) => `<label><input type="radio" name="tipo-sviluppo" value="${v}" data-azione="tipo-sviluppo" ${p.tipo_sviluppo === v ? "checked" : ""}> ${n}</label>`).join("")}</div>
        <span class="aiuto">Serve solo a leggere i risultati per gruppo: non entra nelle richieste al modello.</span></fieldset>
      <fieldset class="tipo-sviluppo"><legend>Conteggio per fase</legend>
        <label class="spunta"><input type="checkbox" data-azione="escludi-cf" ${p.escluso_cf ? "checked" : ""}> Escludi dalla scelta dei progetti</label>
        <span class="aiuto">Per esempio una versione precedente di un altro progetto. Il progetto non compare tra quelli da stimare e dello storico delle nuove esecuzioni; le esecuzioni esistenti non cambiano.</span></fieldset>
      <div class="griglia-2">
        <label class="campo">Confine
          <span class="aiuto">Che cosa sta dentro l'applicazione e che cosa fuori, coerente con il conteggio FPA.</span>
          <textarea class="alto" data-salva="confine" placeholder="Dentro: l'applicazione web… Fuori: gli utenti, che la usano dal browser.">${esc(p.confine)}</textarea></label>
        <label class="campo">Processi elementari <span class="aiuto" id="n-processi">${nProcessi ? `${nProcessi} processi, uno per riga` : "Quelli individuati dall'esperto per la parte funzionale, uno per riga."}</span>
          <textarea class="alto" data-salva="processi" placeholder="PE-001 Inserimento spesa&#10;PE-002 Registrazione rimborso">${esc(p.processi)}</textarea></label>
      </div></section>`;
}

function pannelloFasi(D) {
  const p = D.progetto, fasi = S.info.fasi;
  const schede = fasi.map((f) => {
    const tipo = DOCUMENTO_DELLA_FASE[f], d = p.documenti[tipo];
    const precedenti = S.info.documenti_fase[f].filter((t) => t !== tipo).map(nomeDoc);
    let stato, azioni;
    if (tipo === "codice") {
      const cod = D.codice;
      stato = d ? `${intero.format(cod.inclusi.length)} file nella richiesta${cod.esclusi.length ? `, ${cod.esclusi.length} ${cod.esclusi.length === 1 ? "escluso" : "esclusi"}` : ""}; caricato il ${data(d.caricato)} da «${esc(d.nome_originale)}»
          <div><label class="spunta"><input type="checkbox" data-azione="includi-test" ${p.includi_test ? "checked" : ""}> Includi i file di test</label></div>` : "Non caricato";
      azioni = `${d ? `<button class="pulsante secondario piccolo" data-azione="vedi-codice">Vedi i file</button>` : ""}
        <button class="pulsante ${d ? "secondario " : ""}piccolo" data-azione="carica-cartella">${d ? "Sostituisci cartella" : "Scegli la cartella"}</button>
        <button class="pulsante secondario piccolo" data-azione="carica-zip">Carica .zip</button>
        ${d ? `<button class="pulsante pericolo piccolo" data-azione="rimuovi-documento" data-tipo="codice">Rimuovi</button>` : ""}`;
    } else {
      stato = d ? `${esc(d.nome_originale)}, ${intero.format(d.caratteri)} caratteri, caricato il ${data(d.caricato)}` : "Non caricato";
      azioni = d
        ? `<button class="pulsante secondario piccolo" data-azione="vedi-documento" data-tipo="${tipo}">Vedi</button>
           <button class="pulsante secondario piccolo" data-azione="carica-documento" data-tipo="${tipo}">Sostituisci</button>
           <button class="pulsante secondario piccolo" data-azione="incolla-documento" data-tipo="${tipo}">Incolla testo</button>
           <button class="pulsante pericolo piccolo" data-azione="rimuovi-documento" data-tipo="${tipo}">Rimuovi</button>`
        : `<button class="pulsante piccolo" data-azione="carica-documento" data-tipo="${tipo}">Carica file</button>
           <button class="pulsante secondario piccolo" data-azione="incolla-documento" data-tipo="${tipo}">Incolla testo</button>`;
    }
    return `<div class="pannello fase-progetto">
        <h3>${esc(f)}</h3>
        <div class="documento"><div><div class="titolo">${nomeDoc(tipo)}</div><div class="usato">${precedenti.length ? `La fase usa anche: ${esc(precedenti.join(", "))}` : "Primo documento"}</div></div>
          <div class="stato ${d ? "" : "mancante"}">${stato}</div><div class="azioni">${azioni}</div></div>
        <label class="campo">Partizioni nella fase ${esc(f)}
          <textarea data-salva-partizioni="${esc(f)}" placeholder="«non ancora definite», «nessuna» oppure l'elenco: server: …; client: …">${esc(p.partizioni[f] || "")}</textarea></label>
      </div>`;
  }).join("");
  return `<section class="pannello"><h2>Documentazione per fase</h2>
      <p class="descrizione">Ogni fase porta i documenti delle fasi precedenti più il proprio. Formati: .md, .txt, .docx, .pdf, .html; per il codice una cartella o un .zip (cartelle di build, dipendenze e, se non scegli diversamente, file di test esclusi). Il codice entra solo nel conteggio del progetto stesso in Construction, mai negli esempi.</p>
      <div class="fasi-progetto">${schede}</div></section>`;
}

function pannelloEsperto(D) {
  const fasi = S.info.fasi, E = D.esperto || {};
  let corpo = "", cat = null;
  for (const [codice, nome] of S.info.sottocategorie) {
    const c = codice.split(".")[0];
    if (c !== cat) { cat = c; corpo += `<tr class="categoria"><td colspan="${fasi.length + 1}"><span>${c} ${CATEGORIE[c]}</span></td></tr>`; }
    corpo += `<tr><td>${codice} ${esc(nome)}</td>${fasi.map((f) => {
      const v = E[f]?.sottocategorie?.[codice];
      return `<td class="num"><input class="cella-numero" inputmode="decimal" data-esperto="${f}" data-codice="${codice}" value="${v ?? ""}" aria-label="${f}, ${codice}"></td>`;
    }).join("")}</tr>`;
  }
  corpo += `<tr class="totale"><td>Totale</td>${fasi.map((f) => `<td class="num" data-cella-totale="${f}">${num(E[f]?.totale_effettivo ?? null)}</td>`).join("")}</tr>`;
  const note = fasi.map((f) => `<label class="campo">Note e fonte, ${f}<textarea data-esperto-note="${f}" placeholder="Per esempio: chi ha fatto il conteggio e dove si trova">${esc(E[f]?.note || "")}</textarea></label>`).join("");
  return `<section class="pannello">
      <div class="pannello-testa"><h2>SP dell'esperto</h2><span class="salvato" id="salvato-esperto"></span></div>
      <p class="descrizione">Per fase e sotto-categoria, si salvano da soli. <strong>Construction</strong> è il software finale: è il riferimento della cross-validation e serve per contare il progetto e per usarlo come esempio. Le altre fasi servono per il confronto con l'esperto della stessa fase. Lascia vuote le sotto-categorie a 0.</p>
      <div class="tabella-scorre"><table class="esperto"><thead><tr><th>Sotto-categoria</th>${fasi.map((f) => `<th class="num">${f}</th>`).join("")}</tr></thead><tbody>${corpo}</tbody></table></div>
    </section>
    <section class="pannello"><h2>Note dell'esperto</h2><p class="descrizione">Le note non entrano mai nelle richieste al modello.</p><div class="griglia-2">${note}</div></section>`;
}

/* --- modelli ------------------------------------------------------------------------------- */
function vistaModelli() {
  const righe = S.modelli.map((m) => `<tr><td><strong>${esc(m.nome)}</strong><span class="di-cui">id ${esc(m.id)}</span></td>
      <td>${esc(m.provider)}<span class="di-cui">${esc(m.modello)}</span><span class="di-cui">${esc(m.endpoint)}</span></td>
      <td><code>${esc(JSON.stringify(m.parametri))}</code>${m.contesto_token ? `<span class="di-cui">contesto ${intero.format(m.contesto_token)} token</span>` : ""}</td>
      <td class="num">${m.gratuito ? "gratuito" : `${m.prezzi.input} / ${m.prezzi.output}`}<span class="di-cui">cache ${m.prezzi.cache_scrittura} / ${m.prezzi.cache_lettura}</span></td>
      <td>${m.chiave_env ? (m.chiave_presente ? `✓ ${esc(m.chiave_env)}` : `<span class="cv-manca">manca ${esc(m.chiave_env)}</span>`) : `<span class="tenue">non serve</span>`}</td>
      <td><button class="pulsante secondario piccolo" data-azione="verifica-modello" data-mid="${esc(m.id)}">Verifica</button></td></tr>
      ${m.note ? `<tr class="secondaria"><td colspan="6" class="tenue piccolo-testo">${esc(m.note)}</td></tr>` : ""}`).join("");
  const chiavi = Object.entries(S.chiavi).map(([nome, k]) => `<div class="riga-campi">
      <label class="campo">${esc(nome)}<input type="password" autocomplete="off" data-chiave="${esc(nome)}" placeholder="${k.presente ? `${esc(k.mascherata)} (${esc(k.fonte)})` : "incolla la chiave"}"></label>
      <button class="pulsante piccolo" data-azione="salva-chiave" data-nome="${esc(nome)}">Salva</button>
      ${k.fonte === "file .env" ? `<button class="pulsante secondario piccolo" data-azione="togli-chiave" data-nome="${esc(nome)}">Togli</button>` : ""}</div>`).join("");
  return `<div class="intestazione"><div><span class="etichetta-sezione">Configurazione</span><h1>Modelli</h1>
      <div class="sotto">I modelli sono nel file <code>modelli.json</code>, nella cartella dell'applicazione: una voce per modello con provider, identificativo, endpoint e parametri. Dopo una modifica al file, ricarica la pagina.</div></div>
      <div class="intestazione-azioni"><button class="pulsante secondario piccolo" data-azione="modelli">Ricarica</button></div></div>
    <section class="pannello"><h2>Modelli disponibili</h2>
      <div class="tabella-scorre"><table class="tabella-modelli"><thead><tr><th>Modello</th><th>Provider, nome ed endpoint</th><th>Parametri</th><th class="num">USD per milione<span class="di-cui">input / output</span></th><th>Chiave</th><th></th></tr></thead><tbody>${righe}</tbody></table></div>
      <p class="tenue piccolo-testo">Provider supportati: <strong>anthropic</strong> (API di Claude, con la cache dei blocchi), <strong>openai</strong> (qualsiasi servizio compatibile con le Chat Completions di OpenAI: Groq, OpenRouter, llama.cpp in locale, vLLM, LM Studio…) e <strong>ollama</strong> (API nativa di Ollama in locale: il contesto <code>num_ctx</code> va in ogni richiesta e una richiesta troppo lunga viene rifiutata, non tagliata). Per un modello nuovo di questi provider basta una voce nuova; per un provider diverso serve un client nuovo in <code>snapcv/client</code>. «Verifica» manda una richiesta minima: con i modelli a pagamento costa pochi token; con Ollama carica il modello con il contesto della voce.</p></section>
    <section class="pannello"><h2>Chiavi API</h2>
      <p class="descrizione">Si salvano nel file <code>.env</code> della cartella dell'applicazione, che non va messo su git (è già in <code>.gitignore</code>). In alternativa, imposta le variabili d'ambiente con lo stesso nome.</p>
      ${chiavi || `<p class="tenue">Nessun modello richiede una chiave.</p>`}</section>`;
}

/* --- conteggio per fase ------------------------------------------------------------------- */
const FASI_CF = ["Proposal", "Requirements", "Design", "Construction"];
const DOCUMENTI_FASE_CF = { Proposal: ["proposta"], Requirements: ["proposta", "requisiti"], Design: ["proposta", "requisiti", "design"], Construction: ["proposta", "requisiti", "design", "codice"] };
const NOMI_DOC_CF = { proposta: "Proposta", requisiti: "Requisiti", design: "Design", codice: "Codice" };
const FASE_ESEMPI_CF = { Proposal: "Proposal", Requirements: "Requirements", Design: "Design", Construction: "Design" };
const VARIANTI_CF = ["senza", "con", "senza-esperto", "con-esperto", "senza-esempi-esperto-fase", "con-esempi-esperto-fase"];
const NOMI_BREVI_CF = { esperto: "Esperto della fase", base: "Regola base", senza: "Senza esempi", con: "Con esempi",
  "senza-esperto": "Senza esempi + finale esperto", "con-esperto": "Con esempi + finale esperto",
  "senza-esempi-esperto-fase": "Senza esempi + esperto nella fase", "con-esempi-esperto-fase": "Con esempi + esperto nella fase" };
const MODELLO_CF = new Set(VARIANTI_CF);
const SERIE_CF = { senza: 1, con: 2, base: 3, esperto: 4, "senza-esperto": 5, "con-esperto": 6,
  "senza-esempi-esperto-fase": 7, "con-esempi-esperto-fase": 8 };   // colori del grafico
const conEsempiCf = (v) => v === "con" || v === "con-esperto" || v === "con-esempi-esperto-fase";
const conEspertoCf = (v) => v === "senza-esperto" || v === "con-esperto";          // SP finali dell'esperto
const conEspertoFaseCf = (v) => v.endsWith("-esperto-fase");                        // SP dell'esperto nella fase
const datoEspertoCf = (v) => (conEspertoCf(v) ? "con" : conEspertoFaseCf(v) ? "fase" : "senza");
const nomeProgettoCf = (pid) => S.cf.dati?.config.nomi[pid] || pid;
const spCf = (x) => (typeof x === "number" ? new Intl.NumberFormat("it-IT", { maximumFractionDigits: 2 }).format(Math.round(x * 100) / 100) : "—");
const minimo1 = (valori) => { // il valore più basso, se uno solo
  const v = valori.filter((x) => typeof x === "number");
  if (v.length < 2) return null;
  const min = Math.min(...v);
  return v.filter((x) => x === min).length === 1 ? min : null;
};

async function apriCf() {
  S.vista = "cf"; S.cf.id = null; S.cf.dati = null; S.cf.anteprima = null;
  try { [S.cf.elenco, S.cf.verifica] = await Promise.all([api("GET", "/api/cf"), api("GET", "/api/cf/verifica"), caricaModelli()]); }
  catch (e) { errore(e); }
  const pronti = new Set((S.cf.verifica?.progetti || []).filter((p) => !p.errori.length).map((p) => p.id));
  const N = S.cf.nuova;
  if (!N.toccata) { N.progetti = [...pronti]; N.esempi = [...pronti]; }
  N.progetti = N.progetti.filter((p) => pronti.has(p));
  N.esempi = N.esempi.filter((p) => pronti.has(p));
  if (!N.modello || !S.modelli.some((m) => m.id === N.modello)) N.modello = S.modelli[0]?.id || "";
  const istruzioni = (S.cf.verifica?.istruzioni || []).filter((x) => x.valido).map((x) => x.file);
  if (!istruzioni.includes(N.istruzioni)) N.istruzioni = istruzioni.includes(S.cf.verifica?.istruzioni_predefinite) ? S.cf.verifica.istruzioni_predefinite : istruzioni[0] || "";
  render();
}
async function caricaCf() { S.cf.dati = await api("GET", `/api/cf/${S.cf.id}`); }

async function apriEsecuzioneCf(cid, scheda = "esecuzione") {
  S.vista = "cf"; S.cf.id = cid; S.cf.scheda = scheda; S.cf.anteprima = null; S.cf.scelta = null;
  try { await caricaCf(); } catch (e) { errore(e); S.cf.id = null; return apriCf(); }
  render();
  aggiornaSubito();
}

function vistaCf() { return S.cf.id && S.cf.dati ? vistaEsecuzioneCf() : vistaInizioCf(); }

// Scelte della nuova esecuzione: varianti (storico × finale dell'esperto), documenti richiesti per ruolo, progetti da
// stimare e storico utilizzabili, motivi che impediscono la creazione. Usata dalla vista e dalla creazione.
function sceltaNuovaCf() {
  const V = S.cf.verifica, N = S.cf.nuova, rmax = V?.ripetizioni_max || 20, minEs = V?.min_esempi ?? 1, minPr = V?.min_progetti ?? 1;
  const progetti = V?.progetti || [];
  const varianti = VARIANTI_CF.filter((v) => N.storico.includes(conEsempiCf(v) ? "con" : "senza") && N.esperto.includes(datoEspertoCf(v)));
  const usaEsempi = varianti.some(conEsempiCf), usaEsperto = varianti.some(conEspertoCf), usaEspertoFase = varianti.some(conEspertoFaseCf);
  const senzaStima = (p) => (usaEspertoFase ? N.fasi.filter((f) => f !== "Construction" && !p.esperto_fasi?.[f]) : [])
    .map((f) => `mancano gli SP dell'esperto in ${f}`);
  const docStima = ["proposta", "requisiti", "design", "codice"].filter((t) => N.fasi.some((f) => DOCUMENTI_FASE_CF[f].includes(t)));
  const docStorico = ["proposta", "requisiti", "design"].filter((t) => N.fasi.some((f) => DOCUMENTI_FASE_CF[FASE_ESEMPI_CF[f]].includes(t)));
  const mancanti = (p, docs) => docs.filter((t) => !p.documenti[t]).map((t) => `manca il documento ${NOMI_DOC_CF[t]}`);
  const stato = new Map(progetti.map((p) => [p.id, { stima: [...p.errori, ...mancanti(p, docStima), ...senzaStima(p)], storico: [...p.errori, ...(usaEsempi ? mancanti(p, docStorico) : [])] }]));
  const scelti = N.progetti.filter((pid) => stato.get(pid) && !stato.get(pid).stima.length);
  const storico = progetti.map((p) => p.id).filter((pid) => N.esempi.includes(pid) && !stato.get(pid).storico.length);
  const pochiEsempi = usaEsempi ? scelti.filter((pid) => storico.filter((e) => e !== pid).length < minEs) : [];
  const insieme = new Set([...scelti, ...storico]);
  const doppioni = progetti.filter((p) => insieme.has(p.id) && p.doppioni.some((n) => insieme.has((progetti.find((q) => q.nome === n) || {}).id)));
  const istruzione = (V?.istruzioni || []).find((x) => x.file === N.istruzioni && x.valido);
  const nome = (pid) => (progetti.find((q) => q.id === pid) || {}).nome || pid;
  const motivo = !N.fasi.length ? "Scegli almeno una fase."
    : !varianti.length ? "Scegli almeno una variante: con o senza storico, e quale dato dell'esperto dare al modello."
    : scelti.length < minPr ? `Scegli almeno ${minPr === 1 ? "un progetto" : `${minPr} progetti`} da stimare.`
    : pochiEsempi.length ? `Con lo storico ogni progetto da stimare ha bisogno di almeno ${minEs === 1 ? "un progetto" : `${minEs} progetti`} nello storico diversi da sé (manca per ${pochiEsempi.map(nome).join(", ")}).`
    : doppioni.length ? "Due progetti scelti hanno le stesse stime dell'esperto: sono versioni dello stesso progetto, tienine uno solo."
    : !istruzione ? "Scegli un file di istruzioni valido."
    : usaEsperto && !V?.blocco_esperto?.ok ? `Il blocco del risultato dell'esperto non è valido: ${V?.blocco_esperto?.errore || ""}`
    : usaEspertoFase && !V?.blocco_esperto_fase?.ok ? `Il blocco della stima dell'esperto nella fase non è valido: ${V?.blocco_esperto_fase?.errore || "riavvia l'applicazione"}`
    : !(N.ripetizioni >= 1 && N.ripetizioni <= rmax) ? `Le ripetizioni vanno da 1 a ${rmax}.` : "";
  return { varianti, usaEsempi, usaEsperto, usaEspertoFase, docStima, docStorico, stato, scelti, storico, pochiEsempi, doppioni, istruzione, motivo, pronto: !motivo, rmax };
}

function vistaInizioCf() {
  const V = S.cf.verifica, N = S.cf.nuova, X = sceltaNuovaCf(), rmax = X.rmax;
  const elenco = S.cf.elenco.length ? `<section class="pannello"><h2>Esecuzioni</h2><div class="tabella-scorre"><table>
      <thead><tr><th>Nome</th><th>Creata</th><th>Progetti da stimare</th><th>Fasi</th><th>Impostazione</th><th class="num">Celle completate</th></tr></thead>
      <tbody>${S.cf.elenco.map((e) => `<tr><td><button class="link" data-azione="cf-apri" data-cid="${esc(e.id)}">${esc(e.nome)}</button></td>
        <td>${data(e.creata)}</td><td>${esc(e.progetti.join(", "))}${e.esempi.join("|") !== e.progetti.join("|") ? `<span class="di-cui">storico: ${esc(e.esempi.join(", ") || "nessuno")}</span>` : ""}</td><td>${esc(e.fasi.join(", "))}</td>
        <td class="tenue">${e.ripetizioni} ${e.ripetizioni === 1 ? "ripetizione" : "ripetizioni"}, ${esc(nomeModello(e.modello))}${e.effort ? ` (effort ${esc(e.effort)})` : ""}<span class="di-cui">${esc((e.varianti || ["senza", "con"]).map((v) => NOMI_BREVI_CF[v]).join(" · "))}${e.manuale ? "" : " · senza manuale"}</span></td>
        <td class="num">${intero.format(e.completate)} di ${intero.format(e.celle)}</td></tr>`).join("")}</tbody></table></div></section>` : "";
  const righe = (V?.progetti || []).map((p) => {
    const st = X.stato.get(p.id), okStima = !st.stima.length, okStorico = !st.storico.length;
    const stima = N.progetti.includes(p.id) && okStima, esempio = N.esempi.includes(p.id) && okStorico;
    const senzaEsperto = N.fasi.filter((f) => f !== "Construction" && !p.esperto_fasi?.[f]);
    const avvisi = [...p.avvisi, ...(senzaEsperto.length && N.progetti.includes(p.id) ? [`l'esperto non ha valori per sotto-categoria in ${senzaEsperto.join(", ")}: lì niente confronto con l'esperto della fase`] : [])];
    const problemi = [...new Set([...(N.progetti.includes(p.id) ? st.stima : []), ...(N.esempi.includes(p.id) && X.usaEsempi ? st.storico : []), ...p.errori])];
    const doppione = p.doppioni.length ? `<span class="cv-manca piccolo-testo">Stesse stime dell'esperto di ${esc(p.doppioni.join(", "))}: sceglierne uno solo.</span>` : "";
    const note = !problemi.length ? `<span class="tenue piccolo-testo">${avvisi.length ? esc(avvisi.join("; ")) : stima || esempio ? "pronto" : "non usato"}</span>${doppione ? `<br>${doppione}` : ""}`
      : `<span class="cv-manca piccolo-testo">${esc(problemi.join("; "))}</span>`;
    const richiesti = [...new Set([...(stima ? X.docStima : []), ...(esempio && X.usaEsempi ? X.docStorico : [])])];
    const doc = (t) => (p.documenti[t] ? (t === "codice" ? `${p.file_codice} file${p.includi_test ? "" : `<span class="di-cui">senza test</span>`}` : "✓") : `<span class="${richiesti.includes(t) ? "cv-manca" : "tenue"}">manca</span>`);
    return `<tr class="${okStima || okStorico ? "" : "cv-non-pronto"}"><td><label class="interruttore"><input type="checkbox" data-cf-progetto="${esc(p.id)}" ${stima ? "checked" : ""} ${okStima ? "" : "disabled"}> ${esc(p.nome)}</label>${p.tipo_sviluppo ? ` ${etichettaSvil(p.tipo_sviluppo)}` : ""}</td>
      <td class="num"><input type="checkbox" data-cf-esempio="${esc(p.id)}" ${esempio ? "checked" : ""} ${okStorico ? "" : "disabled"} aria-label="Usa ${esc(p.nome)} nello storico"></td>
      <td class="num">${p.finale && Object.keys(p.finale).length ? spCf(p.totale_finale) : `<span class="cv-manca">—</span>`}</td>
      <td class="num">${doc("proposta")}</td><td class="num">${doc("requisiti")}</td><td class="num">${doc("design")}</td><td class="num">${doc("codice")}</td><td>${note}</td></tr>`;
  }).join("");
  const richieste = X.scelti.length * N.fasi.length * X.varianti.length * N.ripetizioni;
  const istruzioni = (V?.istruzioni || []);
  const scelta = (nome, valore, testo) => `<label><input type="checkbox" data-cf-${nome}="${valore}" ${N[nome].includes(valore) ? "checked" : ""}> ${testo}</label>`;
  return `<div class="intestazione"><div><span class="etichetta-sezione">Cross-validation</span><h1>Conteggio per fase</h1>
      <div class="sotto">In ogni fase, leggendo solo i documenti disponibili in quella fase, quanti SNAP Point per sotto-categoria l'esperto conterà nel software finale? Il modello restituisce elementi e parametri, l'applicazione calcola gli SP con le tabelle dell'APM. Ogni progetto da stimare, a turno, è quello da contare. Concorrenti: l'esperto della stessa fase e la regola base (senza chiamate al modello) e il modello nelle varianti scelte: con o senza lo storico (gli altri progetti, con i documenti della stessa fase e gli SP finali per sotto-categoria) e senza dati dell'esperto del progetto da stimare, con il suo risultato finale oppure con la sua stima nella fase.</div></div></div>
    ${elenco}
    <section class="pannello"><h2>Nuova esecuzione</h2>
      <p class="descrizione">Nella colonna «Da stimare» scegli i progetti da contare: servono gli SP dell'esperto per sotto-categoria in Construction (sono il riferimento) e i documenti delle fasi scelte (Proposal la proposta, Requirements anche i requisiti, Design anche il design, Construction anche il codice). Nella colonna «Storico» scegli i progetti che fanno da esempio e da regola base: possono essere anche progetti che non si stimano; con lo storico servono i loro documenti fino alla fase (in Construction fino al Design, senza codice). Il progetto da contare non è mai nel proprio storico. L'ordine della tabella è l'ordine degli esempi.</p>
      <div class="tabella-scorre"><table class="cv-verifica"><thead><tr><th>Da stimare</th><th class="num">Storico</th><th class="num">SP finali</th><th class="num">Proposta</th><th class="num">Requisiti</th><th class="num">Design</th><th class="num">Codice</th><th>Stato</th></tr></thead>
        <tbody>${righe || `<tr><td colspan="8" class="tenue">Nessun progetto.</td></tr>`}</tbody></table></div>
      ${V?.esclusi?.length ? `<p class="tenue piccolo-testo">Esclusi dalla scelta: ${V.esclusi.map((p) => `<button class="link" data-azione="apri-progetto" data-pid="${esc(p.id)}">${esc(p.nome)}</button>`).join(", ")} (si riattivano dalla pagina del progetto).</p>` : ""}
      <div class="cv-opzioni">
        <label class="campo">Nome dell'esecuzione<input type="text" data-cf-campo="nome" maxlength="80" placeholder="Per esempio: Qwen, 5 progetti, 4 varianti, 10 ripetizioni" value="${esc(N.nome)}"></label>
        <fieldset class="campo"><legend>Fasi da stimare</legend><div class="scelte">
          ${FASI_CF.map((f) => `<label><input type="checkbox" data-cf-fase="${f}" ${N.fasi.includes(f) ? "checked" : ""}> ${f}</label>`).join("")}</div>
          <span class="aiuto">In ogni fase il progetto porta i documenti disponibili in quella fase. In Construction l'esperto è il riferimento: si misura la precisione del conteggio, non la previsione.</span></fieldset>
        <fieldset class="campo"><legend>Storico</legend><div class="scelte">
          ${scelta("storico", "senza", "Senza storico")}${scelta("storico", "con", "Con storico (esempi)")}</div>
          <span class="aiuto">Con storico: per ogni progetto dello storico i documenti della stessa fase e gli SP finali dell'esperto per sotto-categoria.</span></fieldset>
        <fieldset class="campo"><legend>Dato dell'esperto sul progetto da stimare</legend><div class="scelte">
          ${scelta("esperto", "senza", "Senza")}${scelta("esperto", "con", "Con il risultato finale")}${scelta("esperto", "fase", "Con la stima dell'esperto nella fase")}</div>
          <span class="aiuto">Con il risultato finale: il modello riceve anche gli SP finali dell'esperto, per sotto-categoria, del progetto da stimare (blocco <code>&lt;risultato_esperto&gt;</code>, testo in <code>prompt/${esc(V?.blocco_esperto?.file || "risultato_esperto.txt")}</code>)${V?.blocco_esperto && !V.blocco_esperto.ok ? `. <strong class="cv-manca">${esc(V.blocco_esperto.errore)}</strong>` : ""}. Con la stima dell'esperto nella fase: al posto degli SP finali riceve quelli stimati dall'esperto nella fase da stimare (testo in <code>prompt/${esc(V?.blocco_esperto_fase?.file || "stima_esperto_fase.txt")}</code>)${V?.blocco_esperto_fase && !V.blocco_esperto_fase.ok ? `. <strong class="cv-manca">${esc(V.blocco_esperto_fase.errore)}</strong>` : ""}.${X.usaEspertoFase && N.fasi.includes("Construction") ? " <strong>In Construction la stima dell'esperto nella fase coincide con il risultato finale.</strong>" : ""}</span></fieldset>
        <label class="campo">Ripetizioni<input type="number" min="1" max="${rmax}" step="1" data-cf-campo="ripetizioni" value="${N.ripetizioni}" style="max-width:7em">
          <span class="aiuto">Da 1 a ${rmax}. Ogni risposta conta, senza voto di maggioranza.</span></label>
        <label class="campo">Istruzioni<select data-cf-campo="istruzioni">${istruzioni.map((x) => `<option value="${esc(x.file)}" ${x.file === N.istruzioni ? "selected" : ""} ${x.valido ? "" : "disabled"}>${esc(x.file)}${x.valido ? (x.manuale ? " · con il manuale ridotto" : " · senza manuale") : " · non valido"}</option>`).join("")}</select>
          <span class="aiuto">File di <code>prompt/</code> con i marcatori &lt;esempi&gt;, &lt;progetto&gt; e &lt;domanda&gt;. Il manuale ridotto entra nella richiesta solo se le istruzioni hanno il segnaposto <code>{MANUALE_SNAP}</code>. Le esecuzioni di Fable usano <code>${esc(V?.istruzioni_predefinite || "cv_conteggio_fasi.txt")}</code>.</span></label>
        <label class="campo">Modello<select data-cf-campo="modello">${S.modelli.map((m) => `<option value="${esc(m.id)}" ${m.id === N.modello ? "selected" : ""}>${esc(m.nome)}${m.gratuito ? " · gratuito" : ""}${m.chiave_presente ? "" : " · chiave mancante"}</option>`).join("")}</select>
          <span class="aiuto">${infoModello(S.modelli.find((m) => m.id === N.modello))} Provider, modello, endpoint e parametri vengono salvati nell'esecuzione: i modelli si configurano nella pagina <button type="button" class="link" data-azione="modelli">Modelli</button>.</span></label>
      </div>
      <p class="cv-riepilogo">${intero.format(X.scelti.length)} ${X.scelti.length === 1 ? "progetto" : "progetti"} da stimare × ${N.fasi.length} ${N.fasi.length === 1 ? "fase" : "fasi"} × ${X.varianti.length} ${X.varianti.length === 1 ? "variante" : "varianti"} × ${N.ripetizioni} ${N.ripetizioni === 1 ? "ripetizione" : "ripetizioni"} = <b>${intero.format(richieste)} richieste</b> al modello${X.varianti.length ? ` (${esc(X.varianti.map((v) => NOMI_BREVI_CF[v]).join(" · "))})` : ""}, con ${intero.format(X.storico.length)} ${X.storico.length === 1 ? "progetto" : "progetti"} nello storico${X.usaEsempi ? "" : ", usati solo per la regola base"}. Esperto della fase e regola base non usano il modello.</p>
      <button class="pulsante" data-azione="cf-crea" ${X.pronto ? "" : "disabled"}>Crea l'esecuzione</button>
      ${X.motivo ? `<span class="${X.doppioni.length || X.pochiEsempi.length ? "cv-manca" : "tenue"} piccolo-testo">${esc(X.motivo)}</span>` : ""}
    </section>`;
}

function vistaEsecuzioneCf() {
  const D = S.cf.dati, cfg = D.config;
  const schede = [["esecuzione", "Esecuzione"], ["anteprima", "Anteprima della richiesta"], ["risultati", "Risultati"]];
  const avvisi = [];
  if (D.cambiamenti.length) avvisi.push(`<strong>I dati sono cambiati dopo la creazione:</strong> ${esc(D.cambiamenti.join("; "))}. Le celle già fatte restano, ma le altre non si possono eseguire: per risultati confrontabili crea una nuova esecuzione.`);
  const contenuto = S.cf.scheda === "anteprima" ? schedaAnteprimaCf() : S.cf.scheda === "risultati" ? schedaRisultatiCf() : schedaEsecuzioneCf();
  const stessi = cfg.esempi.length === cfg.progetti.length && cfg.esempi.every((p) => cfg.progetti.includes(p));
  const esempi = stessi ? "tutti i progetti come esempi" : cfg.esempi.length ? `storico: ${cfg.esempi.map(nomeProgettoCf).join(", ")}` : "nessuno storico";
  const varianti = (cfg.varianti || ["senza", "con"]).map((v) => NOMI_BREVI_CF[v]).join(", ");
  return `<div class="intestazione"><div><span class="etichetta-sezione">Conteggio per fase</span><h1>${esc(cfg.nome)}</h1>
      <div class="sotto">Creata il ${data(cfg.creata)} · ${esc(cfg.progetti.map(nomeProgettoCf).join(", "))} · ${esc(esempi)} · ${cfg.fasi.length === 1 ? "fase" : "fasi"} ${esc(cfg.fasi.join(", "))} · ${cfg.ripetizioni} ${cfg.ripetizioni === 1 ? "ripetizione" : "ripetizioni"} · ${esc(nomeModello(cfg.modello, cfg.modello_nome))} (${esc(D.modello.provider)}, ${esc(D.modello.modello)}${cfg.effort ? `, effort ${esc(cfg.effort)}` : ""}) · ${cfg.seed === "ripetizione" ? "seed = numero della ripetizione · " : ""}varianti: ${esc(varianti)} · prompt ${esc(cfg.istruzioni)}${cfg.manuale === null ? " senza manuale" : " e manuale ridotto"}</div></div>
      <div class="intestazione-azioni">
        <button class="pulsante secondario piccolo" data-azione="cf">Tutte le esecuzioni</button>
        <button class="pulsante secondario piccolo" data-azione="cf-rinomina">Rinomina</button>
        <button class="pulsante pericolo piccolo" data-azione="cf-elimina" ${D.in_corso ? "disabled" : ""}>Elimina</button></div></div>
    ${avvisi.map((a) => `<div class="messaggio attenzione"><p>${a}</p></div>`).join("")}
    <div class="schede" role="tablist">${schede.map(([k, t]) => `<button role="tab" aria-selected="${S.cf.scheda === k}" data-azione="cf-scheda" data-scheda="${k}">${t}</button>`).join("")}</div>
    <div id="contenuto-cf">${contenuto}</div>`;
}

function casellaCf(c, inizio) {
  const classe = c.stato === "completata" ? "fatta" : ["errore", "bloccata"].includes(c.stato) ? "errore" : ATTIVI_CV.has(c.stato) ? "attiva" : "";
  const testo = c.stato === "completata" ? (c.anomalie ? "✓!" : "✓") : c.stato === "bloccata" ? "✗✗" : c.stato === "errore" ? "✗" : c.stato === "in_coda" ? `${c.posizione || "…"}` : ATTIVI_CV.has(c.stato) ? `<span class="rotella"></span>` : "—";
  const titolo = `${STATI_CELLA_CL[c.stato] || c.stato}${c.totale_documentati !== null && c.totale_documentati !== undefined ? `, ${spCf(c.totale_documentati)} SP documentati` : ""}${c.recuperata ? ", risposta recuperata senza richiamare il modello" : ""}${c.anomalie ? `, ${c.anomalie} ${c.anomalie === 1 ? "anomalia" : "anomalie"} nella risposta` : ""}${c.falliti ? `, ${c.falliti} ${c.falliti === 1 ? "tentativo non riuscito" : "tentativi non riusciti"}` : ""}${c.costo ? `, ${usd(c.costo)}` : ""}${c.durata ? `, ${durata(c.durata)}` : ""}${c.errore ? `: ${c.errore}` : ""}`;
  return `<td class="num ${inizio ? "inizio-fase " : ""}cv-casella ${classe}"><button class="link" data-azione="cf-vedi" data-progetto="${esc(c.progetto)}" data-variante="${c.variante}" data-fase="${esc(c.fase)}" title="${esc(titolo)}">${testo}</button></td>`;
}
// Fasi, progetti da stimare e varianti da eseguire scelti nella scheda Esecuzione (tutti, se nessuno è escluso): servono
// per eseguire o riprovare solo una parte delle celle. Per ogni scelta il numero di celle da eseguire o da riprovare.
const DIMENSIONI_AVVIO_CF = [["fasi", "fase", "Fasi"], ["progetti", "progetto", "Progetti da stimare"], ["varianti", "variante", "Varianti"]];
function filtriAvvioCf() {
  const D = S.cf.dati, cfg = D.config;
  const daFare = D.celle.filter((c) => ["da_eseguire", "errore"].includes(c.stato));
  const valori = { fasi: cfg.fasi, progetti: cfg.progetti, varianti: cfg.varianti || ["senza", "con"] };
  const esclusi = ((S.cf.esclusiAvvio ||= {})[S.cf.id] ||= { fasi: [], progetti: [], varianti: [] });
  const dim = {};
  for (const [k, campo] of DIMENSIONI_AVVIO_CF) {
    const conta = new Map(valori[k].map((x) => [x, daFare.filter((c) => c[campo] === x).length]));
    const conCelle = valori[k].filter((x) => conta.get(x));
    const escluse = new Set(esclusi[k].filter((x) => conCelle.includes(x)));
    dim[k] = { conta, conCelle, escluse, scelte: conCelle.filter((x) => !escluse.has(x)) };
  }
  const celle = daFare.filter((c) => DIMENSIONI_AVVIO_CF.every(([k, campo]) => dim[k].scelte.includes(c[campo]))).length;
  const filtro = {};
  for (const [k] of DIMENSIONI_AVVIO_CF) if (dim[k].escluse.size) filtro[k] = dim[k].scelte;
  return { dim, celle, filtro: Object.keys(filtro).length ? filtro : null };
}
const etichettaAvvioCf = (k, x) => (k === "progetti" ? nomeProgettoCf(x) : k === "varianti" ? NOMI_BREVI_CF[x] : x);
const queryAvvioCf = (filtro) => (filtro ? "?" + Object.entries(filtro).map(([k, v]) => `${k}=${encodeURIComponent(v.join(","))}`).join("&") : "");

function schedaEsecuzioneCf() {
  const D = S.cf.dati, cfg = D.config, k = D.conteggio, totale = D.celle.length;
  const daFare = k.da_eseguire + k.errore;
  const rip = Array.from({ length: cfg.ripetizioni }, (_, i) => i + 1);
  const indice = new Map(D.celle.map((c) => [c.id, c]));
  const cella = (pid, v, r, f) => indice.get(`r${r}__${pid}__${f}__${v}`);
  const testa1 = cfg.varianti.map((v) => `<th class="num gruppo-fase" colspan="${rip.length}">${esc(NOMI_BREVI_CF[v])}</th>`).join("");
  const testa2 = cfg.varianti.map(() => rip.map((r, i) => `<th class="num ${i === 0 ? "inizio-fase" : ""}">r${r}</th>`).join("")).join("");
  const righe = cfg.fasi.map((f) => cfg.progetti.map((pid, j) => `<tr><td>${esc(nomeProgettoCf(pid))}<span class="di-cui">${esc(f)}</span></td>${cfg.varianti.map((v) => rip.map((r, i) => casellaCf(cella(pid, v, r, f), i === 0)).join("")).join("")}</tr>`).join("")).join("");
  const errori = D.celle.filter((c) => ["errore", "bloccata"].includes(c.stato) || (c.falliti && c.stato === "completata"));
  const elencoErrori = errori.length ? `<section class="pannello"><h2>Tentativi non riusciti</h2><ul class="elenco-semplice">${errori.map((c) => `<li><strong>${esc(nomeProgettoCf(c.progetto))}, ${esc(c.fase)}, ${esc(NOMI_BREVI_CF[c.variante].toLowerCase())}, r${c.ripetizione}</strong> (${c.falliti} su ${D.max_tentativi}${c.stato === "completata" ? ", poi riuscita" : c.stato === "bloccata" ? ", tentativi esauriti" : ""})${c.errore ? `: ${esc(c.errore)}` : ""}
      ${Array.from({ length: c.falliti }, (_, i) => i + 1).map((t) => `<span class="tenue piccolo-testo"> · tentativo ${t}:</span> <button class="link" data-azione="cf-file" data-cella="${esc(c.id)}" data-tentativo="${t}" data-file="esecuzione.json">esecuzione.json</button> <button class="link" data-azione="cf-file" data-cella="${esc(c.id)}" data-tentativo="${t}" data-file="risposta_grezza.txt">risposta</button>`).join("")}</li>`).join("")}</ul>
      <p class="tenue piccolo-testo">Si riprova solo per errori di formato o dell'API, al massimo ${D.max_tentativi} volte per cella; tutti i tentativi restano salvati. Una cella con i tentativi esauriti esclude il suo progetto dal confronto nella sua fase.</p></section>` : "";
  const F = filtriAvvioCf();
  const scelte = D.in_corso ? "" : DIMENSIONI_AVVIO_CF.filter(([k]) => F.dim[k].conCelle.length > 1).map(([k, , titolo]) => `<div class="cf-filtro-avvio"><span class="tenue piccolo-testo">${esc(titolo)} da eseguire:</span> ${F.dim[k].conCelle.map((x) => `<label class="spunta"><input type="checkbox" data-cf-avvio="${k}" data-valore="${esc(x)}" ${F.dim[k].escluse.has(x) ? "" : "checked"}> ${esc(etichettaAvvioCf(k, x))} <span class="tenue">(${intero.format(F.dim[k].conta.get(x))})</span></label>`).join(" ")}</div>`).join("");
  const avvia = D.in_corso
    ? `<button class="pulsante secondario" data-azione="cf-ferma">Ferma</button>`
    : F.filtro
    ? `<button class="pulsante" data-azione="cf-avvia" ${F.celle && !D.cambiamenti.length ? "" : "disabled"}>${F.celle ? `Avvia ${F.celle === 1 ? "la cella scelta" : `le ${intero.format(F.celle)} celle scelte`}` : "Nessuna cella scelta"}</button>`
    : `<button class="pulsante" data-azione="cf-avvia" ${daFare && !D.cambiamenti.length ? "" : "disabled"}>${k.errore && k.da_eseguire ? `Avvia le ${intero.format(daFare)} celle da eseguire o da riprovare` : k.errore ? `Riprova le ${intero.format(k.errore)} celle non riuscite` : daFare ? `Avvia ${daFare === 1 ? "la cella" : `le ${intero.format(daFare)} celle`} da eseguire` : "Nessuna cella da eseguire"}</button>`;
  return `<section class="pannello">
      <div class="cifre"><div class="cifra"><b>${intero.format(k.completata)} di ${intero.format(totale)}</b><span>celle completate</span></div>
        <div class="cifra"><b>${intero.format(k.in_corso)}</b><span>in corso o in coda</span></div>
        <div class="cifra"><b>${intero.format(k.errore + k.bloccata)}</b><span>non riuscite${k.bloccata ? `, di cui ${k.bloccata} con i tentativi esauriti` : ""}</span></div>
        <div class="cifra"><b>${usd(D.costo_totale)}</b><span>costo finora</span></div></div>
      <p class="descrizione">Le celle partono una alla volta, nella coda del loro servizio (esecuzioni con modelli di servizi diversi procedono in parallelo), con ${esc(nomeModello(cfg.modello, cfg.modello_nome))}. Le ripetizioni di una cella partono una dopo l'altra, così riusano la cache del progetto e degli esempi dove il servizio la offre: la cache riusa solo testo identico, non è una memoria, e ogni richiesta resta indipendente. Prima dell'avvio vedi il costo stimato. Fermando, la cella in corso termina e le altre restano da eseguire.</p>
      ${D.anomalie ? `<p class="tenue piccolo-testo">${intero.format(D.anomalie)} ${D.anomalie === 1 ? "anomalia" : "anomalie"} nelle risposte riuscite (✓!): per esempio un parametro mancante, trattato come non documentato. Il dettaglio è in esecuzione.json della cella.</p>` : ""}
      ${scelte ? `<div class="cf-filtri-avvio">${scelte}<p class="tenue piccolo-testo">Togli una spunta per eseguire solo una parte delle celle: per fase, per progetto da stimare o per variante (le scelte si combinano). Senza togliere nulla partono tutte le celle da eseguire o da riprovare.</p></div>` : ""}
      <div class="intestazione-azioni">${avvia}${D.recupero && !D.in_corso && k.errore + k.bloccata ? ` <button class="pulsante secondario" data-azione="cf-rielabora">Rielabora le risposte salvate</button>` : ""}</div>
      ${D.recupero && !D.in_corso && k.errore + k.bloccata ? `<p class="tenue piccolo-testo">Solo per Gemma: «Rielabora» rilegge le risposte già salvate delle celle non riuscite, senza richiamare il modello: corregge la chiave del codice di una sotto-categoria scritta male (es. «codcode») e le parentesi sbagliate. Le risposte troncate restano non riuscite. Le correzioni sono nel foglio «Risposte recuperate» dell'Excel e in esecuzione.json.</p>` : ""}</section>
    <section class="pannello"><h2>Celle</h2>
      <p class="tenue piccolo-testo">Una casella per fase, progetto da contare, variante e ripetizione: ✓ completata (✓! con anomalie nella risposta), ✗ non riuscita (si può riprovare), ✗✗ tentativi esauriti, — da eseguire, un numero è la posizione in coda. Scegli una casella per vedere la sua richiesta.</p>
      <div class="tabella-scorre"><table class="confronto cv-griglia"><thead><tr><th rowspan="2">Progetto da contare</th>${testa1}</tr><tr>${testa2}</tr></thead><tbody>${righe}</tbody></table></div></section>
    ${elencoErrori}`;
}

function sceltaCf() {
  const cfg = S.cf.dati.config;
  const varianti = cfg.varianti || ["senza", "con"];
  if (!S.cf.scelta) S.cf.scelta = { progetto: cfg.progetti[0], variante: varianti.includes("con") ? "con" : varianti[varianti.length - 1], fase: cfg.fasi[0] };
  if (!cfg.fasi.includes(S.cf.scelta.fase)) S.cf.scelta.fase = cfg.fasi[0];
  if (!varianti.includes(S.cf.scelta.variante)) S.cf.scelta.variante = varianti[0];
  if (!cfg.progetti.includes(S.cf.scelta.progetto)) S.cf.scelta.progetto = cfg.progetti[0];
  return S.cf.scelta;
}
const cellaSceltaCf = () => { const s = sceltaCf(); return `r1__${s.progetto}__${s.fase}__${s.variante}`; };
function schedaAnteprimaCf() {
  const D = S.cf.dati, cfg = D.config, s = sceltaCf(), A = S.cf.anteprima;
  const selettori = `<div class="riga-campi cv-selettori">
      <label class="campo">Progetto da contare<select data-cf-scelta="progetto">${cfg.progetti.map((p) => `<option value="${esc(p)}" ${p === s.progetto ? "selected" : ""}>${esc(nomeProgettoCf(p))}</option>`).join("")}</select></label>
      <label class="campo">Fase<select data-cf-scelta="fase">${cfg.fasi.map((f) => `<option value="${f}" ${f === s.fase ? "selected" : ""}>${f}</option>`).join("")}</select></label>
      <label class="campo">Variante<select data-cf-scelta="variante">${cfg.varianti.map((v) => `<option value="${v}" ${v === s.variante ? "selected" : ""}>${esc(NOMI_BREVI_CF[v])}</option>`).join("")}</select></label></div>`;
  const eseguite = D.celle.filter((c) => c.progetto === s.progetto && c.variante === s.variante && c.fase === s.fase && c.stato === "completata");
  const file = eseguite.length ? `<section class="pannello"><h2>File delle celle completate</h2><ul class="elenco-semplice">${eseguite.map((c) => `<li>Ripetizione ${c.ripetizione}${c.costo ? ` (${usd(c.costo)})` : ""}${c.totale_documentati !== null ? `, ${spCf(c.totale_documentati)} SP documentati` : ""}:
      ${["prompt.txt", "risposta_grezza.txt", "conteggio.json", "esecuzione.json"].map((f) => `<button class="link" data-azione="cf-file" data-cella="${esc(c.id)}" data-file="${f}">${f}</button>`).join(" · ")}</li>`).join("")}</ul></section>` : "";
  let corpo;
  if (!A || A.cella.id !== cellaSceltaCf()) corpo = `<p class="tenue">Caricamento della richiesta…</p>`;
  else {
    const mappa = A.esempi.length ? `Solo per te, non per il modello: ${A.esempi.map((e) => `${esc(e.etichetta)} = ${esc(nomeProgettoCf(e.progetto))}`).join(" · ")}.` : "Nessun esempio.";
    corpo = `<section class="pannello"><h2>Controlli anti-leakage</h2><ul class="controllo">${A.controlli.map((x) => voceControllo(x.ok, `<strong>${esc(x.voce)}</strong>: ${esc(x.dettaglio)}`)).join("")}</ul>
        <p class="tenue piccolo-testo" style="margin-top:10px">Gli stessi controlli si ripetono prima di ogni invio: se uno non passa, la richiesta non parte.</p></section>
      <section class="pannello"><h2>Richiesta</h2>
        <p class="descrizione">${intero.format(A.caratteri)} caratteri, circa ${intero.format(A.token)} token${A.esatta ? " (conteggio esatto)" : " (stima)"}. ${mappa}</p>
        ${A.avviso ? `<p class="tenue piccolo-testo">${esc(A.avviso)}</p>` : ""}
        ${A.oltre_contesto ? `<div class="messaggio attenzione"><p>Questa richiesta non partirà: ${esc(A.oltre_contesto)}.</p></div>` : A.contesto_token ? `<p class="tenue piccolo-testo">Contesto del modello: ${intero.format(A.contesto_token)} token.</p>` : ""}
        ${A.parti.map((p, i) => `<details class="messaggio-modello cv-parte" ${i > 0 ? "open" : ""}><summary>${esc(p.nome)} · ${intero.format(p.caratteri)} caratteri${p.cache ? " · in cache" : ""}</summary><pre>${esc(p.testo)}</pre></details>`).join("")}</section>`;
  }
  return `<section class="pannello"><h2>Quale cella</h2>${selettori}
      <p class="tenue piccolo-testo">È la richiesta esatta che parte per questa cella, uguale in tutte le ripetizioni. Manuale ridotto e codice sono abbreviati solo qui.</p></section>
    ${corpo}${file}`;
}
async function caricaAnteprimaCf() {
  const id = cellaSceltaCf();
  try { S.cf.anteprima = await api("GET", `/api/cf/${S.cf.id}/anteprima?cella=${encodeURIComponent(id)}`); }
  catch (e) { errore(e); S.cf.anteprima = null; }
  if (S.vista === "cf" && S.cf.scheda === "anteprima") render();
}

function faseRisultatiCf() {
  const R = S.cf.dati.risultati;
  if (!R.fasi.includes(S.cf.faseRisultati)) S.cf.faseRisultati = R.fasi.find((f) => R.per_fase[f][S.cf.misura].confrontabili.length) || R.fasi[0];
  return S.cf.faseRisultati;
}
const erroreCf = (x) => (x && typeof x.errore_sottocategorie === "number" ? x.errore_sottocategorie : null);
function cellaErroreCf(x, migliore, conVariabilita) {
  if (!x || typeof x.errore_sottocategorie !== "number") return `<td class="num inizio-fase zero">—</td>`;
  const varia = conVariabilita && typeof x.errore_min === "number" ? ` · ${pct(x.errore_min)}–${pct(x.errore_max)}` : "";
  return `<td class="num inizio-fase ${migliore !== null && x.errore_sottocategorie === migliore ? "cv-migliore" : ""}"><strong>${pct(x.errore_sottocategorie)}</strong><span class="di-cui">classif. ${pct(x.errore_classificazione)} · quant. ${pct(x.errore_quantita)}${varia}</span><span class="di-cui">totale ${pctSegno(x.errore_totale_segno)} · F1 ${percentuale(x.f1)}</span></td>`;
}
function schedaRisultatiCf() {
  const D = S.cf.dati, R = D.risultati, metodi = R.metodi, tipi = D.tipi_sviluppo || {}, mis = S.cf.misura, rip = R.ripetizioni;
  const fase = faseRisultatiCf(), F = R.per_fase[fase][mis], n = F.confrontabili.length;
  const selMisura = `<div class="schede" role="tablist" aria-label="Misura">${R.misure.map((m) => `<button role="tab" aria-selected="${m === mis}" data-azione="cf-misura" data-misura="${m}">${esc(R.nomi_misure[m])}</button>`).join("")}</div>
    <p class="tenue piccolo-testo">SP documentati: i parametri che il modello ha stimato o lasciato vuoti prendono il valore minimo (fascia più bassa, 1 per i moltiplicatori). SP stimati: i valori del modello (i vuoti prendono il minimo). Esperto della fase e regola base sono uguali nelle due misure.</p>`;
  const scaricamenti = `<p style="margin-top:14px"><button class="pulsante" data-azione="cf-excel">Scarica l'Excel delle risposte</button> <button class="pulsante secondario" data-azione="cf-csv-sintesi">Esporta la sintesi (CSV)</button></p>
      <p class="tenue piccolo-testo">L'Excel ha cinque fogli: «Sì-No» (SP documentati &gt; 0), «SP documentati» e «SP stimati», una riga per ripetizione, variante, progetto e fase; «Esperto», per progetto e fase con il software finale (Construction); «Elementi», un elemento per riga con parametri, stimati, fonte, evidenza e SP.</p>`;
  const pronte = R.fasi.filter((f) => R.per_fase[f][mis].confrontabili.length);
  const andamento = pronte.length ? (() => {
    const testa = R.fasi.map((f) => `<th class="num inizio-fase">${esc(f)}</th>`).join("");
    const righe = metodi.map((m) => `<tr><td><strong>${esc(R.nomi_metodi[m])}</strong></td>${R.fasi.map((f) => {
      const G = R.per_fase[f][mis];
      if (!G.confrontabili.length || !G.sintesi[m].progetti) return `<td class="num inizio-fase zero">${m === "esperto" && f === "Construction" ? "riferimento" : "—"}</td>`;
      const best = minimo1(metodi.map((k) => (G.sintesi[k].progetti ? G.sintesi[k].errore_sottocategorie : null)));
      return cellaErroreCf(G.sintesi[m], best, MODELLO_CF.has(m) && rip > 1);
    }).join("")}</tr>`).join("");
    return `<section class="pannello"><h2>Andamento tra le fasi</h2>
      <p class="descrizione"><strong>Errore per sotto-categoria</strong> = Σ|stima − finale| / Σ finale, media dei progetti; si scompone in <strong>classificazione</strong> (SP delle sotto-categorie dimenticate e di quelle in più) e <strong>quantità</strong> (scarto sulle sotto-categorie riconosciute). Sotto: errore sul totale con segno (− sottostima, + sovrastima) e F1 della presenza (SP &gt; 0). Per il modello anche l'errore più basso e più alto tra le ripetizioni. Evidenziato il più basso della colonna. Il riferimento è sempre il finale dell'esperto (Construction).</p>
      <div class="tabella-scorre"><table class="confronto"><thead><tr><th>Concorrente</th>${testa}</tr></thead><tbody>${righe}</tbody></table></div></section>`;
  })() : "";
  const schedeFasi = R.fasi.length > 1 ? `<div class="schede" role="tablist">${R.fasi.map((f) => `<button role="tab" aria-selected="${f === fase}" data-azione="cf-fase-risultati" data-fase="${f}">${f}</button>`).join("")}</div>` : "";
  if (!n) return `${selMisura}${andamento}${schedeFasi}<section class="pannello"><h2>Risultati, fase ${esc(fase)}</h2><p class="tenue">Ancora nessun progetto con tutte le ripetizioni riuscite in tutte le varianti in questa fase. Esperto della fase e regola base sono già calcolati, ma il confronto parte quando il modello ha risposto.</p>${scaricamenti}</section>`;
  const S_ = F.sintesi, L = F.letture;
  const best = minimo1(metodi.map((m) => (S_[m].progetti ? S_[m].errore_sottocategorie : null)));
  const sintesi = metodi.map((m) => { const x = S_[m];
    if (!x.progetti) return `<tr><td><strong>${esc(R.nomi_metodi[m])}</strong></td><td class="num">0</td><td colspan="7" class="tenue">${m === "esperto" && fase === "Construction" ? "in Construction l'esperto è il riferimento" : m === "base" ? "non disponibile: nessun progetto nello storico" : "non disponibile: l'esperto non ha valori per sotto-categoria in questa fase"}</td></tr>`;
    return `<tr><td><strong>${esc(R.nomi_metodi[m])}</strong></td><td class="num">${x.progetti}${x.progetti < n ? ` di ${n}` : ""}</td>
      <td class="num ${best !== null && x.errore_sottocategorie === best ? "cv-migliore" : ""}"><strong>${pct(x.errore_sottocategorie)}</strong></td><td class="num">${pct(x.errore_classificazione)}</td><td class="num">${pct(x.errore_quantita)}</td>
      <td class="num">${pct(x.errore_totale)}<span class="di-cui">${pctSegno(x.errore_totale_segno)}</span></td><td class="num">${percentuale(x.f1)}</td>
      <td class="num">${MODELLO_CF.has(m) && rip > 1 ? `${pct(x.errore_min)}–${pct(x.errore_max)}` : ""}</td></tr>`; }).join("");
  const esp = L.esperto_confrontabile;
  const confrEsperto = (v) => (esp && typeof L[`${v}_supera_esperto`] === "boolean" ? voceControllo(L[`${v}_supera_esperto`], `<strong>Il modello ${esc(NOMI_BREVI_CF[v].toLowerCase())} ${L[`${v}_supera_esperto`] ? "supera" : "non supera"} l'esperto della fase</strong>: errore ${pct(S_[v].errore_sottocategorie)} contro ${pct(S_.esperto.errore_sottocategorie)}.`) : "");
  const finaleEsperto = Object.entries(L.finale_esperto || {}).map(([v, x]) => (typeof x.avvicina === "boolean" ? voceControllo(x.avvicina, `<strong>Con il risultato finale dell'esperto il modello ${v === "con" ? "con" : "senza"} esempi ${x.avvicina ? "si avvicina" : "non si avvicina"} al finale</strong>: errore ${pct(x.errore_con)} contro ${pct(x.errore_senza)} senza; migliorano ${x.progetti_migliorati} progetti su ${L.progetti}.`) : "")).join("");
  const esempiTesto = (v) => (conEsempiCf(v) ? "con" : "senza");
  const espertoFase = Object.entries(L.esperto_fase || {}).map(([v, x]) => (typeof x.avvicina === "boolean" ? voceControllo(x.avvicina, `<strong>Con la stima dell'esperto nella fase il modello ${esempiTesto(v)} esempi ${x.avvicina ? "si avvicina" : "non si avvicina"} al finale</strong>: errore ${pct(x.errore_con)} contro ${pct(x.errore_senza)} senza; migliorano ${x.progetti_migliorati} progetti su ${L.progetti}.`) : "")).join("");
  const rispettoFase = Object.entries(L.rispetto_esperto_fase || {}).map(([v, x]) => voceControllo(x.migliorati > x.peggiorati, `<strong>Rispetto alla stima dell'esperto nella fase, il modello ${esempiTesto(v)} esempi che la conosce</strong> migliora ${x.migliorati} progetti, ne lascia uguali ${x.uguali} e ne peggiora ${x.peggiorati} (errore per sotto-categoria).`)).join("");
  const letture = [
    typeof L.leggere_serve === "boolean" ? voceControllo(L.leggere_serve, `<strong>Leggere i documenti ${L.leggere_serve ? "serve" : "non serve"}</strong>: errore del modello senza esempi ${pct(S_.senza.errore_sottocategorie)} contro ${pct(S_.base.errore_sottocategorie)} della regola base.`) : "",
    typeof L.esempi_servono === "boolean" ? voceControllo(L.esempi_servono, `<strong>Gli esempi ${L.esempi_servono ? "servono" : "non servono"}</strong>: errore con esempi ${pct(S_.con.errore_sottocategorie)}, senza ${pct(S_.senza.errore_sottocategorie)}, regola base ${S_.base.progetti ? pct(S_.base.errore_sottocategorie) : "non disponibile"}; migliorano ${L.progetti_migliorati_con_esempi} progetti su ${L.progetti} (ne servono più della metà).`) : "",
    finaleEsperto, espertoFase, ...R.varianti.map(confrEsperto), rispettoFase].join("");
  const esclusi = D.config.progetti.length - n;
  return `${selMisura}${andamento}${schedeFasi}<section class="pannello"><h2>Sintesi, fase ${esc(fase)} · ${esc(R.nomi_misure[mis])}</h2>
      <p class="descrizione">Media dei ${n} progetti confrontabili. Per il modello ogni risposta conta: gli errori sono la media delle ${rip} ripetizioni di ogni progetto; la F1 somma le risposte. Evidenziato l'errore per sotto-categoria più basso.</p>
      ${esclusi ? `<div class="messaggio attenzione"><p>${esclusi} ${esclusi === 1 ? "progetto è escluso" : "progetti sono esclusi"} dal confronto in questa fase perché non ${esclusi === 1 ? "ha" : "hanno"} tutte le ripetizioni riuscite in tutte le varianti.</p></div>` : ""}
      <div class="tabella-scorre"><table class="accordo"><thead><tr><th>Concorrente</th><th class="num">Progetti</th><th class="num">Errore per sotto-categoria</th><th class="num">di cui classificazione</th><th class="num">di cui quantità</th><th class="num">Errore sul totale</th><th class="num">F1 presenza</th><th class="num">Errore tra le ripetizioni</th></tr></thead><tbody>${sintesi}</tbody></table></div>
      <h3 style="margin-top:18px">Lettura secondo il protocollo</h3>
      ${letture ? `<ul class="controllo">${letture}</ul>` : `<p class="tenue">Nessuna lettura del protocollo si applica alle varianti di questa esecuzione.</p>`}
      ${fase === "Construction" ? `<p class="tenue piccolo-testo">In Construction si misura la precisione del conteggio sul codice, non la previsione: si legge a parte.</p>` : esp ? "" : `<p class="tenue piccolo-testo">Confronto con l'esperto della fase non calcolato: l'esperto non ha valori per sotto-categoria in tutti i progetti confrontabili.</p>`}
      <p class="tenue piccolo-testo">Con pochi progetti i risultati sono descrittivi: non c'è un test di significatività. L'esperto della fase non vedeva gli SP finali degli altri progetti, il modello con esempi sì.${R.varianti.some(conEspertoCf) ? " Nelle varianti con il finale dell'esperto il modello conosce il riferimento del progetto da stimare: l'errore misura quanto se ne discosta, non una previsione." : ""}${R.varianti.some(conEspertoFaseCf) ? (fase === "Construction" ? " Nelle varianti con l'esperto nella fase, in Construction il modello conosce il riferimento: la stima della fase è il valore finale." : " Nelle varianti con l'esperto nella fase il modello conosce la stima dell'esperto in questa fase, non il finale.") : ""}</p>
      ${scaricamenti}</section>
    ${pannelloRipetizioniCf(F, metodi, rip)}
    ${pannelloProgettiCf(D, F, metodi, tipi, rip)}
    ${pannelloSottocategorieCf(D, F, fase, metodi, rip)}`;
}
function graficoRipetizioniCf(F) {
  // errore per sotto-categoria (media dei progetti) al crescere delle ripetizioni: media cumulata di ogni variante,
  // con la regola base e l'esperto della fase come linee orizzontali
  const S_ = F.sintesi, varianti = S.cf.dati.risultati.varianti, R = S_[varianti[0]]?.cumulata?.length || 0;
  if (R < 2) return "";
  const serie = varianti.filter((v) => S_[v].cumulata).map((v) => [v, S_[v].cumulata, SERIE_CF[v]]);
  const orizzontali = [...(S_.base.progetti ? [["base", S_.base.errore_sottocategorie, 3]] : []), ...(S_.esperto.progetti ? [["esperto", S_.esperto.errore_sottocategorie, 4]] : [])];
  const tutti = [...serie.flatMap(([, v]) => v), ...orizzontali.map(([, v]) => v), ...varianti.flatMap((v) => S_[v].per_ripetizione || [])].filter((x) => typeof x === "number");
  if (!tutti.length) return "";
  const W = 640, H = 230 + Math.max(0, serie.length - 2) * 16, sx = 56, dx = 190, alto = 14, basso = 34;
  const passo = [0.05, 0.1, 0.25, 0.5, 1, 2, 5].find((p) => Math.max(...tutti) / p <= 5) || 10;
  const massimo = Math.max(passo, Math.ceil(Math.max(...tutti) / passo) * passo);
  const x = (i) => sx + (i * (W - sx - dx)) / (R - 1);
  const y = (v) => alto + (1 - v / massimo) * (H - alto - basso);
  const griglia = [];
  for (let v = 0; v <= massimo + 1e-9; v += passo) griglia.push(`<line x1="${sx}" x2="${W - dx + 12}" y1="${y(v)}" y2="${y(v)}" class="cv-griglia-linea"/><text x="${sx - 8}" y="${y(v) + 4}" class="cv-asse" text-anchor="end">${pct(v)}</text>`);
  const passoX = R > 12 ? 2 : 1;
  const assiX = Array.from({ length: R }, (_, i) => (i % passoX === 0 || i === R - 1 ? `<text x="${x(i)}" y="${H - 12}" class="cv-asse" text-anchor="middle">${i + 1}</text>` : "")).join("");
  const linee = serie.map(([m, v, s]) => `<g class="cv-serie cv-serie-${s}"><polyline points="${v.map((q, i) => `${x(i)},${y(q)}`).join(" ")}"/>${v.map((q, i) => `<circle cx="${x(i)}" cy="${y(q)}" r="3"/>`).join("")}</g>`).join("")
    + serie.map(([m, , s]) => `<g class="cv-serie cv-serie-${s} cf-singole">${S_[m].per_ripetizione.map((q, i) => (typeof q === "number" ? `<circle cx="${x(i)}" cy="${y(q)}" r="2"/>` : "")).join("")}</g>`).join("")
    + orizzontali.map(([m, v, s]) => `<line x1="${sx}" x2="${W - dx + 12}" y1="${y(v)}" y2="${y(v)}" class="cv-chiave cf-tratteggio cv-serie-${s}"/>`).join("");
  const fine = [...serie.map(([m, v, s]) => ({ m, s, v: v[v.length - 1] })), ...orizzontali.map(([m, v, s]) => ({ m, s, v }))].map((e) => ({ ...e, y0: y(e.v) })).sort((a, b) => a.y0 - b.y0);
  fine.forEach((e, k) => { e.y = Math.max(e.y0, k ? fine[k - 1].y + 16 : -Infinity); });
  const sopra = fine.length ? Math.max(0, fine[fine.length - 1].y - (H - basso)) : 0;
  fine.forEach((e) => { e.y -= sopra; });
  const etichette = fine.map((e) => `<g>${Math.abs(e.y - e.y0) > 2 ? `<line x1="${W - dx + 14}" y1="${e.y0}" x2="${W - dx + 20}" y2="${e.y}" class="cv-guida"/>` : ""}<line x1="${W - dx + 22}" x2="${W - dx + 34}" y1="${e.y}" y2="${e.y}" class="cv-chiave cv-serie-${e.s}"/><text x="${W - dx + 40}" y="${e.y + 4}" class="cv-etichetta">${esc(NOMI_BREVI_CF[e.m])} ${pct(e.v)}</text></g>`).join("");
  return `<figure class="cv-grafico"><figcaption><strong>Errore per sotto-categoria al crescere delle ripetizioni</strong><span class="tenue piccolo-testo"> · linee: media cumulata delle prime n ripetizioni; punti piccoli: la singola ripetizione; tratteggio: regola base ed esperto della fase · più in basso è meglio</span></figcaption>
      <div class="cv-area"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Errore per sotto-categoria per numero di ripetizioni; i valori sono anche nella tabella">${griglia.join("")}${assiX}${linee}${etichette}</svg></div></figure>`;
}
function pannelloRipetizioniCf(F, metodi, rip) {
  if (rip < 2) return "";
  const S_ = F.sintesi;
  const testa = Array.from({ length: rip }, (_, i) => `<th class="num">r${i + 1}</th>`).join("");
  const righe = S.cf.dati.risultati.varianti.filter((v) => S_[v].per_ripetizione).map((v) => `<tr><td><strong>${esc(NOMI_BREVI_CF[v])}</strong><span class="di-cui">singola · media cumulata</span></td>${S_[v].per_ripetizione.map((e, i) => `<td class="num">${pct(e)}<span class="di-cui">${pct(S_[v].cumulata[i])}</span></td>`).join("")}</tr>`).join("");
  return `<section class="pannello"><h2>Al variare delle ripetizioni</h2>
      <p class="descrizione">Errore per sotto-categoria (media dei progetti confrontabili) di ogni singola ripetizione e media cumulata delle prime n: mostra quanto varia il modello e quante ripetizioni servono perché la media si stabilizzi.</p>
      ${graficoRipetizioniCf(F)}
      <div class="tabella-scorre"><table class="accordo"><thead><tr><th>Variante</th>${testa}</tr></thead><tbody>${righe}</tbody></table></div></section>`;
}
function pannelloProgettiCf(D, F, metodi, tipi, rip) {
  const righe = F.progetti.map((p) => {
    const best = minimo1(metodi.map((m) => (p.metodi[m].completo ? erroreCf(p.metodi[m]) : null)));
    const perRip = (m) => { const x = p.metodi[m].per_ripetizione || {}; const v = Object.keys(x).sort((a, b) => a - b).map((k) => pct(x[k])); return v.length > 1 ? `<span class="di-cui" title="Errore per sotto-categoria di ogni ripetizione">${v.join(" · ")}</span>` : ""; };
    return `<tr><td>${esc(p.nome)}${tipi[p.id] ? ` ${etichettaSvil(tipi[p.id])}` : ""}${F.confrontabili.includes(p.id) ? "" : `<span class="di-cui cv-manca">fuori dal confronto</span>`}</td><td class="num col-esperto">${spCf(p.totale_finale)}</td>
      ${metodi.map((m) => { const x = p.metodi[m];
        if (!x.completo || typeof x.errore_sottocategorie !== "number") return `<td class="num inizio-fase zero">${m === "esperto" ? "non disponibile" : `incompleto<span class="di-cui">${x.ripetizioni_riuscite || 0} di ${rip} ripetizioni</span>`}</td>`;
        return `${cellaErroreCf(x, best, MODELLO_CF.has(m) && rip > 1).replace("</td>", `<span class="di-cui">${spCf(x.stima)} SP${MODELLO_CF.has(m) ? " in media" : ""}</span>${MODELLO_CF.has(m) ? perRip(m) : ""}</td>`)}`; }).join("")}</tr>`;
  }).join("");
  return `<section class="pannello"><h2>Per progetto</h2>
      <p class="tenue piccolo-testo">Per ogni concorrente: errore per sotto-categoria con classificazione e quantità, errore sul totale con segno, F1 della presenza, SP stimati in totale e, per il modello, l'errore di ogni ripetizione. Evidenziato il più basso della riga.</p>
      <div class="tabella-scorre"><table class="confronto"><thead><tr><th>Progetto</th><th class="num col-esperto">SP finali</th>${metodi.map((m) => `<th class="num inizio-fase">${esc(NOMI_BREVI_CF[m])}</th>`).join("")}</tr></thead><tbody>${righe}</tbody></table></div></section>`;
}
function pannelloSottocategorieCf(D, F, fase, metodi, rip) {
  const progetti = F.progetti.filter((p) => F.confrontabili.includes(p.id));
  const valore = (x, k) => {
    if ((k === "esperto" || k === "base") && x[k] === null) return `<span class="tenue" title="${esc(NOMI_BREVI_CF[k])}: non disponibile">–</span>`;
    const v = x[k], vero = x.finale > 0, detto = v > 0;
    const cls = detto && vero ? "cl-giusta" : detto ? "cl-in-piu" : vero ? "cl-dimenticata" : "cl-assente";
    const varia = MODELLO_CF.has(k) && rip > 1 && x[`${k}_min`] !== x[`${k}_max`] ? ` (${spCf(x[`${k}_min`])}–${spCf(x[`${k}_max`])}, SP &gt; 0 in ${x[`${k}_si`]} su ${rip})` : "";
    return `<span class="cl-segno cf-valore ${cls}" title="${esc(NOMI_BREVI_CF[k])}: ${spCf(v)} SP${varia.replace(/&gt;/g, ">")}">${spCf(v)}</span>`;
  };
  const righe = F.sottocategorie.map((v) => {
    const vuota = !v.finale && metodi.every((m) => !v.metodi[m] || !v.metodi[m].stima);
    return `<tr${vuota ? ` class="cv-vuota"` : ""}><td>${esc(v.codice)} ${esc(v.nome)}</td>
      ${progetti.map((p) => { const x = v.per_progetto[p.id];
        return `<td class="num inizio-fase ${x.finale > 0 ? "cl-finale" : ""}"><button class="link cl-celle cf-celle" data-azione="cf-elementi" data-progetto="${esc(p.id)}" data-codice="${esc(v.codice)}" data-fase="${esc(fase)}" title="Elementi e parametri del modello"><strong class="cf-finale">${spCf(x.finale)}</strong>${metodi.map((m) => valore(x, m)).join("")}</button></td>`; }).join("")}
      ${metodi.map((m, i) => { const x = v.metodi[m]; if (!x) return `<td class="num ${i === 0 ? "inizio-fase" : ""} zero">—</td>`;
        return `<td class="num ${i === 0 ? "inizio-fase" : ""}">${v.finale ? pct(x.errore) : spCf(x.scarto_assoluto)}<span class="di-cui">${spCf(x.stima)} SP${MODELLO_CF.has(m) ? " in media" : ""}</span></td>`; }).join("")}</tr>`;
  }).join("");
  return `<section class="pannello"><h2>Per sotto-categoria</h2>
      <p class="descrizione">In ogni casella: in grassetto gli SP finali dell'esperto, poi gli altri concorrenti nell'ordine delle colonne a destra (${esc(metodi.map((m) => NOMI_BREVI_CF[m]).join(", "))}; per il modello la media delle ripetizioni). Colori: <span class="cl-segno cl-giusta">verde</span> presente e stimata, <span class="cl-segno cl-in-piu">arancio</span> stimata ma assente nel finale, <span class="cl-segno cl-dimenticata">rosso</span> presente nel finale ma a 0, <span class="cl-segno cl-assente">grigio</span> assente e a 0. Passa sopra un valore per minimo e massimo tra le ripetizioni; scegli una casella per leggere elementi, parametri ed evidenze. A destra, per concorrente, Σ|stima − finale| / Σ finale della sotto-categoria su tutti i progetti (se il finale è 0, lo scarto in SP) e gli SP stimati in totale.</p>
      <div class="tabella-scorre"><table class="confronto cl-matrice cf-matrice"><thead><tr><th>Sotto-categoria</th>${progetti.map((p) => `<th class="num inizio-fase">${esc(p.nome)}</th>`).join("")}${metodi.map((m, i) => `<th class="num ${i === 0 ? "inizio-fase" : ""}">${esc(NOMI_BREVI_CF[m])}</th>`).join("")}</tr></thead><tbody>${righe}</tbody></table></div></section>`;
}
async function finestraElementiCf(pid, codice, fase) {
  const D = S.cf.dati, R = D.risultati, mis = S.cf.misura, F = R.per_fase[fase][mis];
  const nome = S.info.sottocategorie.find(([c]) => c === codice)?.[1] || "";
  let E;
  try { E = await api("GET", `/api/cf/${S.cf.id}/elementi?progetto=${encodeURIComponent(pid)}&fase=${encodeURIComponent(fase)}&codice=${encodeURIComponent(codice)}`); }
  catch (e) { return errore(e); }
  const p = F.progetti.find((x) => x.id === pid), x = F.sottocategorie.find((v) => v.codice === codice).per_progetto[pid];
  const parametri = (o) => Object.entries(o).map(([k, v]) => `${esc(k)} = ${esc(Array.isArray(v) ? `[${v.join(", ")}]` : v === null ? "null" : String(v))}`).join(", ");
  const varianti = D.config.varianti.map((v) => {
    const risposte = E[v] || [];
    const corpo = risposte.map((r) => {
      const righe = r.elementi.map((e) => `<tr><td>${esc(e.scu)}<span class="di-cui">${esc(e.requisiti.join(", "))}</span></td><td>${parametri(e.parametri)}${e.stimati.length ? `<span class="di-cui">stimati: ${esc(e.stimati.join(", "))}</span>` : ""}</td>
        <td class="num">${spCf(e.sp_documentati)}</td><td class="num">${spCf(e.sp_stimati)}</td><td>${esc(e.evidenza)}<span class="di-cui">${esc(e.fonte)}</span></td></tr>`).join("");
      return `<h4>Ripetizione ${r.ripetizione}: ${spCf(r.sp_documentati[codice])} SP documentati, ${spCf(r.sp_stimati[codice])} stimati</h4>
        ${righe ? `<div class="tabella-scorre"><table class="accordo"><thead><tr><th>SCU e requisiti</th><th>Parametri</th><th class="num">SP doc.</th><th class="num">SP stim.</th><th>Evidenza e fonte</th></tr></thead><tbody>${righe}</tbody></table></div>` : `<p class="tenue">Nessun elemento.</p>`}`;
    }).join("");
    return `<h3>${esc(NOMI_BREVI_CF[v])}: SP &gt; 0 in ${risposte.filter((r) => r.sp_documentati[codice] > 0).length} ripetizioni su ${risposte.length}</h3>${corpo || "<p class='tenue'>Nessuna ripetizione riuscita.</p>"}`;
  }).join("");
  apriFinestra(`<div class="corpo"><h2>${esc(codice)} ${esc(nome)}</h2>
      <p class="tenue">${esc(p.nome)}, fase ${esc(fase)}. SP finali dell'esperto: <strong>${spCf(x.finale)}</strong>. Esperto in ${esc(fase)}: ${x.esperto === null ? "non disponibile" : spCf(x.esperto)}. Regola base (mediana dello storico): ${x.base === null ? "non disponibile" : spCf(x.base)}.</p>
      ${varianti}<div class="piede"><button class="pulsante" data-azione="chiudi">Chiudi</button></div></div>`, { larga: true });
}

async function avviaCf() {
  const F = filtriAvvioCf();
  let stima;
  try { stima = await api("GET", `/api/cf/${S.cf.id}/stima${queryAvvioCf(F.filtro)}`); } catch (e) { return errore(e); }
  if (stima.troppo_lunghe?.length) return avviso(`Richieste oltre il contesto del modello: ${stima.troppo_lunghe.join("; ")}. Escludile dall'avvio togliendo la fase, il progetto o la variante che le contiene.`, "errore");
  const scelte = F.filtro ? DIMENSIONI_AVVIO_CF.filter(([k]) => F.filtro[k]).map(([k, , titolo]) => `${titolo.toLowerCase()}: ${F.filtro[k].map((x) => etichettaAvvioCf(k, x)).join(", ")}`).join("; ") : "";
  const gratuito = stima.gratuito || (!stima.prezzi.input && !stima.prezzi.output);
  const nome = esc(nomeModello(S.cf.dati.config.modello, stima.modello));
  const testo = gratuito
    ? `<p>Con ${nome}${stima.effort ? ` (effort ${esc(stima.effort)})` : ""}, senza costi per token. Input: circa <strong>${intero.format(stima.token_stimati_modello ?? stima.token_input)} token</strong> in tutto (stima).</p>
      <p class="tenue">Le celle partono una alla volta. Con un modello locale su CPU una cella può durare da pochi minuti a qualche ora; le ripetizioni di una cella riusano il prompt già letto se il server lo tiene in memoria. Fermando, la cella in corso termina e le altre restano da eseguire.</p>`
    : `<p>Con ${nome}${stima.effort ? ` (effort ${esc(stima.effort)})` : ""}. Costo stimato dell'input${stima.con_cache ? ", con la cache" : ""}: circa <strong>${usd(stima.costo_input)}</strong> (${intero.format(stima.token_input)} token in tutto). L'output dipende da quanto ragiona il modello: circa ${usd(stima.costo_output_5k)} con 5.000 token per cella, ${usd(stima.costo_output_15k)} con 15.000.</p>
      <p class="tenue">Prezzi per milione di token: input ${stima.prezzi.input} $, output ${stima.prezzi.output} $, lettura della cache ${stima.prezzi.cache_lettura} $ (da modelli.json).${stima.con_cache ? " La stima suppone che le ripetizioni di una cella vadano nella stessa ora; dopo un'ora di pausa la cache si riscrive." : " Senza cache: tutto l'input al prezzo pieno."}</p>`;
  const ok = await conferma({
    titolo: `Avviare ${stima.celle === 1 ? "la cella" : `le ${intero.format(stima.celle)} celle`}${F.filtro ? " scelte" : ""}?`,
    testo: (scelte ? `<p><strong>Scelte:</strong> ${esc(scelte)}.</p>` : "") + testo,
    azioni: [{ etichetta: "Annulla", stile: "secondario", valore: false }, { etichetta: "Avvia", valore: true }],
  });
  if (!ok) return;
  try { const r = await api("POST", `/api/cf/${S.cf.id}/avvia`, F.filtro || undefined); avviso(`${intero.format(r.accodate)} ${r.accodate === 1 ? "cella in coda" : "celle in coda"}.`, "ok"); await caricaCf(); render(); aggiornaSubito(); }
  catch (e) { errore(e); if (e.dati?.manca_chiave) apriModelli(); }
}

const azioniCf = {
  cf: () => apriCf(),
  "cf-apri": (el) => apriEsecuzioneCf(el.dataset.cid),
  "cf-scheda": (el) => { S.cf.scheda = el.dataset.scheda; render(); if (S.cf.scheda === "anteprima") caricaAnteprimaCf(); },
  "cf-vedi": (el) => { S.cf.scelta = { progetto: el.dataset.progetto, variante: el.dataset.variante, fase: el.dataset.fase }; S.cf.scheda = "anteprima"; S.cf.anteprima = null; render(); caricaAnteprimaCf(); },
  "cf-elementi": (el) => finestraElementiCf(el.dataset.progetto, el.dataset.codice, el.dataset.fase),
  "cf-fase-risultati": (el) => { S.cf.faseRisultati = el.dataset.fase; render(); },
  "cf-misura": (el) => { S.cf.misura = el.dataset.misura; render(); },
  "cf-excel": () => scarica(`/api/cf/${S.cf.id}/risposte.xlsx`),
  "cf-file": (el) => scarica(`/api/cf/${S.cf.id}/celle/${encodeURIComponent(el.dataset.cella)}/file/${el.dataset.file}${el.dataset.tentativo ? `?tentativo=${el.dataset.tentativo}` : ""}`),
  "cf-csv-sintesi": () => scarica(`/api/cf/${S.cf.id}/sintesi.csv`),
  "cf-avvia": () => avviaCf(),
  "cf-rielabora": async () => {
    let p;
    try { p = await api("POST", `/api/cf/${S.cf.id}/rielabora`, { prova: true }); } catch (e) { return errore(e); }
    if (!p.recuperate) return avviso(`Nessuna delle ${intero.format(p.celle)} celle non riuscite si può recuperare dalle risposte salvate.`);
    const ok = await conferma({
      titolo: `Recuperare ${p.recuperate === 1 ? "1 cella" : `${intero.format(p.recuperate)} celle`}?`,
      testo: `<p>Su ${intero.format(p.celle)} celle non riuscite, <strong>${intero.format(p.recuperate)}</strong> si possono leggere dalle risposte già salvate, senza richiamare il modello. Restano non riuscite ${intero.format(p.non_recuperate.length)} celle.</p><p class="tenue">I tentativi restano salvati; le celle già completate non cambiano.</p>`,
      azioni: [{ etichetta: "Annulla", stile: "secondario", valore: false }, { etichetta: "Recupera", valore: true }],
    });
    if (!ok) return;
    try { const r = await api("POST", `/api/cf/${S.cf.id}/rielabora`, {}); avviso(`${intero.format(r.recuperate)} ${r.recuperate === 1 ? "cella recuperata" : "celle recuperate"}.`, "ok"); await caricaCf(); render(); } catch (e) { errore(e); }
  },
  "cf-ferma": async () => {
    try { await api("POST", `/api/cf/${S.cf.id}/ferma`); avviso("Fermata: la cella in corso termina, le altre restano da eseguire."); await caricaCf(); render(); } catch (e) { errore(e); }
  },
  "cf-crea": async (el) => {
    const N = S.cf.nuova, X = sceltaNuovaCf();
    await conAttesa(el, "Creazione…", async () => {
      try {
        const cfg = await api("POST", "/api/cf", { nome: N.nome, progetti: X.scelti, esempi: X.storico, varianti: X.varianti, istruzioni: N.istruzioni, ripetizioni: N.ripetizioni, fasi: N.fasi, modello: N.modello });
        N.nome = ""; avviso("Esecuzione creata: controlla l'anteprima di una richiesta, poi avviala.", "ok");
        await apriEsecuzioneCf(cfg.id, "anteprima"); caricaAnteprimaCf();
      } catch (e) { errore(e); }
    });
  },
  "cf-rinomina": () => {
    const d = apriFinestra(`<form><h2>Rinomina l'esecuzione</h2>
      <label class="campo">Nome<input type="text" name="nome" maxlength="80" required value="${esc(S.cf.dati.config.nome)}"></label>
      <div class="piede"><button type="button" class="pulsante secondario" data-azione="chiudi">Annulla</button><button class="pulsante">Salva</button></div></form>`);
    const form = d.querySelector("form");
    form.onsubmit = async (ev) => {
      ev.preventDefault();
      try { await api("PUT", `/api/cf/${S.cf.id}`, { nome: form.nome.value }); chiudiFinestra(); await caricaCf(); render(); } catch (e) { errore(e); }
    };
  },
  "cf-elimina": async () => {
    const ok = await conferma({
      titolo: "Eliminare l'esecuzione?",
      testo: `<p>«${esc(S.cf.dati.config.nome)}» viene eliminata con tutte le sue celle e i tentativi: richieste e risposte del modello. I progetti non cambiano. Non si può annullare.</p>`,
      azioni: [{ etichetta: "Annulla", stile: "secondario", valore: false }, { etichetta: "Elimina", stile: "pericolo", valore: true }],
    });
    if (!ok) return;
    try { await api("DELETE", `/api/cf/${S.cf.id}`); avviso("Esecuzione eliminata."); await apriCf(); } catch (e) { errore(e); }
  },
};

document.addEventListener("change", (ev) => {
  const el = ev.target, N = S.cf.nuova;
  const ordine = (S.cf.verifica?.progetti || []).map((p) => p.id);   // l'ordine della tabella è l'ordine degli esempi
  const ordina = (a) => a.sort((x, y) => ordine.indexOf(x) - ordine.indexOf(y));
  if (el.matches("[data-cf-progetto]")) {
    const pid = el.dataset.cfProgetto;
    N.toccata = true;
    N.progetti = ordina(el.checked ? [...new Set([...N.progetti, pid])] : N.progetti.filter((p) => p !== pid));
    render();
  } else if (el.matches("[data-cf-storico]") || el.matches("[data-cf-esperto]")) {
    const campo = el.matches("[data-cf-storico]") ? "storico" : "esperto", valore = el.dataset[campo === "storico" ? "cfStorico" : "cfEsperto"];
    N[campo] = ["senza", "con", "fase"].filter((x) => (x === valore ? el.checked : N[campo].includes(x)));
    render();
  } else if (el.matches("[data-cf-esempio]")) {
    const pid = el.dataset.cfEsempio;
    N.toccata = true;
    N.esempi = ordina(el.checked ? [...new Set([...N.esempi, pid])] : N.esempi.filter((p) => p !== pid));
    render();
  } else if (el.matches("[data-cf-fase]")) {
    N.fasi = FASI_CF.filter((f) => (f === el.dataset.cfFase ? el.checked : N.fasi.includes(f)));
    render();
  } else if (el.matches("[data-cf-campo]")) {
    const max = S.cf.verifica?.ripetizioni_max || 20;
    if (el.dataset.cfCampo === "ripetizioni") { N.ripetizioni = Math.min(max, Math.max(1, parseInt(el.value, 10) || 1)); render(); }
    else if (el.dataset.cfCampo === "modello") { N.modello = el.value; render(); }
    else if (el.dataset.cfCampo === "istruzioni") { N.istruzioni = el.value; render(); }
    else if (el.dataset.cfCampo === "nome") N.nome = el.value;
  } else if (el.matches("[data-cf-avvio]")) {
    const k = el.dataset.cfAvvio, x = el.dataset.valore;
    const T = ((S.cf.esclusiAvvio ||= {})[S.cf.id] ||= { fasi: [], progetti: [], varianti: [] });
    const escluse = new Set(T[k]);
    if (el.checked) escluse.delete(x); else escluse.add(x);
    T[k] = [...escluse];
    render();
  } else if (el.matches("[data-cf-scelta]")) {
    sceltaCf()[el.dataset.cfScelta] = el.value;
    S.cf.anteprima = null; render(); caricaAnteprimaCf();
  }
});
document.addEventListener("input", (ev) => {
  if (ev.target.matches?.('[data-cf-campo="nome"]')) S.cf.nuova.nome = ev.target.value;
});

async function aggiornaCf() {
  if (S.vista !== "cf" || !S.cf.id || !S.cf.dati?.in_corso) return;
  try { await caricaCf(); } catch { return; }
  if (S.cf.scheda !== "anteprima" && !$("#finestra").open) render();
  if (!S.cf.dati.in_corso) { const k = S.cf.dati.conteggio; avviso(`Conteggio per fase: ${intero.format(k.completata)} celle completate, ${intero.format(k.errore + k.bloccata)} non riuscite.`, k.errore + k.bloccata ? "errore" : "ok"); }
}

/* --- azioni dei progetti e dei modelli ------------------------------------------------------ */
async function dopoModificaProgetto(r) { S.p = r; await caricaProgetti(); render(); }

function finestraNuovoProgetto(copiaDa = null) {
  const opzioni = S.progetti.map((p) => `<option value="${esc(p.id)}" ${p.id === copiaDa ? "selected" : ""}>Copia dati, documenti e SP dell'esperto di ${esc(p.nome)}</option>`).join("");
  const d = apriFinestra(`<form>
    <h2>${copiaDa ? "Duplica il progetto" : "Nuovo progetto"}</h2>
    <label class="campo">Nome<input type="text" name="nome" required maxlength="80" autofocus placeholder="es. P8 Biblioteca"></label>
    <label class="campo">Contenuto iniziale
      <select name="copia"><option value="">Progetto vuoto</option>${opzioni}</select>
      <span class="aiuto">Copiando un progetto si riprendono confine, processi, partizioni, documenti e SP dell'esperto: utile per una variante senza toccare l'originale usato dalle esecuzioni.</span></label>
    <div class="piede"><button type="button" class="pulsante secondario" data-azione="chiudi">Annulla</button><button class="pulsante">Crea il progetto</button></div>
  </form>`);
  const form = d.querySelector("form");
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    try {
      const p = await api("POST", "/api/progetti", { nome: form.nome.value.trim(), copia_da: form.copia.value || null });
      chiudiFinestra(); await caricaProgetti(); await apriProgetto(p.id); avviso(`Progetto «${p.nome}» creato.`, "ok");
    } catch (e) { errore(e); }
  };
}

function finestraIncolla(tipo) {
  const d = apriFinestra(`<form>
    <h2>Incolla ${nomeDoc(tipo).toLowerCase()}</h2>
    <label class="campo">Testo<textarea name="testo" style="min-height:320px" autofocus placeholder="Incolla qui il testo del documento"></textarea></label>
    <div class="piede"><button type="button" class="pulsante secondario" data-azione="chiudi">Annulla</button><button class="pulsante">Salva il testo</button></div>
  </form>`, { larga: true });
  const form = d.querySelector("form");
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    try { const r = await api("POST", `/api/progetti/${S.pid}/documenti/${tipo}`, { testo: form.testo.value }); chiudiFinestra(); await dopoModificaProgetto(r); avviso(`Testo salvato: ${nomeDoc(tipo)}.`, "ok"); } catch (e) { errore(e); }
  };
}

async function inviaCodice(el, fd, testo) {
  await conAttesa(el, testo, async () => {
    try { const r = await api("POST", `/api/progetti/${S.pid}/codice`, fd); await dopoModificaProgetto(r); avviso(`Codice caricato: ${r.codice.inclusi.length} file nella richiesta.`, "ok"); } catch (e) { errore(e); }
  });
}

const azioni = {
  home: () => { S.vista = "home"; render(); },
  chiudi: () => chiudiFinestra(),
  "apri-progetto": (el) => apriProgetto(el.dataset.pid),
  "nuovo-progetto": () => finestraNuovoProgetto(),
  "duplica-progetto": () => finestraNuovoProgetto(S.pid),
  "rinomina-progetto": () => {
    const d = apriFinestra(`<form><h2>Rinomina il progetto</h2>
      <label class="campo">Nome<input type="text" name="nome" maxlength="80" required value="${esc(S.p.progetto.nome)}"></label>
      <p class="tenue piccolo-testo">Il nome non entra nelle richieste: le esecuzioni esistenti restano valide e mostrano il nome che avevano alla creazione.</p>
      <div class="piede"><button type="button" class="pulsante secondario" data-azione="chiudi">Annulla</button><button class="pulsante">Salva</button></div></form>`);
    const form = d.querySelector("form");
    form.onsubmit = async (ev) => {
      ev.preventDefault();
      try { const r = await api("PUT", `/api/progetti/${S.pid}`, { nome: form.nome.value }); chiudiFinestra(); await dopoModificaProgetto(r); } catch (e) { errore(e); }
    };
  },
  "elimina-progetto": async () => {
    const ok = await conferma({ titolo: `Eliminare «${S.p.progetto.nome}»?`, testo: "<p>Vengono cancellati documenti, codice e SP dell'esperto del progetto. L'operazione non si può annullare.</p>",
      azioni: [{ etichetta: "Annulla", stile: "secondario", valore: false }, { etichetta: "Elimina il progetto", stile: "pericolo", valore: true }] });
    if (!ok) return;
    try { await api("DELETE", `/api/progetti/${S.pid}`); avviso("Progetto eliminato."); S.pid = null; S.p = null; S.vista = "home"; await caricaProgetti(); render(); } catch (e) { errore(e); }
  },
  "tipo-sviluppo": async (el) => {
    try { await dopoModificaProgetto(await api("PUT", `/api/progetti/${S.pid}`, { tipo_sviluppo: el.value })); } catch (e) { errore(e); render(); }
  },
  "escludi-cf": async (el) => {
    try { await dopoModificaProgetto(await api("PUT", `/api/progetti/${S.pid}`, { escluso_cf: el.checked })); avviso(el.checked ? "Progetto escluso dalla scelta del Conteggio per fase." : "Progetto di nuovo disponibile nel Conteggio per fase.", "ok"); } catch (e) { errore(e); render(); }
  },
  "includi-test": async (el) => {
    try { await dopoModificaProgetto(await api("PUT", `/api/progetti/${S.pid}`, { includi_test: el.checked })); } catch (e) { errore(e); render(); }
  },
  "carica-documento": async (el) => {
    const tipo = el.dataset.tipo;
    const [file] = await scegliFile({ accept: ".md,.markdown,.txt,.docx,.pdf,.html,.htm,.rst,.adoc" });
    if (!file) return;
    const fd = new FormData(); fd.append("file", file);
    await conAttesa(el, "Caricamento", async () => {
      try { await dopoModificaProgetto(await api("POST", `/api/progetti/${S.pid}/documenti/${tipo}`, fd)); avviso(`Documento caricato: ${nomeDoc(tipo)}.`, "ok"); } catch (e) { errore(e); }
    });
  },
  "incolla-documento": (el) => finestraIncolla(el.dataset.tipo),
  "vedi-documento": async (el) => {
    try {
      const r = await api("GET", `/api/progetti/${S.pid}/documenti/${el.dataset.tipo}`);
      apriFinestra(`<div class="corpo"><h2>${nomeDoc(el.dataset.tipo)}</h2><pre>${esc(r.testo)}</pre><div class="piede"><button class="pulsante" data-azione="chiudi">Chiudi</button></div></div>`, { larga: true });
    } catch (e) { errore(e); }
  },
  "rimuovi-documento": async (el) => {
    const tipo = el.dataset.tipo;
    const ok = await conferma({ titolo: `Rimuovere ${nomeDoc(tipo).toLowerCase()}?`, testo: "<p>Le esecuzioni già fatte restano; quelle con celle da eseguire su questo progetto non si potranno più riprendere.</p>",
      azioni: [{ etichetta: "Annulla", stile: "secondario", valore: false }, { etichetta: "Rimuovi", stile: "pericolo", valore: true }] });
    if (!ok) return;
    try { await dopoModificaProgetto(await api("DELETE", `/api/progetti/${S.pid}/documenti/${tipo}`)); } catch (e) { errore(e); }
  },
  "carica-cartella": async (el) => {
    const file = await scegliFile({ cartella: true });
    if (!file.length) return;
    const scelti = file.filter((f) => codiceAmmesso(f.webkitRelativePath || f.name));
    if (!scelti.length) { avviso("Nella cartella non ci sono file di codice con le estensioni ammesse.", "errore"); return; }
    const fd = new FormData();
    fd.append("percorsi", JSON.stringify(scelti.map((f) => f.webkitRelativePath || f.name)));
    fd.append("origine", (file[0].webkitRelativePath || "").split("/")[0] || "cartella");
    scelti.forEach((f) => fd.append("file", f, f.name));
    await inviaCodice(el, fd, `Caricamento di ${scelti.length} file`);
  },
  "carica-zip": async (el) => {
    const [file] = await scegliFile({ accept: ".zip" });
    if (!file) return;
    const fd = new FormData(); fd.append("zip", file);
    await inviaCodice(el, fd, "Caricamento");
  },
  "vedi-codice": () => {
    const c = S.p.codice;
    apriFinestra(`<div class="corpo"><h2>File di codice</h2>
      <p>${c.inclusi.length} file entrano nella richiesta della fase Construction.</p>
      <pre>${esc(c.inclusi.join("\n"))}</pre>
      ${c.esclusi.length ? `<p>Esclusi:</p><pre>${esc(c.esclusi.join("\n"))}</pre>` : ""}
      <div class="piede"><button class="pulsante" data-azione="chiudi">Chiudi</button></div></div>`, { larga: true });
  },
  modelli: () => apriModelli(),
  "salva-chiave": async (el) => {
    const nome = el.dataset.nome, input = document.querySelector(`[data-chiave="${CSS.escape(nome)}"]`);
    if (!input.value.trim()) { avviso("Incolla prima la chiave.", "errore"); return; }
    try { await api("PUT", `/api/chiavi/${encodeURIComponent(nome)}`, { valore: input.value }); await caricaModelli(); render(); avviso(`Chiave ${nome} salvata.`, "ok"); } catch (e) { errore(e); }
  },
  "togli-chiave": async (el) => {
    try { await api("PUT", `/api/chiavi/${encodeURIComponent(el.dataset.nome)}`, { valore: "" }); await caricaModelli(); render(); avviso(`Chiave ${el.dataset.nome} tolta dal file .env.`); } catch (e) { errore(e); }
  },
  "verifica-modello": async (el) => {
    await conAttesa(el, "Verifica", async () => {
      try { const r = await api("POST", `/api/modelli/${encodeURIComponent(el.dataset.mid)}/verifica`); avviso(r.messaggio, "ok"); } catch (e) { errore(e); }
    });
  },
};

/* --- salvataggio automatico dei campi del progetto e dell'esperto --------------------------- */
const timer = {};
function segnaSalvato(id) {
  const ora = new Date().toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" });
  const s = $(id); if (s) s.textContent = `Salvato alle ${ora}`;
}
function salvaCampo(chiave, corpo) {
  clearTimeout(timer[chiave]);
  const pid = S.pid;
  const el = $("#salvato"); if (el) el.textContent = "Modifiche da salvare…";
  timer[chiave] = setTimeout(async () => {
    delete timer[chiave];
    try {
      const r = await api("PUT", `/api/progetti/${pid}`, corpo);
      if (S.pid !== pid) return;
      S.p = r; segnaSalvato("#salvato");
      const n = r.progetto.processi.split("\n").filter((x) => x.trim()).length;
      const np = $("#n-processi"); if (np) np.textContent = n ? `${n} processi, uno per riga` : "Quelli individuati dall'esperto per la parte funzionale, uno per riga.";
    } catch (e) { errore(e); }
  }, 600);
}
function salvaEsperto(fase, corpo, chiave) {
  clearTimeout(timer[chiave]);
  const pid = S.pid;
  const el = $("#salvato-esperto"); if (el) el.textContent = "Modifiche da salvare…";
  timer[chiave] = setTimeout(async () => {
    delete timer[chiave];
    try {
      const esperto = await api("PUT", `/api/progetti/${pid}/esperto/${fase}`, corpo);
      if (S.pid !== pid) return;
      S.p.esperto = esperto; segnaSalvato("#salvato-esperto");
      for (const f of S.info.fasi) { const c = document.querySelector(`[data-cella-totale="${f}"]`); if (c) c.textContent = num(esperto[f]?.totale_effettivo ?? null); }
      caricaProgetti();
    } catch (e) { errore(e); }
  }, 600);
}

document.addEventListener("input", (ev) => {
  const t = ev.target;
  if (t.dataset.salva) salvaCampo(t.dataset.salva, { [t.dataset.salva]: t.value });
  else if (t.dataset.salvaPartizioni) salvaCampo(`partizioni|${t.dataset.salvaPartizioni}`, { partizioni: { [t.dataset.salvaPartizioni]: t.value } });
  else if (t.dataset.esperto) salvaEsperto(t.dataset.esperto, { sottocategorie: { [t.dataset.codice]: t.value } }, `${t.dataset.esperto}|${t.dataset.codice}`);
  else if (t.dataset.espertoNote) salvaEsperto(t.dataset.espertoNote, { note: t.value }, `${t.dataset.espertoNote}|note`);
});

document.addEventListener("click", (ev) => {
  const el = ev.target.closest("[data-azione]");
  if (!el || (el.tagName === "INPUT" && el.type === "radio")) return; // i radio sono gestiti da change
  const fn = azioni[el.dataset.azione] || azioniCf[el.dataset.azione];
  if (!fn) return;
  if (el.tagName === "A") ev.preventDefault();
  if (el.tagName === "INPUT" && el.type === "checkbox") { fn(el, ev); return; }
  fn(el, ev);
});
document.addEventListener("change", (ev) => {
  const el = ev.target;
  if (el.tagName === "INPUT" && el.type === "radio" && el.dataset.azione) azioni[el.dataset.azione]?.(el, ev);
});

/* --- aggiornamento periodico delle esecuzioni in corso -------------------------------------- */
// Ogni 1,5 s mentre l'esecuzione aperta ha celle in coda o in corso; mai con la scheda del browser nascosta.
const ATTESA_LAVORI_ATTIVI = 1500, ATTESA_A_RIPOSO = 12000;
const ciclo = { timer: null, inCorso: false, ancora: false };
const qualcosaInCorso = () => !!(S.vista === "cf" && S.cf.dati?.in_corso);
async function cicloAggiornamento() {
  clearTimeout(ciclo.timer); ciclo.timer = null;
  if (document.hidden) return;
  if (ciclo.inCorso) { ciclo.ancora = true; return; }
  ciclo.inCorso = true;
  try { await aggiornaCf(); } catch { /* si riprova al giro successivo */ } finally { ciclo.inCorso = false; }
  if (ciclo.ancora) { ciclo.ancora = false; return cicloAggiornamento(); }
  if (!document.hidden) ciclo.timer = setTimeout(cicloAggiornamento, qualcosaInCorso() ? ATTESA_LAVORI_ATTIVI : ATTESA_A_RIPOSO);
}
function aggiornaSubito() { cicloAggiornamento(); }
document.addEventListener("visibilitychange", () => { if (!document.hidden) aggiornaSubito(); });

/* --- avvio --------------------------------------------------------------------------------- */
(async function avvio() {
  try {
    S.info = await api("GET", "/api/info");
    await Promise.all([caricaProgetti(), caricaModelli().catch((e) => { errore(e); })]);
    render();
  } catch (e) {
    $("#principale").innerHTML = `<div class="messaggio errore"><p>${esc(e.message)}</p></div>`;
  }
  aggiornaSubito();
})();
