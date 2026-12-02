package it.circolo.prenotacampo.persistenza;

/** Il codice di prenotazione generato era gia' presente: va generato di nuovo. */
public class CodiceGiaUsatoException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public CodiceGiaUsatoException(String messaggio, Throwable causa) {
    super(messaggio, causa);
  }
}
