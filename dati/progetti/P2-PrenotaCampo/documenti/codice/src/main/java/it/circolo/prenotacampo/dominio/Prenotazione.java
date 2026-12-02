package it.circolo.prenotacampo.dominio;

import java.time.Instant;
import java.time.LocalDate;

/**
 * Prenotazione di un turno, come conservata nel database.
 *
 * @param id identificativo
 * @param campoId campo prenotato
 * @param data giorno del turno, in ora italiana
 * @param oraInizio ora di inizio del turno (8-21), in ora italiana
 * @param utenteId identificativo dell'utente sul sito del circolo
 * @param nomeCliente nome copiato dal profilo al momento della prenotazione
 * @param emailCliente email copiata dal profilo al momento della prenotazione
 * @param cellulareCliente cellulare indicato nel modulo
 * @param prezzoCentesimi prezzo del turno
 * @param penaleCentesimi penale dovuta, 0 se non prevista
 * @param penaleSaldata vero se la penale e' stata pagata in sede e segnata dai tecnici
 * @param codicePrenotazione codice casuale univoco
 * @param stato stato della prenotazione
 * @param motivoAnnullamento motivo dell'annullamento, nullo se confermata
 * @param annullataIl istante dell'annullamento, nullo se confermata
 * @param consensoPrivacyIl istante in cui e' stato dato il consenso all'informativa privacy
 * @param promemoriaInviato vero se il promemoria e' gia' stato elaborato
 * @param creataIl istante di creazione
 */
public record Prenotazione(
    long id,
    long campoId,
    LocalDate data,
    int oraInizio,
    String utenteId,
    String nomeCliente,
    String emailCliente,
    String cellulareCliente,
    int prezzoCentesimi,
    int penaleCentesimi,
    boolean penaleSaldata,
    String codicePrenotazione,
    StatoPrenotazione stato,
    MotivoAnnullamento motivoAnnullamento,
    Instant annullataIl,
    Instant consensoPrivacyIl,
    boolean promemoriaInviato,
    Instant creataIl) {

  /** Istante di inizio del turno. */
  public Instant inizioTurno() {
    return OrarioItalia.inizioTurno(data, oraInizio);
  }

  /** Istante di fine del turno. */
  public Instant fineTurno() {
    return OrarioItalia.fineTurno(data, oraInizio);
  }
}
