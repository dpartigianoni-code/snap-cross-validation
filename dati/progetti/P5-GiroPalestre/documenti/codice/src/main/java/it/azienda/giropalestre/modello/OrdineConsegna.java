package it.azienda.giropalestre.modello;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

import java.util.List;

/** Ordine da consegnare a una palestra, dentro una tappa dell'elenco dei giri. */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonPropertyOrder({ "numero_ordine", "data_ordine", "prodotti" })
public record OrdineConsegna(
        @JsonProperty("numero_ordine") String numeroOrdine,
        @JsonProperty("data_ordine") String dataOrdine,
        @JsonProperty("prodotti") List<Prodotto> prodotti) {

    public OrdineConsegna {
        prodotti = prodotti == null ? List.of() : List.copyOf(prodotti);
    }

    public static OrdineConsegna da(Ordine ordine) {
        return new OrdineConsegna(ordine.numeroOrdine(), ordine.dataOrdine(), ordine.prodotti());
    }
}
