package it.azienda.giropalestre.pianificazione;

import it.azienda.giropalestre.modello.Ordine;
import it.azienda.giropalestre.modello.Palestra;

import java.util.List;

/**
 * Una palestra con almeno un ordine valido e tutti i suoi ordini, ordinati per
 * numero d'ordine: diventera' una sola tappa del giro.
 */
public record PalestraConOrdini(Palestra palestra, List<Ordine> ordini) {

    public PalestraConOrdini {
        ordini = List.copyOf(ordini);
    }

    public String codice() {
        return palestra.codice();
    }

    public String zona() {
        return palestra.zona();
    }
}
