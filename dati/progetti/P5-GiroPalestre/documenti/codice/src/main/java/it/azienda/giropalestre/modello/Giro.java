package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

import java.util.List;

/**
 * Un giro di consegna: al massimo 5 palestre, nell'ordine di visita piu' rapido,
 * con la durata prevista dalla partenza dal magazzino al rientro.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonPropertyOrder({ "numero_giro", "zone", "durata_minuti", "tappe" })
public record Giro(
        @JsonProperty("numero_giro") int numeroGiro,
        @JsonProperty("zone") List<String> zone,
        @JsonProperty("durata_minuti") int durataMinuti,
        @JsonProperty("tappe") List<Tappa> tappe) {

    public Giro {
        zone = zone == null ? List.of() : List.copyOf(zone);
        tappe = tappe == null ? List.of() : List.copyOf(tappe);
    }
}
