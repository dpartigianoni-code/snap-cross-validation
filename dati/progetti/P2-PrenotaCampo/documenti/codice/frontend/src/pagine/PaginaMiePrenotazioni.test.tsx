import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { impostaFetch, renderizza, rispostaJson } from '../test/aiuti';
import { PaginaMiePrenotazioni } from './PaginaMiePrenotazioni';

const IDENTITA_CLIENTE = {
  nome: 'Giulia Rossi',
  email: 'giulia.rossi@example.it',
  cellulare: '+393351234567',
  ruolo: 'cliente',
  simulata: true,
};

const CON_PENALE = {
  id: 11,
  data: '2026-10-12',
  ora_inizio: 18,
  campo_id: 1,
  campo_nome: 'Tennis 1',
  codice_prenotazione: 'ABCDE-FGHJK',
  prezzo_centesimi: 1440,
  penale_centesimi: 0,
  stato: 'confermata',
  motivo_annullamento: null,
  annullabile: true,
  penale_prevista_centesimi: 720,
};

const SENZA_PENALE = {
  ...CON_PENALE,
  id: 12,
  data: '2026-10-25',
  ora_inizio: 9,
  codice_prenotazione: 'KLMNP-QRSTU',
  prezzo_centesimi: 1200,
  penale_prevista_centesimi: 0,
};

function rispondi(elenco: unknown[]) {
  return (url: string, metodo: string) => {
    if (url.startsWith('/api/identita')) {
      return rispostaJson(IDENTITA_CLIENTE);
    }
    if (url === '/api/mie-prenotazioni') {
      return rispostaJson(elenco);
    }
    if (url.endsWith('/annullamento') && metodo === 'POST') {
      const conPenale = url.includes('/11/');
      return rispostaJson({
        id: conPenale ? 11 : 12,
        stato: 'annullata',
        motivo_annullamento: 'cliente',
        penale_centesimi: conPenale ? 720 : 0,
      });
    }
    return undefined;
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('le mie prenotazioni', () => {
  it('mostra data, ora, campo, codice, prezzo, penale e stato', async () => {
    impostaFetch(rispondi([CON_PENALE, SENZA_PENALE]));
    renderizza(<PaginaMiePrenotazioni />, '/mie-prenotazioni');

    expect(await screen.findByText('ABCDE-FGHJK')).toBeInTheDocument();
    expect(screen.getByText('12/10/2026')).toBeInTheDocument();
    expect(screen.getByText('18:00-19:00')).toBeInTheDocument();
    expect(screen.getAllByText('Tennis 1')).toHaveLength(2);
    expect(screen.getByText(/14,40/)).toBeInTheDocument();
    expect(screen.getAllByText('Confermata')).toHaveLength(2);
  });

  it('chiede conferma mostrando l importo della penale prima di annullare', async () => {
    const chiamate = impostaFetch(rispondi([CON_PENALE]));
    renderizza(<PaginaMiePrenotazioni />, '/mie-prenotazioni');

    await userEvent.click(await screen.findByRole('button', { name: /Annulla la prenotazione/i }));

    expect(await screen.findByText(/è prevista una penale di/i)).toBeInTheDocument();
    expect(screen.getByText(/7,20/)).toBeInTheDocument();
    expect(chiamate.some((chiamata) => chiamata.metodo === 'POST')).toBe(false);

    const spiegazione = screen.getByRole('button', { name: /Come funziona la penale/i });
    await userEvent.click(spiegazione);
    expect(screen.getByText(/La penale si paga in sede/i)).toBeVisible();

    await userEvent.click(
      screen.getByRole('button', { name: /Annulla la prenotazione e accetta la penale/i }),
    );

    await waitFor(() => {
      expect(
        chiamate.some(
          (chiamata) =>
            chiamata.metodo === 'POST' && chiamata.url === '/api/mie-prenotazioni/11/annullamento',
        ),
      ).toBe(true);
    });
  });

  it('annulla subito la prenotazione senza penale', async () => {
    const chiamate = impostaFetch(rispondi([SENZA_PENALE]));
    renderizza(<PaginaMiePrenotazioni />, '/mie-prenotazioni');

    await userEvent.click(await screen.findByRole('button', { name: /Annulla la prenotazione/i }));

    await waitFor(() => {
      expect(
        chiamate.some(
          (chiamata) =>
            chiamata.metodo === 'POST' && chiamata.url === '/api/mie-prenotazioni/12/annullamento',
        ),
      ).toBe(true);
    });
    expect(await screen.findByText(/annullata senza penale/i)).toBeInTheDocument();
  });
});
