package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

/**
 * Palestra nell'elenco dei giri: senza la zona, riportata a livello di giro
 * nella proprieta' {@code zone}.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonPropertyOrder({ "codice", "nome", "indirizzo" })
public record PalestraTappa(
        @JsonProperty("codice") String codice,
        @JsonProperty("nome") String nome,
        @JsonProperty("indirizzo") String indirizzo) {

    public static PalestraTappa da(Palestra palestra) {
        return new PalestraTappa(palestra.codice(), palestra.nome(), palestra.indirizzo());
    }
}
