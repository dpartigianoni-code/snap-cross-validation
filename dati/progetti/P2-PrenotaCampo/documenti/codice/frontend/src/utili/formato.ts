/**
 * Formattazione e calcoli sulle date.
 *
 * Le date arrivano dal server come AAAA-MM-GG e le ore come numeri interi, sempre in ora italiana:
 * qui non si usa mai il fuso del dispositivo per interpretarle.
 */

const EURO = new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' });

function aUtc(iso: string): Date {
  const [anno, mese, giorno] = iso.split('-').map(Number);
  return new Date(Date.UTC(anno, mese - 1, giorno));
}

/** Importo in euro, per esempio "14,40 €". */
export function euro(centesimi: number): string {
  return EURO.format(centesimi / 100);
}

/** Data in formato gg/mm/aaaa. */
export function dataBreve(iso: string): string {
  const [anno, mese, giorno] = iso.split('-');
  return `${giorno}/${mese}/${anno}`;
}

/** Data in formato esteso, per esempio "lunedì 12 ottobre 2026". */
export function dataLunga(iso: string): string {
  return new Intl.DateTimeFormat('it-IT', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(aUtc(iso));
}

/** Giorno della settimana abbreviato, per esempio "lun". */
export function giornoSettimana(iso: string): string {
  return new Intl.DateTimeFormat('it-IT', { weekday: 'short', timeZone: 'UTC' }).format(aUtc(iso));
}

/** Giorno e mese, per esempio "12/10". */
export function giornoMese(iso: string): string {
  const [, mese, giorno] = iso.split('-');
  return `${giorno}/${mese}`;
}

/** Intervallo del turno, per esempio "18:00-19:00". */
export function turno(oraInizio: number): string {
  return `${ora(oraInizio)}-${ora(oraInizio + 1)}`;
}

/** Ora in formato hh:00. */
export function ora(valore: number): string {
  return `${String(valore).padStart(2, '0')}:00`;
}

/** Data ottenuta aggiungendo (o togliendo) giorni a una data AAAA-MM-GG. */
export function aggiungiGiorni(iso: string, giorni: number): string {
  const data = aUtc(iso);
  data.setUTCDate(data.getUTCDate() + giorni);
  return data.toISOString().slice(0, 10);
}

/** Confronto fra date AAAA-MM-GG: negativo se la prima precede la seconda. */
export function confrontaDate(prima: string, seconda: string): number {
  return prima < seconda ? -1 : prima > seconda ? 1 : 0;
}

/** Data odierna in ora italiana, in formato AAAA-MM-GG. */
export function oggiItalia(): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Europe/Rome',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
}

/** Descrizione dello stato di una prenotazione. */
export function descrizioneStato(stato: 'confermata' | 'annullata'): string {
  return stato === 'confermata' ? 'Confermata' : 'Annullata';
}

/** Descrizione del motivo di annullamento. */
export function descrizioneMotivo(
  motivo: 'cliente' | 'cliente_non_presentato' | 'gestore' | null,
): string {
  switch (motivo) {
    case 'cliente':
      return 'Annullata dal cliente';
    case 'cliente_non_presentato':
      return 'Cliente non presentato';
    case 'gestore':
      return 'Annullata dal gestore';
    default:
      return '';
  }
}
