package it.circolo.prenotacampo.servizio;

import it.circolo.prenotacampo.dominio.CalcoloPenale;
import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import it.circolo.prenotacampo.dominio.OrarioItalia;
import it.circolo.prenotacampo.dominio.Prenotazione;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import it.circolo.prenotacampo.dominio.StatoPrenotazione;
import it.circolo.prenotacampo.email.ServizioEmail;
import it.circolo.prenotacampo.persistenza.PrenotazioneRepository;
import it.circolo.prenotacampo.web.ErroreApplicativo;
import it.circolo.prenotacampo.web.PrenotazioneGestore;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Elenco delle prenotazioni e annullamento da parte del gestore. */
@Service
public class ServizioGestore {

  /** Numero di mesi passati consultabili. */
  public static final int MESI_CONSULTABILI = 6;

  /** Ampiezza predefinita dell'intervallo, in giorni oltre a oggi. */
  public static final int GIORNI_PREDEFINITI = 7;

  private final PrenotazioneRepository prenotazioni;
  private final ServizioEmail email;
  private final Clock orologio;

  public ServizioGestore(
      PrenotazioneRepository prenotazioni, ServizioEmail email, Clock orologio) {
    this.prenotazioni = prenotazioni;
    this.email = email;
    this.orologio = orologio;
  }

  /** Primo giorno dell'intervallo predefinito. */
  public LocalDate dalPredefinito() {
    return OrarioItalia.oggi(orologio);
  }

  /** Ultimo giorno dell'intervallo predefinito. */
  public LocalDate alPredefinito() {
    return OrarioItalia.oggi(orologio).plusDays(GIORNI_PREDEFINITI);
  }

  /**
   * Elenco delle prenotazioni in un intervallo di date, in ordine di data e ora crescenti.
   *
   * @param dal primo giorno incluso, non oltre sei mesi fa
   * @param al ultimo giorno incluso, non precedente a dal
   * @param stato stato richiesto, oppure null per tutte
   * @return righe dell'elenco
   */
  @Transactional(readOnly = true)
  public List<PrenotazioneGestore> elenco(LocalDate dal, LocalDate al, StatoPrenotazione stato) {
    LocalDate oggi = OrarioItalia.oggi(orologio);
    if (dal.isBefore(oggi.minusMonths(MESI_CONSULTABILI))) {
      throw ErroreApplicativo.nonValida(
          "intervallo_non_valido",
          "L'elenco può partire al massimo da " + MESI_CONSULTABILI + " mesi fa.");
    }
    if (dal.isAfter(al)) {
      throw ErroreApplicativo.nonValida(
          "intervallo_non_valido",
          "La data iniziale non può essere successiva a quella finale.");
    }
    Instant adesso = orologio.instant();
    return prenotazioni.perIntervallo(dal, al, stato).stream()
        .map(riga -> riga(riga, adesso))
        .toList();
  }

  /**
   * Annulla una prenotazione confermata scegliendo il motivo.
   *
   * @param id prenotazione
   * @param motivo "cliente_non_presentato" oppure "gestore"
   * @return prenotazione annullata
   */
  @Transactional
  public PrenotazioneConCampo annulla(long id, MotivoAnnullamento motivo) {
    if (motivo == MotivoAnnullamento.cliente) {
      throw ErroreApplicativo.nonValida(
          "motivo_non_valido",
          "Il motivo deve essere \"cliente non presentato\" oppure \"annullata dal gestore\".");
    }
    PrenotazioneConCampo riga =
        prenotazioni
            .perId(id)
            .orElseThrow(
                () ->
                    ErroreApplicativo.nonTrovata(
                        "prenotazione_non_trovata", "Prenotazione non trovata."));
    Prenotazione p = riga.prenotazione();
    if (p.stato() != StatoPrenotazione.confermata) {
      throw ErroreApplicativo.conflitto(
          "prenotazione_non_confermata", "La prenotazione non è confermata.");
    }
    Instant adesso = orologio.instant();
    if (motivo == MotivoAnnullamento.cliente_non_presentato
        && !CalcoloPenale.clienteNonPresentatoAmmesso(adesso, p.inizioTurno())) {
      throw ErroreApplicativo.conflitto(
          "motivo_non_ammesso",
          "Il motivo \"cliente non presentato\" è selezionabile solo dall'inizio del turno in poi.");
    }
    int penale = CalcoloPenale.penaleAnnullamentoGestore(motivo, p.prezzoCentesimi());
    if (!prenotazioni.annulla(id, motivo, penale, adesso)) {
      throw ErroreApplicativo.conflitto(
          "prenotazione_non_confermata", "La prenotazione non è più confermata.");
    }
    PrenotazioneConCampo annullata =
        prenotazioni
            .perId(id)
            .orElseThrow(() -> new IllegalStateException("Prenotazione annullata non trovata."));
    DopoCommit.esegui(() -> email.inviaAnnullamentoGestore(annullata));
    return annullata;
  }

  private PrenotazioneGestore riga(PrenotazioneConCampo riga, Instant adesso) {
    Prenotazione p = riga.prenotazione();
    boolean confermata = p.stato() == StatoPrenotazione.confermata;
    return new PrenotazioneGestore(
        p.id(),
        p.data(),
        p.oraInizio(),
        riga.campo().nome(),
        p.codicePrenotazione(),
        p.nomeCliente(),
        p.emailCliente(),
        p.cellulareCliente(),
        p.prezzoCentesimi(),
        p.penaleCentesimi(),
        p.stato(),
        p.motivoAnnullamento(),
        confermata,
        confermata && CalcoloPenale.clienteNonPresentatoAmmesso(adesso, p.inizioTurno()));
  }
}
