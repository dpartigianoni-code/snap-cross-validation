package it.circolo.prenotacampo.configurazione;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Configurazione dell'applicazione.
 *
 * @param identita identita degli utenti (SSO con il sito del circolo)
 * @param email modalita di invio dei messaggi
 * @param circolo dati del circolo mostrati nei documenti
 * @param promemoria elaborazione oraria dei promemoria
 */
@ConfigurationProperties(prefix = "app")
public record ProprietaApplicazione(
    Identita identita, Email email, Circolo circolo, Promemoria promemoria) {

  /** Modalita di riconoscimento dell'utente. */
  public enum Modalita {
    /** Utenti fittizi definiti nella configurazione (questo rilascio). */
    simulata,
    /** Collegamento reale al sito del circolo (non presente in questo rilascio). */
    reale
  }

  /**
   * @param modalita modalita attiva
   * @param urlAccesso indirizzo della pagina di accesso del sito del circolo
   * @param cliente utente fittizio con ruolo cliente
   * @param gestore utente fittizio con ruolo gestore
   */
  public record Identita(
      @DefaultValue("simulata") Modalita modalita,
      String urlAccesso,
      UtenteFittizio cliente,
      UtenteFittizio gestore) {}

  /**
   * @param id identificativo dell'utente sul sito del circolo
   * @param nome nome e cognome
   * @param email indirizzo di posta elettronica (gia' verificato dal sito del circolo)
   * @param cellulare numero di cellulare, facoltativo
   */
  public record UtenteFittizio(String id, String nome, String email, String cellulare) {}

  /**
   * @param mittente indirizzo mittente dei messaggi
   * @param cartella cartella in cui salvare i messaggi quando non e' configurato un server SMTP
   */
  public record Email(
      @DefaultValue("prenotazioni@circolo.example") String mittente,
      @DefaultValue("email") String cartella) {}

  /**
   * @param nome nome del circolo
   * @param indirizzo indirizzo della sede
   * @param urlPubblico indirizzo pubblico del servizio, usato nei messaggi
   */
  public record Circolo(
      @DefaultValue("Circolo Sportivo") String nome,
      @DefaultValue("") String indirizzo,
      @DefaultValue("http://localhost:8080") String urlPubblico) {}

  /**
   * @param pianificato se false l'elaborazione oraria automatica non viene registrata
   */
  public record Promemoria(@DefaultValue("true") boolean pianificato) {}
}
