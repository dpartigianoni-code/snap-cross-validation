package it.azienda.giropalestre.ingresso;

import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.Testo;

import java.util.Map;

/**
 * Tempi di percorrenza letti da {@code dati/tempi.csv}: per ogni coppia
 * partenza-arrivo i minuti di viaggio. Contiene nello stesso insieme le tratte
 * magazzino-palestra, palestra-palestra e zona-zona, distinte dai codici.
 * Il tempo puo' essere diverso nei due sensi: ogni direzione ha la sua voce.
 */
public final class TabellaTempi {

    /** Codice del magazzino nel file dei tempi. */
    public static final String MAGAZZINO = "MAG";

    private final Map<String, Integer> minuti;

    TabellaTempi(Map<String, Integer> minuti) {
        this.minuti = Map.copyOf(minuti);
    }

    /** Costruisce una tabella dalle coppie "partenza;arrivo" indicate (usata dai test). */
    public static TabellaTempi di(Map<String, Integer> tratte) {
        return new TabellaTempi(tratte);
    }

    static String chiave(String partenza, String arrivo) {
        return partenza + ';' + arrivo;
    }

    /** Vero se il file dei tempi contiene la tratta nella direzione indicata. */
    public boolean contiene(String partenza, String arrivo) {
        return minuti.containsKey(chiave(partenza, arrivo));
    }

    /**
     * Minuti della tratta indicata.
     *
     * @throws ElaborazioneException se il tempo non e' presente nel file dei tempi
     */
    public int minuti(String partenza, String arrivo) throws ElaborazioneException {
        Integer valore = minuti.get(chiave(partenza, arrivo));
        if (valore == null) {
            throw new ElaborazioneException("Tempo di percorrenza mancante da "
                    + Testo.perLog(partenza) + " a " + Testo.perLog(arrivo));
        }
        return valore;
    }

    /** Numero di tratte caricate. */
    public int dimensione() {
        return minuti.size();
    }
}
