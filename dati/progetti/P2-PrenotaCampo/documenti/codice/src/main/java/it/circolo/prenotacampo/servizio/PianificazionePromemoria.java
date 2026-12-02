package it.circolo.prenotacampo.servizio;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Elaborazione oraria automatica dei promemoria, senza intervento del gestore. La stessa
 * elaborazione si può avviare una sola volta da riga di comando con l'argomento --promemoria.
 */
@Component
@ConditionalOnProperty(
    name = "app.promemoria.pianificato",
    havingValue = "true",
    matchIfMissing = true)
public class PianificazionePromemoria {

  private static final Logger log = LoggerFactory.getLogger(PianificazionePromemoria.class);

  private final ServizioPromemoria servizio;

  public PianificazionePromemoria(ServizioPromemoria servizio) {
    this.servizio = servizio;
  }

  /** Controllo ogni ora, all'inizio dell'ora, in ora italiana. */
  @Scheduled(cron = "0 0 * * * *", zone = "Europe/Rome")
  public void ogniOra() {
    try {
      servizio.esegui();
    } catch (RuntimeException e) {
      log.error("Elaborazione oraria dei promemoria non riuscita.", e);
    }
  }
}
