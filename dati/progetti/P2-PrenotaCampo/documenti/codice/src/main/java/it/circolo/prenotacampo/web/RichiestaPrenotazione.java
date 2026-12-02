package it.circolo.prenotacampo.web;

import jakarta.validation.constraints.NotNull;
import java.time.LocalDate;

/**
 * Corpo del modulo di prenotazione. Nome ed email non sono presenti: sono presi dal profilo del
 * sito del circolo.
 *
 * @param campoId campo scelto
 * @param data giorno scelto
 * @param oraInizio ora di inizio del turno scelto
 * @param cellulare numero di cellulare (+39 e 9-10 cifre)
 * @param consensoPrivacy consenso all'informativa privacy
 */
public record RichiestaPrenotazione(
    @NotNull(message = "Scegli un campo.") Long campoId,
    @NotNull(message = "Scegli una data.") LocalDate data,
    @NotNull(message = "Scegli un turno.") Integer oraInizio,
    String cellulare,
    @NotNull(message = "Devi accettare l'informativa privacy per prenotare.")
        Boolean consensoPrivacy) {}
