package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.identita.Ruolo;
import jakarta.validation.constraints.NotNull;

/**
 * Corpo del comando di test "Accedi come".
 *
 * @param ruolo ruolo da assumere
 */
public record RichiestaAccediCome(@NotNull(message = "Scegli un ruolo.") Ruolo ruolo) {}
