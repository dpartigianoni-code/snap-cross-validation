import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { impostaFetch, renderizza, rispostaJson } from '../test/aiuti';
import { PaginaCalendario } from './PaginaCalendario';

const IDENTITA_CLIENTE = {
  nome: 'Giulia Rossi',
  email: 'giulia.rossi@example.it',
  cellulare: '+393351234567',
  ruolo: 'cliente',
  simulata: true,
};

const CAMPI = [{ id: 1, nome: 'Tennis 1', tipo: 'tennis' }];

const TURNI = [
  { data: '2026-10-12', ora_inizio: 8, stato: 'passato', prezzo_centesimi: 1200 },
  { data: '2026-10-12', ora_inizio: 9, stato: 'occupato', prezzo_centesimi: 1200 },
  { data: '2026-10-12', ora_inizio: 18, stato: 'libero', prezzo_centesimi: 1440 },
];

function rispondi(url: string) {
  if (url.startsWith('/api/identita')) {
    return rispostaJson(IDENTITA_CLIENTE);
  }
  if (url.startsWith('/api/campi')) {
    return rispostaJson(CAMPI);
  }
  if (url.startsWith('/api/calendario')) {
    return rispostaJson(TURNI);
  }
  return undefined;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('calendario settimanale', () => {
  it('mostra i turni liberi con il prezzo, quelli occupati e quelli passati', async () => {
    impostaFetch(rispondi);
    renderizza(<PaginaCalendario />);

    const collegamento = await screen.findByRole('link', { name: /Prenota Tennis 1/i });
    expect(collegamento).toHaveTextContent('14,40');
    expect(collegamento.getAttribute('href')).toContain('campo_id=1');
    expect(collegamento.getAttribute('href')).toContain('data=2026-10-12');
    expect(collegamento.getAttribute('href')).toContain('ora=18');

    expect(screen.getByText('Occupato')).toBeInTheDocument();
    expect(screen.getByText('Passato')).toBeInTheDocument();
  });

  it('spiega le tariffe con l icona di aiuto, azionabile da tastiera', async () => {
    impostaFetch(rispondi);
    renderizza(<PaginaCalendario />);
    await screen.findByRole('link', { name: /Prenota Tennis 1/i });

    const aiuto = screen.getByRole('button', { name: /Come si calcolano i prezzi/i });
    expect(aiuto).toHaveAttribute('aria-expanded', 'false');

    aiuto.focus();
    expect(aiuto).toHaveFocus();
    await userEvent.keyboard('{Enter}');

    expect(aiuto).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText(/maggiorazione serale del 20%/i)).toBeVisible();
  });

  it('richiede al servizio sette giorni a partire dal giorno scelto', async () => {
    const chiamate = impostaFetch(rispondi);
    renderizza(<PaginaCalendario />);
    await screen.findByRole('link', { name: /Prenota Tennis 1/i });

    await userEvent.click(screen.getByRole('button', { name: 'Settimana successiva' }));

    await waitFor(() => {
      expect(
        chiamate.some((chiamata) => chiamata.url === '/api/calendario?campo_id=1&dal=2026-10-19'),
      ).toBe(true);
    });
  });
});
