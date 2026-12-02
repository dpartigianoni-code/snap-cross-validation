package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import java.time.LocalDate;

/**
 * Prenotazione appena creata.
 *
 * @param id identificativo
 * @param codicePrenotazione codice da presentare in sede
 * @param campoId campo prenotato
 * @param campoNome nome del campo
 * @param data giorno del turno
 * @param oraInizio ora di inizio
 * @param prezzoCentesimi prezzo del turno
 */
public record RispostaPrenotazione(
    long id,
    String codicePrenotazione,
    long campoId,
    String campoNome,
    LocalDate data,
    int oraInizio,
    int prezzoCentesimi) {

  /** Costruisce la risposta dalla prenotazione creata. */
  public static RispostaPrenotazione da(PrenotazioneConCampo riga) {
    return new RispostaPrenotazione(
        riga.prenotazione().id(),
        riga.prenotazione().codicePrenotazione(),
        riga.campo().id(),
        riga.campo().nome(),
        riga.prenotazione().data(),
        riga.prenotazione().oraInizio(),
        riga.prenotazione().prezzoCentesimi());
  }
}
