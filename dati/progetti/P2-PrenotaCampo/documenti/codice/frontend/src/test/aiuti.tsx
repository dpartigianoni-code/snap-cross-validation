import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { FornitoreIdentita } from '../contesto/ContestoIdentita';

/** Chiamata registrata dal finto fetch. */
export interface ChiamataRegistrata {
  url: string;
  metodo: string;
  corpo: unknown;
}

/** Risposta JSON pronta per il finto fetch. */
export function rispostaJson(dati: unknown, stato = 200): Response {
  return new Response(JSON.stringify(dati), {
    status: stato,
    headers: { 'Content-Type': 'application/json' },
  });
}

/**
 * Sostituisce fetch con una funzione che risponde in base al percorso richiesto e registra le
 * chiamate effettuate.
 */
export function impostaFetch(
  risposte: (url: string, metodo: string, corpo: unknown) => Response | undefined,
): ChiamataRegistrata[] {
  const chiamate: ChiamataRegistrata[] = [];
  document.cookie = 'XSRF-TOKEN=token-di-prova';
  vi.stubGlobal(
    'fetch',
    vi.fn((risorsa: RequestInfo | URL, opzioni?: RequestInit) => {
      const url = String(risorsa);
      const metodo = (opzioni?.method ?? 'GET').toUpperCase();
      const corpo =
        typeof opzioni?.body === 'string' ? (JSON.parse(opzioni.body) as unknown) : undefined;
      chiamate.push({ url, metodo, corpo });
      const risposta = risposte(url, metodo, corpo);
      if (risposta) {
        return Promise.resolve(risposta);
      }
      return Promise.resolve(rispostaJson({ codice: 'non_trovato', messaggio: 'Non trovato.' }, 404));
    }),
  );
  return chiamate;
}

/** Renderizza un componente dentro il router e il fornitore di identita. */
export function renderizza(elemento: ReactElement, percorso = '/') {
  return render(
    <MemoryRouter initialEntries={[percorso]}>
      <FornitoreIdentita>{elemento}</FornitoreIdentita>
    </MemoryRouter>,
  );
}
