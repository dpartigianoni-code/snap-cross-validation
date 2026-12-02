package it.circolo.prenotacampo.persistenza;

/**
 * Il vincolo del database ha impedito una seconda prenotazione confermata sullo stesso campo, data
 * e ora: il turno non e' piu' disponibile.
 */
public class TurnoOccupatoException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public TurnoOccupatoException(String messaggio, Throwable causa) {
    super(messaggio, causa);
  }
}
