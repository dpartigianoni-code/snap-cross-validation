package it.circolo.prenotacampo.servizio;

import it.circolo.prenotacampo.dominio.CalcoloPenale;
import it.circolo.prenotacampo.dominio.CalcoloPenale.EsitoAnnullamentoCliente;
import it.circolo.prenotacampo.dominio.CalcoloPrezzo;
import it.circolo.prenotacampo.dominio.Campo;
import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import it.circolo.prenotacampo.dominio.OrarioItalia;
import it.circolo.prenotacampo.dominio.Prenotazione;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import it.circolo.prenotacampo.dominio.StatoPrenotazione;
import it.circolo.prenotacampo.email.ServizioEmail;
import it.circolo.prenotacampo.identita.Identita;
import it.circolo.prenotacampo.identita.Ruolo;
import it.circolo.prenotacampo.persistenza.CampoRepository;
import it.circolo.prenotacampo.persistenza.CodiceGiaUsatoException;
import it.circolo.prenotacampo.persistenza.PrenotazioneRepository;
import it.circolo.prenotacampo.web.ErroreApplicativo;
import it.circolo.prenotacampo.web.MiaPrenotazione;
import it.circolo.prenotacampo.web.RichiestaPrenotazione;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Prenotazione di un turno e annullamento da parte del cliente. */
@Service
public class ServizioPrenotazioni {

  /** Numero massimo di prenotazioni future confermate per cliente. */
  public static final int MAX_PRENOTAZIONI_FUTURE = 2;

  private static final Pattern CELLULARE = Pattern.compile("\\+39\\d{9,10}");
  private static final int TENTATIVI_CODICE = 5;

  private final PrenotazioneRepository prenotazioni;
  private final CampoRepository campi;
  private final GeneratoreCodice codici;
  private final ServizioEmail email;
  private final Clock orologio;

  public ServizioPrenotazioni(
      PrenotazioneRepository prenotazioni,
      CampoRepository campi,
      GeneratoreCodice codici,
      ServizioEmail email,
      Clock orologio) {
    this.prenotazioni = prenotazioni;
    this.campi = campi;
    this.codici = codici;
    this.email = email;
    this.orologio = orologio;
  }

  /**
   * Crea una prenotazione in un'unica transazione, applicando tutti i controlli previsti.
   *
   * @param utente cliente che prenota
   * @param richiesta dati del modulo
   * @return prenotazione creata
   */
  @Transactional
  public PrenotazioneConCampo crea(Identita utente, RichiestaPrenotazione richiesta) {
    if (utente.ruolo() != Ruolo.cliente) {
      throw ErroreApplicativo.vietata(
          "solo_cliente", "Solo i clienti possono prenotare un turno.");
    }
    if (!Boolean.TRUE.equals(richiesta.consensoPrivacy())) {
      throw ErroreApplicativo.nonValida(
          "consenso_privacy_mancante",
          "Devi accettare l'informativa privacy per poter prenotare.");
    }
    String cellulare = normalizzaCellulare(richiesta.cellulare());
    Campo campo =
        campi
            .perId(richiesta.campoId())
            .orElseThrow(
                () ->
                    ErroreApplicativo.nonTrovata(
                        "campo_non_trovato", "Il campo richiesto non esiste."));
    int oraInizio = richiesta.oraInizio();
    if (!OrarioItalia.oraValida(oraInizio)) {
      throw ErroreApplicativo.nonValida(
          "turno_non_valido",
          "I turni vanno dalle "
              + OrarioItalia.PRIMA_ORA
              + ":00 alle "
              + (OrarioItalia.ULTIMA_ORA + 1)
              + ":00.");
    }
    LocalDate oggi = OrarioItalia.oggi(orologio);
    LocalDate ultimoGiorno = oggi.plusDays(OrarioItalia.GIORNI_PRENOTABILI);
    LocalDate data = richiesta.data();
    if (data.isBefore(oggi) || data.isAfter(ultimoGiorno)) {
      throw ErroreApplicativo.nonValida(
          "data_non_valida",
          "Puoi prenotare da oggi fino a " + OrarioItalia.GIORNI_PRENOTABILI + " giorni.");
    }
    Instant adesso = orologio.instant();
    if (!OrarioItalia.inizioTurno(data, oraInizio).isAfter(adesso)) {
      throw ErroreApplicativo.nonValida(
          "turno_passato", "Il turno è già iniziato: scegline un altro.");
    }
    if (prenotazioni.haPenaleAperta(utente.utenteId())) {
      throw ErroreApplicativo.conflitto(
          "penale_aperta",
          "Hai una penale non saldata: non è possibile prenotare finché non la paghi in sede.");
    }
    if (contaFutureConfermate(utente.utenteId(), oggi, adesso) >= MAX_PRENOTAZIONI_FUTURE) {
      throw ErroreApplicativo.conflitto(
          "limite_prenotazioni",
          "Hai già "
              + MAX_PRENOTAZIONI_FUTURE
              + " prenotazioni future confermate: annullane una per prenotare di nuovo.");
    }
    if (prenotazioni.turnoOccupato(campo.id(), data, oraInizio)) {
      throw ErroreApplicativo.conflitto(
          "turno_non_disponibile", "Il turno non è più disponibile: scegline un altro.");
    }

    int prezzo = CalcoloPrezzo.prezzoCentesimi(campo.tipo(), oraInizio);
    long id =
        inserisci(
            new Prenotazione(
                0L,
                campo.id(),
                data,
                oraInizio,
                utente.utenteId(),
                utente.nome(),
                utente.email(),
                cellulare,
                prezzo,
                0,
                false,
                codici.nuovo(),
                StatoPrenotazione.confermata,
                null,
                null,
                adesso,
                false,
                adesso));
    PrenotazioneConCampo creata =
        prenotazioni
            .perId(id)
            .orElseThrow(() -> new IllegalStateException("Prenotazione appena creata non trovata."));
    DopoCommit.esegui(() -> email.inviaConferma(creata));
    return creata;
  }

