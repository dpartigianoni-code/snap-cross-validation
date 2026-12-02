import { describe, expect, it } from 'vitest';
import { aggiungiGiorni, dataBreve, descrizioneMotivo, euro, ora, turno } from './formato';

describe('formattazione in italiano', () => {
  it('scrive gli importi in euro con due decimali', () => {
    expect(euro(1200).replace(/ /g, ' ')).toBe('12,00 €');
    expect(euro(1440).replace(/ /g, ' ')).toBe('14,40 €');
    expect(euro(0).replace(/ /g, ' ')).toBe('0,00 €');
  });

  it('scrive le date in formato italiano senza usare il fuso del dispositivo', () => {
    expect(dataBreve('2026-10-12')).toBe('12/10/2026');
    expect(dataBreve('2027-01-01')).toBe('01/01/2027');
  });

  it('scrive i turni come intervallo di un ora', () => {
    expect(turno(8)).toBe('08:00-09:00');
    expect(turno(21)).toBe('21:00-22:00');
    expect(ora(18)).toBe('18:00');
  });

  it('somma e sottrae giorni attraversando i cambi di mese e di anno', () => {
    expect(aggiungiGiorni('2026-10-29', 7)).toBe('2026-11-05');
    expect(aggiungiGiorni('2027-01-02', -7)).toBe('2026-12-26');
    expect(aggiungiGiorni('2026-03-28', 1)).toBe('2026-03-29');
  });

  it('descrive i motivi di annullamento', () => {
    expect(descrizioneMotivo('cliente')).toBe('Annullata dal cliente');
    expect(descrizioneMotivo('cliente_non_presentato')).toBe('Cliente non presentato');
    expect(descrizioneMotivo('gestore')).toBe('Annullata dal gestore');
    expect(descrizioneMotivo(null)).toBe('');
  });
});
