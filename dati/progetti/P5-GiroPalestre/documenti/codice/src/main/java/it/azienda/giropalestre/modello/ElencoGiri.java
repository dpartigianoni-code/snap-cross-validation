package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

import java.util.List;

/**
 * Elenco dei giri (Uscita): lo stesso documento va al palmare del corriere e al
 * programma di fatturazione. La data e' il giorno di esecuzione del job.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonPropertyOrder({ "data", "giri" })
public record ElencoGiri(
        @JsonProperty("data") String data,
        @JsonProperty("giri") List<Giro> giri) {

    public ElencoGiri {
        giri = giri == null ? List.of() : List.copyOf(giri);
    }
}
