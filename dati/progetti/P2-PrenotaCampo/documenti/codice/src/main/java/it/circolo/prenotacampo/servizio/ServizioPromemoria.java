package it.circolo.prenotacampo.servizio;

import it.circolo.prenotacampo.dominio.Campo;
import it.circolo.prenotacampo.dominio.OrarioItalia;
import it.circolo.prenotacampo.dominio.Prenotazione;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import it.circolo.prenotacampo.dominio.SelezionePromemoria;
import it.circolo.prenotacampo.email.ServizioEmail;
import it.circolo.prenotacampo.persistenza.CampoRepository;
import it.circolo.prenotacampo.persistenza.PrenotazioneRepository;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

/**
 * Elaborazione dei promemoria.
 *
 * <p>A ogni esecuzione si scelgono le prenotazioni confermate, non ancora avvisate, il cui turno
 * inizia fra 23 e 24 ore e che sono state create almeno 24 ore prima dell'inizio del turno. Per
 * ciascuna si imposta subito "promemoria inviato" e poi si invia l'email, con un solo tentativo:
 * esecuzioni ripetute non inviano doppioni.
 */
@Service
public class ServizioPromemoria {

  private static final Logger log = LoggerFactory.getLogger(ServizioPromemoria.class);

  private final PrenotazioneRepository prenotazioni;
  private final CampoRepository campi;
  private final ServizioEmail email;
  private final Clock orologio;

  public ServizioPromemoria(
      PrenotazioneRepository prenotazioni,
      CampoRepository campi,
      ServizioEmail email,
      Clock orologio) {
    this.prenotazioni = prenotazioni;
    this.campi = campi;
    this.email = email;
    this.orologio = orologio;
  }

  /**
   * Esegue una volta l'elaborazione dei promemoria.
   *
   * @return numero di promemoria elaborati
   */
  public int esegui() {
    Instant adesso = orologio.instant();
    LocalDate dal =
        LocalDate.ofInstant(adesso.plus(SelezionePromemoria.ANTICIPO_MINIMO), OrarioItalia.ZONA);
    LocalDate al =
        LocalDate.ofInstant(adesso.plus(SelezionePromemoria.ANTICIPO_MASSIMO), OrarioItalia.ZONA);
    List<Prenotazione> candidate = prenotazioni.candidatePromemoria(dal, al);
    List<Prenotazione> daAvvisare = SelezionePromemoria.daAvvisare(adesso, candidate);
    if (daAvvisare.isEmpty()) {
      log.info("Promemoria: nessuna prenotazione da avvisare ({} candidate).", candidate.size());
      return 0;
    }
    Map<Long, Campo> perId =
        campi.tutti().stream().collect(Collectors.toMap(Campo::id, Function.identity()));
    int elaborati = 0;
    for (Prenotazione prenotazione : daAvvisare) {
      if (!prenotazioni.segnaPromemoriaInviato(prenotazione.id())) {
        continue;
      }
      elaborati++;
      email.inviaPromemoria(
          new PrenotazioneConCampo(prenotazione, perId.get(prenotazione.campoId())));
    }
    log.info("Promemoria: {} prenotazioni avvisate su {} candidate.", elaborati, candidate.size());
    return elaborati;
  }
}
