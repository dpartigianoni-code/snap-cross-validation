package it.azienda.giropalestre.pianificazione;

import it.azienda.giropalestre.DatiDiProva;
import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.ingresso.TabellaTempi;
import it.azienda.giropalestre.modello.ElencoGiri;
import it.azienda.giropalestre.modello.Giro;
import it.azienda.giropalestre.modello.Ordine;
import it.azienda.giropalestre.modello.Tappa;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * US01 e US02 - regole di pianificazione: raggruppamento per zona, giri di al
 * massimo 5 palestre, completamento con le zone piu' vicine, tappe e durate.
 */
class StepPianificazioneTest {

    private static final LocalDate OGGI = LocalDate.of(2026, 10, 19);

    @Test
    @DisplayName("Ogni giro ha al massimo 5 palestre, prese dalla zona in ordine di codice")
    void zonaConPiuDiCinquePalestre() throws Exception {
        List<Ordine> ordini = DatiDiProva.ordini("NORD",
                "PAL01", "PAL02", "PAL03", "PAL04", "PAL05", "PAL06", "PAL07", "PAL08", "PAL09", "PAL10",
                "PAL11", "PAL12");
        TabellaTempi tempi = DatiDiProva.tempi().completa(10, tutteLePalestre(ordini)).costruisci();

        ElencoGiri elenco = StepPianificazione.pianifica(OGGI, ordini, tempi);

        assertEquals(3, elenco.giri().size());
        assertEquals(List.of(1, 2, 3), elenco.giri().stream().map(Giro::numeroGiro).toList());
        assertEquals(List.of("PAL01", "PAL02", "PAL03", "PAL04", "PAL05"), codici(elenco.giri().get(0)));
        assertEquals(List.of("PAL06", "PAL07", "PAL08", "PAL09", "PAL10"), codici(elenco.giri().get(1)));
        assertEquals(List.of("PAL11", "PAL12"), codici(elenco.giri().get(2)));
        elenco.giri().forEach(giro -> assertTrue(giro.tappe().size() <= 5));
    }

    @Test
    @DisplayName("Un giro incompleto si completa con le palestre delle zone piu' vicine")
    void completamentoConLaZonaPiuVicina() throws Exception {
        List<Ordine> ordini = new ArrayList<>();
        ordini.addAll(DatiDiProva.ordini("ALFA", "PAL01"));
        ordini.addAll(DatiDiProva.ordini("BETA", "PAL02", "PAL03", "PAL04"));
        ordini.addAll(DatiDiProva.ordini("GAMMA", "PAL05", "PAL06", "PAL07"));
        TabellaTempi tempi = DatiDiProva.tempi()
                .completa(10, tutteLePalestre(ordini))
                .tratta("ALFA", "GAMMA", 10)
                .tratta("ALFA", "BETA", 50)
                .tratta("BETA", "ALFA", 50)
                .tratta("BETA", "GAMMA", 30)
                .tratta("GAMMA", "ALFA", 10)
                .tratta("GAMMA", "BETA", 30)
                .costruisci();

        ElencoGiri elenco = StepPianificazione.pianifica(OGGI, ordini, tempi);

        assertEquals(2, elenco.giri().size());
        // Giro 1: la palestra di ALFA, poi le tre di GAMMA (zona piu' vicina),
        // poi la prima di BETA per arrivare a 5.
        assertEquals(List.of("PAL01", "PAL02", "PAL05", "PAL06", "PAL07"), codici(elenco.giri().get(0)));
        assertEquals(List.of("ALFA", "BETA", "GAMMA"), elenco.giri().get(0).zone());
        // Giro 2: le palestre di BETA rimaste, senza zone residue per completarlo.
        assertEquals(List.of("PAL03", "PAL04"), codici(elenco.giri().get(1)));
        assertEquals(List.of("BETA"), elenco.giri().get(1).zone());
    }

