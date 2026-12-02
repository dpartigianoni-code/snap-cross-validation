import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { impostaFetch, renderizza, rispostaJson } from '../test/aiuti';
import { PaginaPrenotazione } from './PaginaPrenotazione';

const IDENTITA_CLIENTE = {
  nome: 'Giulia Rossi',
  email: 'giulia.rossi@example.it',
  cellulare: '+393351234567',
  ruolo: 'cliente',
  simulata: true,
};

const CAMPI = [{ id: 1, nome: 'Tennis 1', tipo: 'tennis' }];

const PERCORSO = '/prenota?campo_id=1&data=2026-10-20&ora=18';

function rispondi(url: string, metodo: string) {
  if (url.startsWith('/api/identita')) {
    return rispostaJson(IDENTITA_CLIENTE);
  }
  if (url.startsWith('/api/campi')) {
    return rispostaJson(CAMPI);
  }
  if (url === '/api/prenotazioni' && metodo === 'POST') {
    return rispostaJson(
      {
        id: 7,
        codice_prenotazione: 'ABCDE-FGHJK',
        campo_id: 1,
        campo_nome: 'Tennis 1',
        data: '2026-10-20',
        ora_inizio: 18,
        prezzo_centesimi: 1440,
      },
      201,
    );
  }
  return undefined;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('modulo di prenotazione', () => {
  it('mostra nome ed email del profilo, il turno scelto e il prezzo con maggiorazione serale', async () => {
    impostaFetch(rispondi);
    renderizza(<PaginaPrenotazione />, PERCORSO);

    expect(await screen.findByText('Tennis 1')).toBeInTheDocument();
    expect(screen.getByText('Giulia Rossi')).toBeInTheDocument();
    expect(screen.getByText('giulia.rossi@example.it')).toBeInTheDocument();
    expect(screen.getByText('18:00-19:00')).toBeInTheDocument();
    expect(screen.getByText(/14,40/)).toBeInTheDocument();
  });

  it('precompila il cellulare del profilo e lo associa alla sua etichetta', async () => {
    impostaFetch(rispondi);
    renderizza(<PaginaPrenotazione />, PERCORSO);

    const cellulare = await screen.findByLabelText('Cellulare');
    expect(cellulare).toHaveValue('+393351234567');
  });

  it('non preseleziona il consenso e non invia il modulo senza consenso', async () => {
    const chiamate = impostaFetch(rispondi);
    renderizza(<PaginaPrenotazione />, PERCORSO);

    const consenso = await screen.findByLabelText(/informativa privacy/i);
    expect(consenso).not.toBeChecked();

    await userEvent.click(screen.getByRole('button', { name: 'Prenota' }));

    expect(await screen.findByText(/Devi accettare l’informativa privacy/i)).toBeInTheDocument();
    expect(chiamate.some((chiamata) => chiamata.url === '/api/prenotazioni')).toBe(false);
  });

  it('segnala un cellulare non valido senza chiamare il servizio', async () => {
    const chiamate = impostaFetch(rispondi);
    renderizza(<PaginaPrenotazione />, PERCORSO);

    const cellulare = await screen.findByLabelText('Cellulare');
    await userEvent.clear(cellulare);
    await userEvent.type(cellulare, '3351234567');
    await userEvent.click(screen.getByLabelText(/informativa privacy/i));
    await userEvent.click(screen.getByRole('button', { name: 'Prenota' }));

    expect(await screen.findByText(/inizia con \+39/i)).toBeInTheDocument();
    expect(chiamate.some((chiamata) => chiamata.url === '/api/prenotazioni')).toBe(false);
  });

  it('crea la prenotazione con i dati del modulo e il consenso', async () => {
    const chiamate = impostaFetch(rispondi);
    renderizza(<PaginaPrenotazione />, PERCORSO);

    await userEvent.click(await screen.findByLabelText(/informativa privacy/i));
    await userEvent.click(screen.getByRole('button', { name: 'Prenota' }));

    await waitFor(() => {
      const creazione = chiamate.find((chiamata) => chiamata.url === '/api/prenotazioni');
      expect(creazione).toBeDefined();
      expect(creazione?.metodo).toBe('POST');
      expect(creazione?.corpo).toEqual({
        campo_id: 1,
        data: '2026-10-20',
        ora_inizio: 18,
        cellulare: '+393351234567',
        consenso_privacy: true,
      });
    });
  });
});
