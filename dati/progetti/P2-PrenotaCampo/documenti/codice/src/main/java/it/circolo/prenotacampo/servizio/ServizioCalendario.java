package it.circolo.prenotacampo.servizio;

import it.circolo.prenotacampo.dominio.CalcoloPrezzo;
import it.circolo.prenotacampo.dominio.Campo;
import it.circolo.prenotacampo.dominio.OrarioItalia;
import it.circolo.prenotacampo.persistenza.CampoRepository;
import it.circolo.prenotacampo.persistenza.PrenotazioneRepository;
import it.circolo.prenotacampo.web.ErroreApplicativo;
import it.circolo.prenotacampo.web.TurnoCalendario;
import it.circolo.prenotacampo.web.TurnoCalendario.StatoTurno;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Calendario settimanale di un campo. */
@Service
public class ServizioCalendario {

  private final CampoRepository campi;
  private final PrenotazioneRepository prenotazioni;
  private final Clock orologio;

  public ServizioCalendario(
      CampoRepository campi, PrenotazioneRepository prenotazioni, Clock orologio) {
    this.campi = campi;
    this.prenotazioni = prenotazioni;
    this.orologio = orologio;
  }

  /** Tutti i campi del circolo. */
  @Transactional(readOnly = true)
  public List<Campo> campi() {
    return campi.tutti();
  }

  /** Primo giorno da cui si può aprire il calendario. */
  public LocalDate primoGiornoConsentito() {
    return OrarioItalia.oggi(orologio);
  }

  /**
   * Ultimo giorno da cui si può aprire il calendario: la settimana mostrata resta dentro
   * l'intervallo prenotabile (oggi..+14 giorni).
   */
  public LocalDate ultimoGiornoConsentito() {
    return OrarioItalia.oggi(orologio)
        .plusDays(OrarioItalia.GIORNI_PRENOTABILI - OrarioItalia.GIORNI_CALENDARIO + 1L);
  }

  /**
   * Sette giorni di turni a partire dal giorno indicato.
   *
   * @param campoId campo richiesto
   * @param dal primo giorno mostrato
   * @return turni in ordine di data e ora crescenti
   */
  @Transactional(readOnly = true)
  public List<TurnoCalendario> calendario(long campoId, LocalDate dal) {
    Campo campo =
        campi
            .perId(campoId)
            .orElseThrow(
                () ->
                    ErroreApplicativo.nonTrovata(
                        "campo_non_trovato", "Il campo richiesto non esiste."));
    if (dal.isBefore(primoGiornoConsentito()) || dal.isAfter(ultimoGiornoConsentito())) {
      throw ErroreApplicativo.nonValida(
          "intervallo_non_valido",
          "Il calendario è disponibile da oggi fino a "
              + OrarioItalia.GIORNI_PRENOTABILI
              + " giorni.");
    }
    LocalDate al = dal.plusDays(OrarioItalia.GIORNI_CALENDARIO - 1L);
    Set<String> occupati = new HashSet<>();
    prenotazioni
        .turniOccupati(campoId, dal, al)
        .forEach(turno -> occupati.add(chiave(turno.data(), turno.oraInizio())));

    Instant adesso = orologio.instant();
    List<TurnoCalendario> turni = new ArrayList<>();
    for (LocalDate giorno = dal; !giorno.isAfter(al); giorno = giorno.plusDays(1)) {
      for (int ora : OrarioItalia.oreTurni()) {
        StatoTurno stato;
        if (occupati.contains(chiave(giorno, ora))) {
          stato = StatoTurno.occupato;
        } else if (!OrarioItalia.inizioTurno(giorno, ora).isAfter(adesso)) {
          stato = StatoTurno.passato;
        } else {
          stato = StatoTurno.libero;
        }
        turni.add(
            new TurnoCalendario(
                giorno, ora, stato, CalcoloPrezzo.prezzoCentesimi(campo.tipo(), ora)));
      }
    }
    return turni;
  }

  private static String chiave(LocalDate data, int ora) {
    return data + "#" + ora;
  }
}