    @Test
    @DisplayName("A parita' di tempo fra zone si prende prima la zona di codice minore")
    void paritaDiVicinanzaFraZone() throws Exception {
        List<Ordine> ordini = new ArrayList<>();
        ordini.addAll(DatiDiProva.ordini("AAA", "PAL01"));
        ordini.addAll(DatiDiProva.ordini("BBB", "PAL02", "PAL03"));
        ordini.addAll(DatiDiProva.ordini("CCC", "PAL04", "PAL05", "PAL06"));
        TabellaTempi tempi = DatiDiProva.tempi()
                .completa(10, tutteLePalestre(ordini))
                .tratta("AAA", "BBB", 20)
                .tratta("AAA", "CCC", 20)
                .tratta("BBB", "AAA", 20)
                .tratta("BBB", "CCC", 20)
                .tratta("CCC", "AAA", 20)
                .tratta("CCC", "BBB", 20)
                .costruisci();

        ElencoGiri elenco = StepPianificazione.pianifica(OGGI, ordini, tempi);

        assertEquals(2, elenco.giri().size());
        assertEquals(List.of("PAL01", "PAL02", "PAL03", "PAL04", "PAL05"), codici(elenco.giri().get(0)));
        assertEquals(List.of("AAA", "BBB", "CCC"), elenco.giri().get(0).zone());
        assertEquals(List.of("PAL06"), codici(elenco.giri().get(1)));
    }

    @Test
    @DisplayName("Piu' ordini della stessa palestra: una sola tappa, ordini per numero d'ordine")
    void ordiniDellaStessaPalestraNellaStessaTappa() throws Exception {
        List<Ordine> ordini = List.of(
                DatiDiProva.ordine("A-2026-0003", "PAL01", "NORD"),
                DatiDiProva.ordine("A-2026-0001", "PAL01", "NORD"),
                DatiDiProva.ordine("A-2026-0002", "PAL02", "NORD"));
        TabellaTempi tempi = DatiDiProva.tempi().completa(10, "PAL01", "PAL02").costruisci();

        ElencoGiri elenco = StepPianificazione.pianifica(OGGI, ordini, tempi);

        assertEquals(1, elenco.giri().size());
        assertEquals(2, elenco.giri().get(0).tappe().size());
        Tappa primaTappa = elenco.giri().get(0).tappe().get(0);
        assertEquals("PAL01", primaTappa.palestra().codice());
        assertEquals(List.of("A-2026-0001", "A-2026-0003"),
                primaTappa.ordini().stream().map(o -> o.numeroOrdine()).toList());
        assertEquals(1, elenco.giri().get(0).tappe().get(1).ordini().size());
    }

    @Test
    @DisplayName("Tutti e soli gli ordini ricevuti finiscono nei giri, una volta ciascuno")
    void tuttiGliOrdiniRicevutiSonoPianificati() throws Exception {
        List<Ordine> ordini = new ArrayList<>();
        ordini.addAll(DatiDiProva.ordini("NORD", "PAL01", "PAL02", "PAL03"));
        ordini.addAll(DatiDiProva.ordini("SUD", "PAL04", "PAL05", "PAL06", "PAL07"));
        ordini.add(DatiDiProva.ordine("EXTRA-1", "PAL01", "NORD"));
        TabellaTempi tempi = DatiDiProva.tempi()
                .completa(10, tutteLePalestre(ordini))
                .andataRitorno("NORD", "SUD", 15)
                .costruisci();

        ElencoGiri elenco = StepPianificazione.pianifica(OGGI, ordini, tempi);

        List<String> numeriPianificati = new ArrayList<>();
        elenco.giri().forEach(giro -> giro.tappe()
                .forEach(tappa -> tappa.ordini().forEach(o -> numeriPianificati.add(o.numeroOrdine()))));
        assertEquals(ordini.size(), numeriPianificati.size());
        assertTrue(numeriPianificati.containsAll(ordini.stream().map(Ordine::numeroOrdine).toList()));

        List<String> palestreVisitate = new ArrayList<>();
        elenco.giri().forEach(giro -> giro.tappe()
                .forEach(tappa -> palestreVisitate.add(tappa.palestra().codice())));
        assertEquals(7, palestreVisitate.size(), "ogni palestra compare in una sola tappa");
    }

