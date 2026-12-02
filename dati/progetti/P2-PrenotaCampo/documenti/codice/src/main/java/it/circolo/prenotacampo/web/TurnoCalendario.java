package it.circolo.prenotacampo.web;

import java.time.LocalDate;

/**
 * Turno mostrato nel calendario settimanale.
 *
 * @param data giorno del turno
 * @param oraInizio ora di inizio (8-21)
 * @param stato stato del turno
 * @param prezzoCentesimi prezzo del turno
 */
public record TurnoCalendario(
    LocalDate data, int oraInizio, StatoTurno stato, int prezzoCentesimi) {

  /** Stato di un turno nel calendario. */
  public enum StatoTurno {
    /** Prenotabile. */
    libero,
    /** Gia' prenotato da qualcuno. */
    occupato,
    /** Turno gia' iniziato: non prenotabile. */
    passato
  }
}
