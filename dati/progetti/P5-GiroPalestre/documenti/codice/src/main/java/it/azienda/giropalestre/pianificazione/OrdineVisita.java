package it.azienda.giropalestre.pianificazione;

import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.ingresso.TabellaTempi;

import java.util.ArrayList;
import java.util.List;

/**
 * Ordine di visita di un giro: funzione pura che prova tutte le permutazioni
 * delle palestre del giro (al massimo 5! = 120) e restituisce quella di durata
 * minima, quindi un risultato esatto. A parita' di durata vince la sequenza di
 * codici palestra alfabeticamente minore.
 */
public final class OrdineVisita {

    private OrdineVisita() {
    }

    /** Sequenza di visita scelta e durata del giro dalla partenza al rientro. */
    public record Sequenza(List<String> codici, int durataMinuti) {
        public Sequenza {
            codici = List.copyOf(codici);
        }
    }

    /**
     * Durata di un giro: magazzino -> prima palestra, tratte fra palestre
     * consecutive, ultima palestra -> magazzino.
     *
     * @throws ElaborazioneException se manca uno dei tempi necessari
     */
    public static int durata(List<String> codici, TabellaTempi tempi) throws ElaborazioneException {
        if (codici.isEmpty()) {
            return 0;
        }
        int totale = tempi.minuti(TabellaTempi.MAGAZZINO, codici.get(0));
        for (int i = 0; i < codici.size() - 1; i++) {
            totale += tempi.minuti(codici.get(i), codici.get(i + 1));
        }
        return totale + tempi.minuti(codici.get(codici.size() - 1), TabellaTempi.MAGAZZINO);
    }

    /**
     * Cerca l'ordine di visita di durata minima fra tutte le permutazioni dei
     * codici indicati.
     *
     * @throws ElaborazioneException se manca uno dei tempi necessari
     */
    public static Sequenza migliore(List<String> codiciPalestre, TabellaTempi tempi)
            throws ElaborazioneException {
        verificaTempiNecessari(codiciPalestre, tempi);

        // Partendo dai codici in ordine alfabetico, le permutazioni vengono
        // generate in ordine lessicografico: tenendo solo i miglioramenti
        // stretti, a parita' di durata resta la sequenza alfabeticamente minore.
        List<String> ordinati = new ArrayList<>(codiciPalestre);
        ordinati.sort(null);

        List<List<String>> permutazioni = permutazioniLessicografiche(ordinati);
        List<String> migliore = null;
        int durataMigliore = Integer.MAX_VALUE;
        for (List<String> candidata : permutazioni) {
            int durata = durata(candidata, tempi);
            if (durata < durataMigliore) {
                durataMigliore = durata;
                migliore = candidata;
            }
        }
        if (migliore == null) {
            // Si verifica solo con un giro senza palestre, che il job non apre.
            return new Sequenza(List.of(), 0);
        }
        return new Sequenza(migliore, durataMigliore);
    }

    /**
     * Verifica in anticipo che tutti i tempi usati dalle permutazioni siano nel
     * file dei tempi, così l'errore riporta la tratta mancante prima di iniziare.
     */
    private static void verificaTempiNecessari(List<String> codici, TabellaTempi tempi)
            throws ElaborazioneException {
        for (String codice : codici) {
            tempi.minuti(TabellaTempi.MAGAZZINO, codice);
            tempi.minuti(codice, TabellaTempi.MAGAZZINO);
        }
        for (String partenza : codici) {
            for (String arrivo : codici) {
                if (!partenza.equals(arrivo)) {
                    tempi.minuti(partenza, arrivo);
                }
            }
        }
    }

    /** Tutte le permutazioni di una lista ordinata, in ordine lessicografico. */
    public static List<List<String>> permutazioniLessicografiche(List<String> ordinati) {
        List<List<String>> risultato = new ArrayList<>();
        permuta(new ArrayList<>(ordinati), new ArrayList<>(), risultato);
        return risultato;
    }

    private static void permuta(List<String> restanti, List<String> parziale, List<List<String>> risultato) {
        if (restanti.isEmpty()) {
            risultato.add(List.copyOf(parziale));
            return;
        }
        for (int i = 0; i < restanti.size(); i++) {
            String scelto = restanti.remove(i);
            parziale.add(scelto);
            permuta(restanti, parziale, risultato);
            parziale.remove(parziale.size() - 1);
            restanti.add(i, scelto);
        }
    }
}
