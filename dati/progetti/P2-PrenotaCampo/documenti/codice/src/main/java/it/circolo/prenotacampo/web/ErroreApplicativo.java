package it.circolo.prenotacampo.web;

import org.springframework.http.HttpStatus;

/** Errore previsto dalle regole dell'applicazione, tradotto in una risposta JSON {codice, messaggio}. */
public class ErroreApplicativo extends RuntimeException {

  private static final long serialVersionUID = 1L;

  private final HttpStatus stato;
  private final String codice;

  public ErroreApplicativo(HttpStatus stato, String codice, String messaggio) {
    super(messaggio);
    this.stato = stato;
    this.codice = codice;
  }

  /** Stato HTTP della risposta. */
  public HttpStatus stato() {
    return stato;
  }

  /** Codice stabile dell'errore. */
  public String codice() {
    return codice;
  }

  /** Corpo JSON della risposta. */
  public Errore corpo() {
    return new Errore(codice, getMessage());
  }

  /** Richiesta non valida (400). */
  public static ErroreApplicativo nonValida(String codice, String messaggio) {
    return new ErroreApplicativo(HttpStatus.BAD_REQUEST, codice, messaggio);
  }

  /** Operazione non consentita al ruolo corrente (403). */
  public static ErroreApplicativo vietata(String codice, String messaggio) {
    return new ErroreApplicativo(HttpStatus.FORBIDDEN, codice, messaggio);
  }

  /** Risorsa inesistente o non appartenente all'utente (404). */
  public static ErroreApplicativo nonTrovata(String codice, String messaggio) {
    return new ErroreApplicativo(HttpStatus.NOT_FOUND, codice, messaggio);
  }

  /** Stato incompatibile con l'operazione richiesta (409). */
  public static ErroreApplicativo conflitto(String codice, String messaggio) {
    return new ErroreApplicativo(HttpStatus.CONFLICT, codice, messaggio);
  }
}