    @Test
    @DisplayName("Durata e posizioni del giro coerenti con i tempi di percorrenza")
    void durataEPosizioni() throws Exception {
        List<Ordine> ordini = DatiDiProva.ordini("NORD", "PAL01", "PAL02");
        TabellaTempi tempi = DatiDiProva.tempi()
                .tratta("MAG", "PAL01", 12)
                .tratta("PAL01", "MAG", 40)
                .tratta("MAG", "PAL02", 30)
                .tratta("PAL02", "MAG", 15)
                .tratta("PAL01", "PAL02", 8)
                .tratta("PAL02", "PAL01", 8)
                .costruisci();

        Giro giro = StepPianificazione.pianifica(OGGI, ordini, tempi).giri().get(0);

        // MAG->PAL01 12 + PAL01->PAL02 8 + PAL02->MAG 15 = 35, meglio di 30+8+40 = 78
        assertEquals(List.of("PAL01", "PAL02"), ordineDiVisita(giro));
        assertEquals(35, giro.durataMinuti());
        assertEquals(List.of(1, 2), giro.tappe().stream().map(Tappa::posizione).toList());
    }

    @Test
    @DisplayName("Nessun ordine valido: elenco con la data e nessun giro")
    void nessunOrdineValido() throws Exception {
        ElencoGiri elenco = StepPianificazione.pianifica(OGGI, List.of(),
                DatiDiProva.tempi().completa(10, "PAL01").costruisci());

        assertEquals("2026-10-19", elenco.data());
        assertEquals(List.of(), elenco.giri());
    }

    @Test
    @DisplayName("Tempo fra zone mancante: elaborazione interrotta con errore")
    void tempoFraZoneMancante() {
        List<Ordine> ordini = new ArrayList<>();
        ordini.addAll(DatiDiProva.ordini("NORD", "PAL01"));
        ordini.addAll(DatiDiProva.ordini("SUD", "PAL02"));
        TabellaTempi tempi = DatiDiProva.tempi().completa(10, "PAL01", "PAL02").costruisci();

        ElaborazioneException errore = assertThrows(ElaborazioneException.class,
                () -> StepPianificazione.pianifica(OGGI, ordini, tempi));
        assertTrue(errore.getMessage().contains("Tempo di percorrenza mancante"));
    }

    @Test
    @DisplayName("Tempo fra palestre mancante: elaborazione interrotta con errore")
    void tempoFraPalestreMancante() {
        List<Ordine> ordini = DatiDiProva.ordini("NORD", "PAL01", "PAL02");
        TabellaTempi tempi = DatiDiProva.tempi()
                .andataRitorno("MAG", "PAL01", 10)
                .andataRitorno("MAG", "PAL02", 10)
                .costruisci();

        assertThrows(ElaborazioneException.class, () -> StepPianificazione.pianifica(OGGI, ordini, tempi));
    }

    @Test
    @DisplayName("Composizione e ordine di visita sono funzioni pure: stesso risultato a ogni chiamata")
    void risultatoDeterministico() throws Exception {
        List<Ordine> ordini = new ArrayList<>();
        ordini.addAll(DatiDiProva.ordini("NORD", "PAL03", "PAL01"));
        ordini.addAll(DatiDiProva.ordini("SUD", "PAL02", "PAL04", "PAL05", "PAL06"));
        TabellaTempi tempi = DatiDiProva.tempi()
                .completa(10, tutteLePalestre(ordini))
                .andataRitorno("NORD", "SUD", 15)
                .costruisci();

        ElencoGiri primo = StepPianificazione.pianifica(OGGI, ordini, tempi);
        ElencoGiri secondo = StepPianificazione.pianifica(OGGI, ordini, tempi);

        assertEquals(primo, secondo);
    }

    /** Codici delle palestre del giro, ordinati: verifica la composizione, non la visita. */
    private static List<String> codici(Giro giro) {
        return giro.tappe().stream().map(tappa -> tappa.palestra().codice()).sorted().toList();
    }

    /** Codici delle palestre nell'ordine di visita. */
    private static List<String> ordineDiVisita(Giro giro) {
        return giro.tappe().stream().map(tappa -> tappa.palestra().codice()).toList();
    }

    private static String[] tutteLePalestre(List<Ordine> ordini) {
        return ordini.stream().map(o -> o.palestra().codice()).distinct().toArray(String[]::new);
    }
}
