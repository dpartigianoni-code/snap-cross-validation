package it.azienda.giropalestre;

import it.azienda.giropalestre.ingresso.TabellaTempi;
import it.azienda.giropalestre.modello.Ordine;
import it.azienda.giropalestre.modello.Palestra;
import it.azienda.giropalestre.modello.Prodotto;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Costruttori di dati di prova condivisi dai test. */
public final class DatiDiProva {

    private DatiDiProva() {
    }

    /** Ordine con un solo prodotto. */
    public static Ordine ordine(String numeroOrdine, String codicePalestra, String zona) {
        return new Ordine(numeroOrdine, "2026-10-18",
                new Palestra(codicePalestra, "Palestra " + codicePalestra, "Via " + codicePalestra + " 1", zona),
                List.of(new Prodotto("INT-001", "Proteine whey 1 kg", 3)));
    }

    /** Un ordine per ciascuna palestra indicata, nella zona indicata. */
    public static List<Ordine> ordini(String zona, String... codiciPalestra) {
        List<Ordine> ordini = new ArrayList<>();
        for (int i = 0; i < codiciPalestra.length; i++) {
            ordini.add(ordine(zona + "-" + (i + 1) + "-" + codiciPalestra[i], codiciPalestra[i], zona));
        }
        return ordini;
    }

    /** Costruttore di tabelle dei tempi per i test. */
    public static Tempi tempi() {
        return new Tempi();
    }

    /** Costruttore incrementale di una {@link TabellaTempi}. */
    public static final class Tempi {

        private final Map<String, Integer> tratte = new HashMap<>();

        private Tempi() {
        }

        /** Una tratta in una sola direzione. */
        public Tempi tratta(String partenza, String arrivo, int minuti) {
            tratte.put(partenza + ';' + arrivo, minuti);
            return this;
        }

        /** La stessa tratta nei due sensi. */
        public Tempi andataRitorno(String a, String b, int minuti) {
            return tratta(a, b, minuti).tratta(b, a, minuti);
        }

        /**
         * Completa con un tempo uguale per tutte le tratte non ancora indicate
         * fra magazzino e nodi e fra i nodi stessi.
         */
        public Tempi completa(int minuti, String... nodi) {
            for (String nodo : nodi) {
                tratte.putIfAbsent(TabellaTempi.MAGAZZINO + ';' + nodo, minuti);
                tratte.putIfAbsent(nodo + ';' + TabellaTempi.MAGAZZINO, minuti);
                for (String altro : nodi) {
                    if (!nodo.equals(altro)) {
                        tratte.putIfAbsent(nodo + ';' + altro, minuti);
                    }
                }
            }
            return this;
        }

        public TabellaTempi costruisci() {
            return TabellaTempi.di(tratte);
        }
    }
}
