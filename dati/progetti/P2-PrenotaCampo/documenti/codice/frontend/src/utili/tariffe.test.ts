import { describe, expect, it } from 'vitest';
import { CELLULARE, normalizzaCellulare, prezzoCentesimi } from './tariffe';

describe('tariffe mostrate nel modulo', () => {
  it('applica le tariffe orarie fisse', () => {
    expect(prezzoCentesimi('tennis', 8)).toBe(1200);
    expect(prezzoCentesimi('padel', 17)).toBe(1600);
  });

  it('applica la maggiorazione serale dalle 18:00', () => {
    expect(prezzoCentesimi('tennis', 18)).toBe(1440);
    expect(prezzoCentesimi('padel', 21)).toBe(1920);
  });
});

describe('numero di cellulare', () => {
  it('accetta il prefisso +39 con 9 o 10 cifre', () => {
    expect(CELLULARE.test('+39335123456')).toBe(true);
    expect(CELLULARE.test('+393351234567')).toBe(true);
  });

  it('rifiuta i numeri senza prefisso o con cifre errate', () => {
    expect(CELLULARE.test('3351234567')).toBe(false);
    expect(CELLULARE.test('+3933512345')).toBe(false);
    expect(CELLULARE.test('+3933512345678')).toBe(false);
  });

  it('toglie spazi e separatori e accetta il prefisso 0039', () => {
    expect(normalizzaCellulare(' +39 335 123 4567 ')).toBe('+393351234567');
    expect(normalizzaCellulare('0039-335.1234567')).toBe('+393351234567');
  });
});
