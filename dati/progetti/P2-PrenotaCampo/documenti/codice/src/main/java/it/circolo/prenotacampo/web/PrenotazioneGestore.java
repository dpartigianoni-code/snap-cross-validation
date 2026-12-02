package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import it.circolo.prenotacampo.dominio.StatoPrenotazione;
import java.time.LocalDate;

/**
 * Riga dell'elenco del gestore.
 *
 * @param id identificativo
 * @param data giorno del turno
 * @param oraInizio ora di inizio
 * @param campoNome nome del campo
 * @param codicePrenotazione codice della prenotazione
 * @param nomeCliente nome del cliente
 * @param emailCliente email del cliente
 * @param cellulareCliente cellulare del cliente
 * @param prezzoCentesimi prezzo del turno
 * @param penaleCentesimi penale applicata, 0 se nessuna
 * @param stato stato della prenotazione
 * @param motivoAnnullamento motivo dell'annullamento, nullo se confermata
 * @param annullabile vero se il gestore puo' annullare questa prenotazione
 * @param clienteNonPresentatoAmmesso vero se il motivo "cliente non presentato" e' selezionabile
 */
public record PrenotazioneGestore(
    long id,
    LocalDate data,
    int oraInizio,
    String campoNome,
    String codicePrenotazione,
    String nomeCliente,
    String emailCliente,
    String cellulareCliente,
    int prezzoCentesimi,
    int penaleCentesimi,
    StatoPrenotazione stato,
    MotivoAnnullamento motivoAnnullamento,
    boolean annullabile,
    boolean clienteNonPresentatoAmmesso) {}
