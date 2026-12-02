package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import jakarta.validation.constraints.NotNull;

/**
 * Corpo dell'annullamento effettuato dal gestore.
 *
 * @param motivo motivo scelto: "cliente_non_presentato" oppure "gestore"
 */
public record RichiestaAnnullamentoGestore(
    @NotNull(message = "Scegli il motivo dell'annullamento.") MotivoAnnullamento motivo) {}
