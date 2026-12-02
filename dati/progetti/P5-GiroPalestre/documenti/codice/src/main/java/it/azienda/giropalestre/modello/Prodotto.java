package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

/**
 * Prodotto di un ordine: codice, descrizione e quantita' in confezioni.
 * Ha la stessa forma nel formato di ingresso (ordini validi) e in quello di
 * uscita (elenco dei giri), quindi viene riusato in entrambi.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonPropertyOrder({ "codice", "descrizione", "quantita" })
public record Prodotto(
        @JsonProperty("codice") String codice,
        @JsonProperty("descrizione") String descrizione,
        @JsonProperty("quantita") int quantita) {
}
