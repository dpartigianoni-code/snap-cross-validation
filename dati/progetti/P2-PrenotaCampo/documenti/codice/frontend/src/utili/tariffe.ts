import type { TipoCampo } from '../api/tipi';

/** Tariffe orarie fisse, in centesimi. */
export const TARIFFE: Record<TipoCampo, number> = { tennis: 1200, padel: 1600 };

/** Ora da cui si applica la maggiorazione serale. */
export const ORA_MAGGIORAZIONE = 18;

/** Maggiorazione serale applicata ai turni che iniziano alle 18:00 o dopo. */
export const MAGGIORAZIONE = 0.2;

/**
 * Prezzo del turno in centesimi, usato solo per mostrare l'importo prima dell'invio del modulo:
 * il prezzo registrato è sempre quello calcolato dal server.
 */
export function prezzoCentesimi(tipo: TipoCampo, oraInizio: number): number {
  const base = TARIFFE[tipo];
  if (oraInizio >= ORA_MAGGIORAZIONE) {
    return Math.round(base * (1 + MAGGIORAZIONE));
  }
  return base;
}

/** Espressione del numero di cellulare accettato: prefisso +39 e 9 o 10 cifre. */
export const CELLULARE = /^\+39\d{9,10}$/;

/** Normalizza il numero di cellulare togliendo spazi e separatori. */
export function normalizzaCellulare(valore: string): string {
  const pulito = valore.replace(/[\s./()-]/g, '');
  return pulito.startsWith('0039') ? `+39${pulito.slice(4)}` : pulito;
}
