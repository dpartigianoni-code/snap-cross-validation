package it.circolo.prenotacampo.identita;

import it.circolo.prenotacampo.configurazione.ProprietaApplicazione;
import it.circolo.prenotacampo.configurazione.ProprietaApplicazione.Modalita;
import it.circolo.prenotacampo.configurazione.ProprietaApplicazione.UtenteFittizio;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Optional;
import org.springframework.stereotype.Component;

/**
 * Identita basata sulla configurazione dell'applicazione.
 *
 * <p>In modalita simulata l'utente corrente e' uno dei due utenti fittizi definiti nella
 * configurazione; la scelta e' conservata nella sessione del server. In modalita reale l'accesso
 * avviene sul sito del circolo: il collegamento non fa parte di questo rilascio, quindi non esiste
 * alcun utente corrente e i servizi rispondono 401, cosi' che il frontend reindirizzi alla pagina
 * di accesso del sito del circolo.
 */
@Component
public class FornitoreIdentitaConfigurata implements FornitoreIdentita {

  /** Nome dell'attributo di sessione che conserva il ruolo scelto con "Accedi come". */
  static final String ATTRIBUTO_SESSIONE = "ruolo_simulato";

  private final ProprietaApplicazione proprieta;

  public FornitoreIdentitaConfigurata(ProprietaApplicazione proprieta) {
    this.proprieta = proprieta;
  }

  @Override
  public Optional<Identita> utenteCorrente(HttpServletRequest richiesta) {
    if (!simulata()) {
      return Optional.empty();
    }
    HttpSession sessione = richiesta.getSession(false);
    if (sessione == null) {
      return Optional.empty();
    }
    Object ruolo = sessione.getAttribute(ATTRIBUTO_SESSIONE);
    if (!(ruolo instanceof Ruolo ruoloScelto)) {
      return Optional.empty();
    }
    return Optional.of(utenteFittizio(ruoloScelto));
  }

  /**
   * Registra nella sessione il ruolo scelto con il comando di test "Accedi come".
   *
   * @param ruolo ruolo da assumere
   * @param richiesta richiesta HTTP in corso
   * @return l'utente corrispondente
   */
  public Identita accediCome(Ruolo ruolo, HttpServletRequest richiesta) {
    Identita utente = utenteFittizio(ruolo);
    HttpSession precedente = richiesta.getSession(false);
    if (precedente != null) {
      // Cambio di utente: la sessione precedente viene sostituita.
      precedente.invalidate();
    }
    richiesta.getSession(true).setAttribute(ATTRIBUTO_SESSIONE, ruolo);
    return utente;
  }

  @Override
  public boolean simulata() {
    return proprieta.identita().modalita() == Modalita.simulata;
  }

  @Override
  public String urlAccesso() {
    return proprieta.identita().urlAccesso();
  }

  private Identita utenteFittizio(Ruolo ruolo) {
    UtenteFittizio dati =
        switch (ruolo) {
          case cliente -> proprieta.identita().cliente();
          case gestore -> proprieta.identita().gestore();
        };
    if (dati == null) {
      throw new IllegalStateException(
          "Utente fittizio non configurato per il ruolo " + ruolo.name());
    }
    return new Identita(dati.id(), dati.nome(), dati.email(), dati.cellulare(), ruolo);
  }
}
