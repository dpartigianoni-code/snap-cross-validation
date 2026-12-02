package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import it.circolo.prenotacampo.dominio.StatoPrenotazione;
import java.time.LocalDate;

/**
 * Riga di "Le mie prenotazioni".
 *
 * @param id identificativo
 * @param data giorno del turno
 * @param oraInizio ora di inizio
 * @param campoId campo prenotato
 * @param campoNome nome del campo
 * @param codicePrenotazione codice della prenotazione
 * @param prezzoCentesimi prezzo del turno
 * @param penaleCentesimi penale applicata, 0 se nessuna
 * @param stato stato della prenotazione
 * @param motivoAnnullamento motivo dell'annullamento, nullo se confermata
 * @param annullabile vero se il cliente puo' annullare questa prenotazione
 * @param penalePrevistaCentesimi penale che verrebbe applicata annullando adesso; presente solo se
 *     la prenotazione e' annullabile
 */
public record MiaPrenotazione(
    long id,
    LocalDate data,
    int oraInizio,
    long campoId,
    String campoNome,
    String codicePrenotazione,
    int prezzoCentesimi,
    int penaleCentesimi,
    StatoPrenotazione stato,
    MotivoAnnullamento motivoAnnullamento,
    boolean annullabile,
    Integer penalePrevistaCentesimi) {}
