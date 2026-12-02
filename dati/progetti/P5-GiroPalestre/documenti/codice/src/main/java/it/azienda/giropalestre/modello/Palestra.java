package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

/** Palestra come arriva negli ordini validi del Registro ordini: zona compresa. */
@JsonIgnoreProperties(ignoreUnknown = true)
public record Palestra(
        @JsonProperty("codice") String codice,
        @JsonProperty("nome") String nome,
        @JsonProperty("indirizzo") String indirizzo,
        @JsonProperty("zona") String zona) {
}
