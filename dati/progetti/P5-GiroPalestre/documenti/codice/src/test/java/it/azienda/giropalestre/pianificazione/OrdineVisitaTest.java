package it.azienda.giropalestre.pianificazione;

import it.azienda.giropalestre.DatiDiProva;
import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.ingresso.TabellaTempi;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** US02 - ordine di visita piu' rapido, dalla partenza dal magazzino al rientro. */
class OrdineVisitaTest {

    @Test
    @DisplayName("Durata: magazzino -> prima palestra, tratte intermedie, ultima -> magazzino")
    void durataDelGiro() throws Exception {
        TabellaTempi tempi = DatiDiProva.tempi()
                .tratta("MAG", "PAL01", 10)
                .tratta("PAL01", "PAL02", 5)
                .tratta("PAL02", "MAG", 20)
                .costruisci();

        assertEquals(35, OrdineVisita.durata(List.of("PAL01", "PAL02"), tempi));
    }

    @Test
    @DisplayName("Una sola palestra: andata e ritorno, anche con tempi diversi nei due sensi")
    void unaSolaPalestra() throws Exception {
        TabellaTempi tempi = DatiDiProva.tempi()
                .tratta("MAG", "PAL01", 18)
                .tratta("PAL01", "MAG", 30)
                .costruisci();

        OrdineVisita.Sequenza sequenza = OrdineVisita.migliore(List.of("PAL01"), tempi);

        assertEquals(List.of("PAL01"), sequenza.codici());
        assertEquals(48, sequenza.durataMinuti());
    }

    @Test
    @DisplayName("Sceglie il verso piu' rapido quando la tratta non e' simmetrica")
    void sceglieIlVersoPiuRapido() throws Exception {
        TabellaTempi tempi = DatiDiProva.tempi()
                .andataRitorno("MAG", "PAL01", 10)
                .andataRitorno("MAG", "PAL02", 10)
                .tratta("PAL01", "PAL02", 5)
                .tratta("PAL02", "PAL01", 50)
                .costruisci();

        OrdineVisita.Sequenza sequenza = OrdineVisita.migliore(List.of("PAL02", "PAL01"), tempi);

        assertEquals(List.of("PAL01", "PAL02"), sequenza.codici());
        assertEquals(25, sequenza.durataMinuti());
    }

    @Test
    @DisplayName("A parita' di durata vince la sequenza di codici alfabeticamente minore")
    void paritaDiDurata() throws Exception {
        TabellaTempi tempi = DatiDiProva.tempi().completa(10, "PAL07", "PAL02", "PAL05").costruisci();

        OrdineVisita.Sequenza sequenza = OrdineVisita.migliore(List.of("PAL07", "PAL02", "PAL05"), tempi);

        assertEquals(List.of("PAL02", "PAL05", "PAL07"), sequenza.codici());
        assertEquals(40, sequenza.durataMinuti());
    }

    @Test
    @DisplayName("Nessun altro ordine di visita ha durata inferiore (5 palestre, 120 permutazioni)")
    void nessunaPermutazioneMigliore() throws Exception {
        List<String> codici = List.of("PAL01", "PAL02", "PAL03", "PAL04", "PAL05");
        TabellaTempi tempi = tempiAsimmetrici(codici);

        OrdineVisita.Sequenza migliore = OrdineVisita.migliore(codici, tempi);

        List<List<String>> permutazioni = OrdineVisita.permutazioniLessicografiche(codici);
        assertEquals(120, permutazioni.size());
        for (List<String> candidata : permutazioni) {
            assertTrue(OrdineVisita.durata(candidata, tempi) >= migliore.durataMinuti(),
                    "esiste un ordine di visita piu' breve: " + candidata);
        }
        assertEquals(migliore.durataMinuti(), OrdineVisita.durata(migliore.codici(), tempi));
        assertEquals(5, migliore.codici().size());
        assertTrue(migliore.codici().containsAll(codici));
    }

    @Test
    @DisplayName("Le permutazioni sono generate in ordine lessicografico")
    void permutazioniInOrdineLessicografico() {
        List<List<String>> permutazioni = OrdineVisita.permutazioniLessicografiche(List.of("A", "B", "C"));

        assertEquals(List.of(
                List.of("A", "B", "C"), List.of("A", "C", "B"),
                List.of("B", "A", "C"), List.of("B", "C", "A"),
                List.of("C", "A", "B"), List.of("C", "B", "A")), permutazioni);
    }

    @Test
    @DisplayName("Tempo mancante fra due palestre del giro: errore")
    void tempoMancante() {
        TabellaTempi tempi = DatiDiProva.tempi()
                .andataRitorno("MAG", "PAL01", 10)
                .andataRitorno("MAG", "PAL02", 10)
                .tratta("PAL01", "PAL02", 5)
                .costruisci();

        ElaborazioneException errore = assertThrows(ElaborazioneException.class,
                () -> OrdineVisita.migliore(List.of("PAL01", "PAL02"), tempi));
        assertTrue(errore.getMessage().contains("PAL02"));
    }

    /** Tabella completa con tempi tutti diversi e asimmetrici, dipendenti dai codici. */
    private static TabellaTempi tempiAsimmetrici(List<String> codici) {
        DatiDiProva.Tempi tempi = DatiDiProva.tempi();
        for (int i = 0; i < codici.size(); i++) {
            tempi.tratta("MAG", codici.get(i), 11 + i * 3);
            tempi.tratta(codici.get(i), "MAG", 13 + i * 5);
            for (int j = 0; j < codici.size(); j++) {
                if (i != j) {
                    tempi.tratta(codici.get(i), codici.get(j), 7 + i * 4 + j * 9);
                }
            }
        }
        return tempi.costruisci();
    }
}
