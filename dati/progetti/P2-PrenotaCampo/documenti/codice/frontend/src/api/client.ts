/**
 * Client dei servizi REST.
 *
 * Ogni richiesta che modifica dati ripete in un'intestazione il token CSRF ricevuto nel cookie,
 * cosi' il server accetta solo gli invii provenienti dalle pagine del servizio.
 */

const COOKIE_CSRF = 'XSRF-TOKEN';
const INTESTAZIONE_CSRF = 'X-XSRF-TOKEN';

/** Errore restituito dai servizi REST. */
export class ErroreApi extends Error {
  readonly stato: number;
  readonly codice: string;

  constructor(stato: number, codice: string, messaggio: string) {
    super(messaggio);
    this.name = 'ErroreApi';
    this.stato = stato;
    this.codice = codice;
  }
}

/** Dati aggiuntivi delle risposte 401. */
export interface NonAutenticato {
  modalita_identita: 'simulata' | 'reale';
  url_accesso: string | null;
}

type GestoreNonAutenticato = (dati: NonAutenticato) => void;

let gestoreNonAutenticato: GestoreNonAutenticato | null = null;

/** Registra l'azione da eseguire quando un servizio risponde 401. */
export function alNonAutenticato(gestore: GestoreNonAutenticato | null): void {
  gestoreNonAutenticato = gestore;
}

function leggiCookie(nome: string): string | null {
  const voci = document.cookie ? document.cookie.split('; ') : [];
  for (const voce of voci) {
    const separatore = voce.indexOf('=');
    if (separatore > 0 && decodeURIComponent(voce.slice(0, separatore)) === nome) {
      return decodeURIComponent(voce.slice(separatore + 1));
    }
  }
  return null;
}

async function corpoErrore(risposta: Response): Promise<Record<string, unknown>> {
  try {
    return (await risposta.json()) as Record<string, unknown>;
  } catch {
    return {};
  }
}

async function chiama<T>(percorso: string, opzioni: RequestInit = {}): Promise<T> {
  const metodo = (opzioni.method ?? 'GET').toUpperCase();
  const intestazioni = new Headers(opzioni.headers);
  intestazioni.set('Accept', 'application/json');
  if (metodo !== 'GET' && metodo !== 'HEAD') {
    const token = leggiCookie(COOKIE_CSRF);
    if (token) {
      intestazioni.set(INTESTAZIONE_CSRF, token);
    }
    if (opzioni.body !== undefined) {
      intestazioni.set('Content-Type', 'application/json');
    }
  }

  const risposta = await fetch(percorso, {
    ...opzioni,
    method: metodo,
    headers: intestazioni,
    credentials: 'same-origin',
  });

  if (risposta.status === 401) {
    const dati = await corpoErrore(risposta);
    if (gestoreNonAutenticato) {
      gestoreNonAutenticato({
        modalita_identita: (dati.modalita_identita as 'simulata' | 'reale') ?? 'simulata',
        url_accesso: (dati.url_accesso as string | null) ?? null,
      });
    }
    throw new ErroreApi(
      401,
      'non_autenticato',
      (dati.messaggio as string) ?? 'Accesso richiesto.',
    );
  }

  if (!risposta.ok) {
    const dati = await corpoErrore(risposta);
    throw new ErroreApi(
      risposta.status,
      (dati.codice as string) ?? 'errore',
      (dati.messaggio as string) ?? 'Operazione non riuscita. Riprova.',
    );
  }

  if (risposta.status === 204) {
    return undefined as T;
  }
  return (await risposta.json()) as T;
}

/** Richiesta GET. */
export function leggi<T>(percorso: string): Promise<T> {
  return chiama<T>(percorso);
}

/** Richiesta POST con corpo JSON facoltativo. */
export function invia<T>(percorso: string, corpo?: unknown): Promise<T> {
  return chiama<T>(percorso, {
    method: 'POST',
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
}