  /**
   * Prenotazioni del cliente dal giorno corrente in poi, confermate e annullate, in ordine di data
   * e ora crescenti.
   *
   * @param utente cliente
   * @return righe per la pagina "Le mie prenotazioni"
   */
  @Transactional(readOnly = true)
  public List<MiaPrenotazione> miePrenotazioni(Identita utente) {
    Instant adesso = orologio.instant();
    LocalDate oggi = OrarioItalia.oggi(orologio);
    return prenotazioni.perUtenteDalGiorno(utente.utenteId(), oggi).stream()
        .map(riga -> riga(riga, adesso))
        .toList();
  }

  /**
   * Annulla una prenotazione del cliente.
   *
   * @param utente cliente
   * @param id prenotazione da annullare
   * @return prenotazione annullata
   */
  @Transactional
  public PrenotazioneConCampo annulla(Identita utente, long id) {
    PrenotazioneConCampo riga =
        prenotazioni
            .perId(id)
            .filter(trovata -> trovata.prenotazione().utenteId().equals(utente.utenteId()))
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
    EsitoAnnullamentoCliente esito =
        CalcoloPenale.valutaAnnullamentoCliente(adesso, p.inizioTurno(), p.fineTurno());
    if (esito == EsitoAnnullamentoCliente.non_consentito) {
      throw ErroreApplicativo.conflitto(
          "turno_terminato", "Il turno è terminato: non è più possibile annullare.");
    }
    int penale =
        esito == EsitoAnnullamentoCliente.con_penale
            ? CalcoloPenale.penaleCentesimi(p.prezzoCentesimi())
            : 0;
    if (!prenotazioni.annulla(id, MotivoAnnullamento.cliente, penale, adesso)) {
      throw ErroreApplicativo.conflitto(
          "prenotazione_non_confermata", "La prenotazione non è più confermata.");
    }
    PrenotazioneConCampo annullata =
        prenotazioni
            .perId(id)
            .orElseThrow(() -> new IllegalStateException("Prenotazione annullata non trovata."));
    DopoCommit.esegui(() -> email.inviaAnnullamentoCliente(annullata));
    return annullata;
  }

  /** Numero di prenotazioni future confermate del cliente. */
  long contaFutureConfermate(String utenteId, LocalDate oggi, Instant adesso) {
    return prenotazioni.confermateDalGiorno(utenteId, oggi).stream()
        .filter(p -> p.inizioTurno().isAfter(adesso))
        .count();
  }

  /** Normalizza e verifica il numero di cellulare: prefisso +39 e 9 o 10 cifre. */
  static String normalizzaCellulare(String grezzo) {
    String pulito = grezzo == null ? "" : grezzo.replaceAll("[\\s./()-]", "");
    if (pulito.startsWith("0039")) {
      pulito = "+39" + pulito.substring(4);
    }
    if (!CELLULARE.matcher(pulito).matches()) {
      throw ErroreApplicativo.nonValida(
          "cellulare_non_valido",
          "Il cellulare deve iniziare con +39 ed essere seguito da 9 o 10 cifre.");
    }
    return pulito;
  }

  private MiaPrenotazione riga(PrenotazioneConCampo riga, Instant adesso) {
    Prenotazione p = riga.prenotazione();
    boolean annullabile =
        p.stato() == StatoPrenotazione.confermata
            && CalcoloPenale.valutaAnnullamentoCliente(adesso, p.inizioTurno(), p.fineTurno())
                != EsitoAnnullamentoCliente.non_consentito;
    Integer penalePrevista =
        annullabile
            ? CalcoloPenale.penaleAnnullamentoCliente(
                adesso, p.inizioTurno(), p.fineTurno(), p.prezzoCentesimi())
            : null;
    return new MiaPrenotazione(
        p.id(),
        p.data(),
        p.oraInizio(),
        riga.campo().id(),
        riga.campo().nome(),
        p.codicePrenotazione(),
        p.prezzoCentesimi(),
        p.penaleCentesimi(),
        p.stato(),
        p.motivoAnnullamento(),
        annullabile,
        penalePrevista);
  }

  private long inserisci(Prenotazione prenotazione) {
    Prenotazione tentativo = prenotazione;
    for (int i = 1; ; i++) {
      try {
        return prenotazioni.inserisci(tentativo);
      } catch (CodiceGiaUsatoException e) {
        if (i >= TENTATIVI_CODICE) {
          throw e;
        }
        tentativo = conCodice(tentativo, codici.nuovo());
      }
    }
  }

  private static Prenotazione conCodice(Prenotazione p, String codice) {
    return new Prenotazione(
        p.id(),
        p.campoId(),
        p.data(),
        p.oraInizio(),
        p.utenteId(),
        p.nomeCliente(),
        p.emailCliente(),
        p.cellulareCliente(),
        p.prezzoCentesimi(),
        p.penaleCentesimi(),
        p.penaleSaldata(),
        codice,
        p.stato(),
        p.motivoAnnullamento(),
        p.annullataIl(),
        p.consensoPrivacyIl(),
        p.promemoriaInviato(),
        p.creataIl());
  }
}
