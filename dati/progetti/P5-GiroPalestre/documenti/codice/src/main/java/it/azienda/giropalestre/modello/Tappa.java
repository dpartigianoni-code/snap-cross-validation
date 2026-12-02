package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

import java.util.List;

/**
 * Tappa di un giro: una sola per palestra, con tutti gli ordini di quella
 * palestra riuniti e ordinati per numero d'ordine.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonPropertyOrder({ "posizione", "palestra", "ordini" })
public record Tappa(
        @JsonProperty("posizione") int posizione,
        @JsonProperty("palestra") PalestraTappa palestra,
        @JsonProperty("ordini") List<OrdineConsegna> ordini) {

    public Tappa {
        ordini = ordini == null ? List.of() : List.copyOf(ordini);
    }
}
