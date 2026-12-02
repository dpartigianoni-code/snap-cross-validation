/** Tipi dei dati scambiati con i servizi REST. */

export type Ruolo = 'cliente' | 'gestore';

export type StatoPrenotazione = 'confermata' | 'annullata';

export type MotivoAnnullamento = 'cliente' | 'cliente_non_presentato' | 'gestore';

export type TipoCampo = 'tennis' | 'padel';

export type StatoTurno = 'libero' | 'occupato' | 'passato';

export interface Identita {
  nome: string;
  email: string;
  cellulare: string | null;
  ruolo: Ruolo;
  simulata: boolean;
}

export interface Campo {
  id: number;
  nome: string;
  tipo: TipoCampo;
}

export interface TurnoCalendario {
  data: string;
  ora_inizio: number;
  stato: StatoTurno;
  prezzo_centesimi: number;
}

export interface RichiestaPrenotazione {
  campo_id: number;
  data: string;
  ora_inizio: number;
  cellulare: string;
  consenso_privacy: boolean;
}

export interface RispostaPrenotazione {
  id: number;
  codice_prenotazione: string;
  campo_id: number;
  campo_nome: string;
  data: string;
  ora_inizio: number;
  prezzo_centesimi: number;
}

export interface MiaPrenotazione {
  id: number;
  data: string;
  ora_inizio: number;
  campo_id: number;
  campo_nome: string;
  codice_prenotazione: string;
  prezzo_centesimi: number;
  penale_centesimi: number;
  stato: StatoPrenotazione;
  motivo_annullamento: MotivoAnnullamento | null;
  annullabile: boolean;
  penale_prevista_centesimi: number | null;
}

export interface PrenotazioneGestore {
  id: number;
  data: string;
  ora_inizio: number;
  campo_nome: string;
  codice_prenotazione: string;
  nome_cliente: string;
  email_cliente: string;
  cellulare_cliente: string;
  prezzo_centesimi: number;
  penale_centesimi: number;
  stato: StatoPrenotazione;
  motivo_annullamento: MotivoAnnullamento | null;
  annullabile: boolean;
  cliente_non_presentato_ammesso: boolean;
}

export interface RispostaAnnullamento {
  id: number;
  stato: StatoPrenotazione;
  motivo_annullamento: MotivoAnnullamento | null;
  penale_centesimi: number;
}
