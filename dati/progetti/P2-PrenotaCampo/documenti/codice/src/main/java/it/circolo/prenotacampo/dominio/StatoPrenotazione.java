package it.circolo.prenotacampo.dominio;

/** Stato di una prenotazione. */
public enum StatoPrenotazione {
  /** Prenotazione valida. */
  confermata,
  /** Prenotazione annullata dal cliente o dal gestore. */
  annullata
}
