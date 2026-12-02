package it.circolo.prenotacampo.identita;

import jakarta.servlet.http.HttpServletRequest;
import java.util.Optional;

/**
 * Unica interfaccia di identita usata dal backend.
 *
 * <p>In questo rilascio esiste solo l'implementazione simulata. Un'implementazione OpenID Connect
 * verso il sito del circolo puo' sostituirla senza modifiche al resto del codice.
 */
public interface FornitoreIdentita {

  /**
   * Utente corrente della richiesta.
   *
   * @param richiesta richiesta HTTP in corso
   * @return l'utente, oppure vuoto se nessun utente ha fatto l'accesso
   */
  Optional<Identita> utenteCorrente(HttpServletRequest richiesta);

  /** Indica se l'identita e' simulata (comando di test "Accedi come" disponibile). */
  boolean simulata();

  /** Indirizzo della pagina di accesso del sito del circolo. */
  String urlAccesso();
}
