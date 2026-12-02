import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { impostaFetch, renderizza, rispostaJson } from '../test/aiuti';
import { PaginaGestore } from './PaginaGestore';

const IDENTITA_GESTORE = {
  nome: 'Marco Bianchi',
  email: 'marco.bianchi@example.it',
  cellulare: null,
  ruolo: 'gestore',
  simulata: true,
};

const RIGA_FUTURA = {
  id: 21,
  data: '2026-10-25',
  ora_inizio: 18,
  campo_nome: 'Padel 1',
  codice_prenotazione: 'ABCDE-FGHJK',
  nome_cliente: 'Giulia Rossi',
  email_cliente: 'giulia.rossi@example.it',
  cellulare_cliente: '+393351234567',
  prezzo_centesimi: 1920,
  penale_centesimi: 0,
  stato: 'confermata',
  motivo_annullamento: null,
  annullabile: true,
  cliente_non_presentato_ammesso: false,
};

const RIGA_INIZIATA = {
  ...RIGA_FUTURA,
  id: 22,
  data: '2026-10-11',
  codice_prenotazione: 'KLMNP-QRSTU',
  cliente_non_presentato_ammesso: true,
};

function rispondi(elenco: unknown[]) {
  return (url: string, metodo: string, corpo: unknown) => {
    if (url.startsWith('/api/identita')) {
      return rispostaJson(IDENTITA_GESTORE);
    }
    if (url.startsWith('/api/gestore/prenotazioni?')) {
      return rispostaJson(elenco);
    }
    if (url.endsWith('/annullamento') && metodo === 'POST') {
      const motivo = (corpo as { motivo: string }).motivo;
      return rispostaJson({
        id: 21,
        stato: 'annullata',
        motivo_annullamento: motivo,
        penale_centesimi: motivo === 'cliente_non_presentato' ? 960 : 0,
      });
    }
    return undefined;
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('elenco del gestore', () => {
  it('mostra tutte le colonne previste e il collegamento per il file Excel', async () => {
    impostaFetch(rispondi([RIGA_FUTURA]));
    renderizza(<PaginaGestore />, '/gestore');

    expect(await screen.findByText('ABCDE-FGHJK')).toBeInTheDocument();
    expect(screen.getByText('Giulia Rossi')).toBeInTheDocument();
    expect(screen.getByText('giulia.rossi@example.it')).toBeInTheDocument();
    expect(screen.getByText('+393351234567')).toBeInTheDocument();
    expect(screen.getByText('Padel 1')).toBeInTheDocument();
    expect(screen.getByText(/19,20/)).toBeInTheDocument();

    const scarica = screen.getByRole('link', { name: 'Scarica in Excel' });
    expect(scarica.getAttribute('href')).toContain('/api/gestore/prenotazioni.xlsx?dal=');
  });

  it('usa come intervallo predefinito da oggi a sette giorni dopo', async () => {
    const chiamate = impostaFetch(rispondi([RIGA_FUTURA]));
    renderizza(<PaginaGestore />, '/gestore');
    await screen.findByText('ABCDE-FGHJK');

    const elenco = chiamate.find((chiamata) =>
      chiamata.url.startsWith('/api/gestore/prenotazioni?'),
    );
    const parametri = new URLSearchParams(elenco?.url.split('?')[1] ?? '');
    const dal = parametri.get('dal') ?? '';
    const al = parametri.get('al') ?? '';
    expect(dal).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    const differenza =
      (Date.parse(`${al}T00:00:00Z`) - Date.parse(`${dal}T00:00:00Z`)) / 86_400_000;
    expect(differenza).toBe(7);
  });

  it('permette "cliente non presentato" solo dall inizio del turno in poi', async () => {
    impostaFetch(rispondi([RIGA_FUTURA, RIGA_INIZIATA]));
    renderizza(<PaginaGestore />, '/gestore');

    const pulsanti = await screen.findAllByRole('button', { name: /Annulla la prenotazione/i });
    await userEvent.click(pulsanti[0]);

    expect(screen.getByLabelText(/Cliente non presentato/i)).toBeDisabled();
    expect(screen.getByLabelText(/Annullata dal gestore/i)).toBeEnabled();

    await userEvent.click(screen.getByRole('button', { name: /Chiudi senza annullare/i }));
    await userEvent.click(pulsanti[1]);
    expect(screen.getByLabelText(/Cliente non presentato/i)).toBeEnabled();
  });

  it('annulla con il motivo scelto dal gestore', async () => {
    const chiamate = impostaFetch(rispondi([RIGA_FUTURA]));
    renderizza(<PaginaGestore />, '/gestore');

    await userEvent.click(await screen.findByRole('button', { name: /Annulla la prenotazione/i }));
    await userEvent.click(screen.getByLabelText(/Annullata dal gestore/i));
    await userEvent.click(screen.getByRole('button', { name: /Conferma l.annullamento/i }));

    await waitFor(() => {
      const annullamento = chiamate.find((chiamata) => chiamata.metodo === 'POST');
      expect(annullamento?.url).toBe('/api/gestore/prenotazioni/21/annullamento');
      expect(annullamento?.corpo).toEqual({ motivo: 'gestore' });
    });
    expect(await screen.findByText(/annullata senza penale/i)).toBeInTheDocument();
  });
});
