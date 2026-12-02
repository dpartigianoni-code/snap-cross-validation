package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import it.circolo.prenotacampo.dominio.StatoPrenotazione;

/**
 * Esito di un annullamento.
 *
 * @param id prenotazione annullata
 * @param stato nuovo stato
 * @param motivoAnnullamento motivo registrato
 * @param penaleCentesimi penale applicata, 0 se nessuna
 */
public record RispostaAnnullamento(
    long id, StatoPrenotazione stato, MotivoAnnullamento motivoAnnullamento, int penaleCentesimi) {}
