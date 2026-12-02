package it.circolo.prenotacampo.web;

/**
 * Corpo JSON delle risposte 401: oltre a codice e messaggio indica al frontend come procedere, cioe'
 * se mostrare il comando di test "Accedi come" (identita simulata) oppure reindirizzare alla pagina
 * di accesso del sito del circolo.
 *
 * @param codice codice stabile dell'errore
 * @param messaggio messaggio in italiano
 * @param modalitaIdentita "simulata" oppure "reale"
 * @param urlAccesso indirizzo della pagina di accesso del sito del circolo
 */
public record ErroreNonAutenticato(
    String codice, String messaggio, String modalitaIdentita, String urlAccesso) {

  /** Codice usato per tutte le risposte 401. */
  public static final String CODICE = "non_autenticato";

  /** Messaggio usato per tutte le risposte 401. */
  public static final String MESSAGGIO = "Accesso richiesto: effettua l'accesso per continuare.";
}
