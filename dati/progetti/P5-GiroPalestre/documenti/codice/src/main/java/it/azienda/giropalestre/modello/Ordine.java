package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

/**
 * Ordine valido restituito dal Registro ordini (Ingresso 1).
 * Il job non ripete alcun controllo su questi dati: li pianifica tutti.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
public record Ordine(
        @JsonProperty("numero_ordine") String numeroOrdine,
        @JsonProperty("data_ordine") String dataOrdine,
        @JsonProperty("palestra") Palestra palestra,
        @JsonProperty("prodotti") List<Prodotto> prodotti) {

    public Ordine {
        prodotti = prodotti == null ? List.of() : List.copyOf(prodotti);
    }
}
