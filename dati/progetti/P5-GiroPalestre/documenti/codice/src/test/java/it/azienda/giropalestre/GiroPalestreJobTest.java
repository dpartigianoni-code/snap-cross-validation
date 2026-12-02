package it.azienda.giropalestre;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import it.azienda.giropalestre.ingresso.LettoreTempi;
import it.azienda.giropalestre.ingresso.TabellaTempi;
import it.azienda.giropalestre.pianificazione.OrdineVisita;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Elaborazione completa del job, con il Registro ordini reale e i dati di
 * esempio in {@code scambio/}: US01 (pianificazione automatica dei soli ordini
 * validi), US02 (giri per il palmare) e US03 (giri per la fatturazione).
 */
class GiroPalestreJobTest {

    private static final LocalDate GIORNO = LocalDate.of(2026, 10, 19);
    private static final String NOME_ELENCO = "giri_2026-10-19.json";
    private static final Path ESEMPI = Path.of("scambio");

    private static final ObjectMapper MAPPER = new ObjectMapper();

    @TempDir
    Path lavoro;

    private String cartellaRegistroPrecedente;

    @BeforeEach
    void isolaIlRegistroDelComponente() {
        // Il componente scrive il proprio registro sotto la cartella indicata da
        // questa proprieta' di sistema: durante i test va in una cartella temporanea.
        cartellaRegistroPrecedente = System.getProperty("registroordini.cartella");
        System.setProperty("registroordini.cartella", lavoro.toString());
    }

    @AfterEach
    void ripristinaIlRegistroDelComponente() {
        if (cartellaRegistroPrecedente == null) {
            System.clearProperty("registroordini.cartella");
        } else {
            System.setProperty("registroordini.cartella", cartellaRegistroPrecedente);
        }
    }

    @Test
    @DisplayName("Elaborazione completa sui dati di esempio: esito 0, elenco nelle due cartelle")
    void elaborazioneCompleta() throws Exception {
        preparaCartellaDiLavoro(true);

        int esito = GiroPalestreJob.esegui(lavoro, GIORNO);

        assertEquals(GiroPalestreJob.ESITO_RIUSCITA, esito);

        Path perPalmare = lavoro.resolve("uscita/palmare").resolve(NOME_ELENCO);
        Path perFatturazione = lavoro.resolve("uscita/fatturazione").resolve(NOME_ELENCO);
        assertTrue(Files.isRegularFile(perPalmare), "elenco per il palmare mancante");
        assertTrue(Files.isRegularFile(perFatturazione), "elenco per la fatturazione mancante");
        // US03: stessa forma e stesso contenuto dell'elenco inviato al palmare.
        assertArrayEquals(Files.readAllBytes(perPalmare), Files.readAllBytes(perFatturazione));

        JsonNode elenco = MAPPER.readTree(Files.readString(perPalmare, StandardCharsets.UTF_8));
        assertEquals("2026-10-19", elenco.get("data").asText());
        assertTrue(elenco.get("giri").size() > 0, "nessun giro pianificato");
        verificaElenco(elenco);

        // US01: i file passati al componente sono stati spostati con lo stesso nome.
        assertEquals(List.of(), nomiDeiFile(lavoro.resolve("arrivi")));
        assertEquals(nomiDeiFile(ESEMPI.resolve("arrivi")), nomiDeiFile(lavoro.resolve("arrivi/elaborati")));

        assertTrue(Files.isRegularFile(lavoro.resolve("log/giropalestre.log")), "log tecnico mancante");
    }

    @Test
    @DisplayName("Tutte le palestre con ordini validi sono in un giro, al massimo 5 per giro")
    void tutteLePalestreConOrdiniValidi() throws Exception {
        preparaCartellaDiLavoro(true);

        assertEquals(GiroPalestreJob.ESITO_RIUSCITA, GiroPalestreJob.esegui(lavoro, GIORNO));

        JsonNode elenco = MAPPER.readTree(
                Files.readString(lavoro.resolve("uscita/palmare").resolve(NOME_ELENCO), StandardCharsets.UTF_8));

        List<String> palestre = new ArrayList<>();
        for (JsonNode giro : elenco.get("giri")) {
            assertTrue(giro.get("tappe").size() <= 5, "giro con piu' di 5 palestre");
            for (JsonNode tappa : giro.get("tappe")) {
                palestre.add(tappa.get("palestra").get("codice").asText());
            }
        }
        assertEquals(palestre.size(), palestre.stream().distinct().count(),
                "una palestra compare in piu' di una tappa");
        // I dati di esempio contengono ordini delle 10 palestre: quelli scartati dal
        // componente non vengono pianificati, quindi le palestre sono al massimo 10.
        assertFalse(palestre.isEmpty());
        assertTrue(palestre.size() <= 10);
    }

    @Test
    @DisplayName("Nessun file in arrivo: elenco con giri vuoto ed esito 0")
    void nessunFileInArrivo() throws Exception {
        preparaCartellaDiLavoro(false);
        Files.createDirectories(lavoro.resolve("arrivi"));

        int esito = GiroPalestreJob.esegui(lavoro, GIORNO);

        assertEquals(GiroPalestreJob.ESITO_RIUSCITA, esito);
        JsonNode elenco = MAPPER.readTree(
                Files.readString(lavoro.resolve("uscita/palmare").resolve(NOME_ELENCO), StandardCharsets.UTF_8));
        assertEquals("2026-10-19", elenco.get("data").asText());
        assertEquals(0, elenco.get("giri").size());
    }

    @Test
    @DisplayName("File dei tempi mancante: esito 1, nessuna uscita e file non spostati")
    void tempiMancanti() throws Exception {
        preparaCartellaDiLavoro(true);
        Files.delete(lavoro.resolve("dati/tempi.csv"));

        int esito = GiroPalestreJob.esegui(lavoro, GIORNO);

        assertEquals(GiroPalestreJob.ESITO_ERRORE, esito);
        assertFalse(Files.exists(lavoro.resolve("uscita/palmare").resolve(NOME_ELENCO)));
        assertFalse(Files.exists(lavoro.resolve("uscita/fatturazione").resolve(NOME_ELENCO)));
        assertEquals(nomiDeiFile(ESEMPI.resolve("arrivi")), nomiDeiFile(lavoro.resolve("arrivi")));
        assertFalse(Files.exists(lavoro.resolve("arrivi/elaborati")));
        assertTrue(Files.readString(lavoro.resolve("log/giropalestre.log"), StandardCharsets.UTF_8)
                .contains("File dei tempi non trovato"));
    }

    @Test
    @DisplayName("Un tempo di percorrenza mancante: esito 1, nessuna uscita e file non spostati")
    void unTempoMancante() throws Exception {
        preparaCartellaDiLavoro(true);
        Path tempi = lavoro.resolve("dati/tempi.csv");
        List<String> righe = new ArrayList<>(Files.readAllLines(tempi, StandardCharsets.UTF_8));
        righe.removeIf(riga -> riga.startsWith("MAG;PAL09;"));
        Files.write(tempi, righe, StandardCharsets.UTF_8);

        int esito = GiroPalestreJob.esegui(lavoro, GIORNO);

        assertEquals(GiroPalestreJob.ESITO_ERRORE, esito);
        assertFalse(Files.exists(lavoro.resolve("uscita/palmare").resolve(NOME_ELENCO)));
        assertEquals(nomiDeiFile(ESEMPI.resolve("arrivi")), nomiDeiFile(lavoro.resolve("arrivi")));
        assertTrue(Files.readString(lavoro.resolve("log/giropalestre.log"), StandardCharsets.UTF_8)
                .contains("Tempo di percorrenza mancante"));
    }

    @Test
    @DisplayName("Cartella di arrivo inesistente: esito 1")
    void cartellaDiArrivoMancante() throws Exception {
        preparaCartellaDiLavoro(false);

        assertEquals(GiroPalestreJob.ESITO_ERRORE, GiroPalestreJob.esegui(lavoro, GIORNO));
        assertFalse(Files.exists(lavoro.resolve("uscita/palmare").resolve(NOME_ELENCO)));
    }

    @Test
    @DisplayName("Ripetendo il job dopo un errore l'elaborazione va a termine")
    void ripetizioneDopoErrore() throws Exception {
        preparaCartellaDiLavoro(true);
        Path tempi = lavoro.resolve("dati/tempi.csv");
        Path salvataggio = lavoro.resolve("tempi-salvati.csv");
        Files.move(tempi, salvataggio);

        assertEquals(GiroPalestreJob.ESITO_ERRORE, GiroPalestreJob.esegui(lavoro, GIORNO));

        Files.move(salvataggio, tempi);
        assertEquals(GiroPalestreJob.ESITO_RIUSCITA, GiroPalestreJob.esegui(lavoro, GIORNO));
        assertTrue(Files.isRegularFile(lavoro.resolve("uscita/palmare").resolve(NOME_ELENCO)));
        assertEquals(List.of(), nomiDeiFile(lavoro.resolve("arrivi")));
    }

    /** Ogni giro rispetta le regole: durata minima, posizioni, zone, dati delle tappe. */
    private void verificaElenco(JsonNode elenco) throws Exception {
        TabellaTempi tempi = LettoreTempi.leggi(lavoro.resolve("dati/tempi.csv"));
        int numeroAtteso = 1;
        for (JsonNode giro : elenco.get("giri")) {
            assertEquals(numeroAtteso++, giro.get("numero_giro").asInt());

            List<String> visita = new ArrayList<>();
            int posizioneAttesa = 1;
            for (JsonNode tappa : giro.get("tappe")) {
                assertEquals(posizioneAttesa++, tappa.get("posizione").asInt());
                JsonNode palestra = tappa.get("palestra");
                assertTrue(palestra.hasNonNull("codice"));
                assertTrue(palestra.hasNonNull("nome"));
                assertTrue(palestra.hasNonNull("indirizzo"));
                assertFalse(palestra.has("zona"), "la zona non va nella tappa ma nel giro");
                assertTrue(tappa.get("ordini").size() > 0, "tappa senza ordini");
                for (JsonNode ordine : tappa.get("ordini")) {
                    assertTrue(ordine.hasNonNull("numero_ordine"));
                    assertTrue(ordine.hasNonNull("data_ordine"));
                    assertTrue(ordine.get("prodotti").size() > 0, "ordine senza prodotti");
                    for (JsonNode prodotto : ordine.get("prodotti")) {
                        assertTrue(prodotto.hasNonNull("codice"));
                        assertTrue(prodotto.hasNonNull("descrizione"));
                        assertTrue(prodotto.get("quantita").isInt());
                    }
                }
                visita.add(palestra.get("codice").asText());
            }

            // US02: nessun altro ordine di visita delle stesse palestre dura meno.
            int durata = giro.get("durata_minuti").asInt();
            assertEquals(durata, OrdineVisita.durata(visita, tempi));
            for (List<String> candidata : OrdineVisita.permutazioniLessicografiche(visita.stream().sorted().toList())) {
                assertTrue(OrdineVisita.durata(candidata, tempi) >= durata,
                        "giro " + giro.get("numero_giro") + ": esiste un ordine di visita piu' breve "
                                + candidata);
            }

            List<String> zone = new ArrayList<>();
            giro.get("zone").forEach(zona -> zone.add(zona.asText()));
            assertEquals(zone.stream().sorted().toList(), zone, "zone non in ordine alfabetico");
            assertEquals(zone.stream().distinct().toList(), zone, "zone ripetute");
            assertFalse(zone.isEmpty());
        }
    }

    /**
     * Prepara la cartella di lavoro con la configurazione del progetto e il file
     * dei tempi di esempio; con {@code conOrdini} copia anche i file degli ordini.
     */
    private void preparaCartellaDiLavoro(boolean conOrdini) throws IOException {
        copia(Path.of("config", "giropalestre.properties"), lavoro.resolve("config/giropalestre.properties"));
        copiaCartella(ESEMPI.resolve("dati"), lavoro.resolve("dati"));
        if (conOrdini) {
            copiaCartella(ESEMPI.resolve("arrivi"), lavoro.resolve("arrivi"));
        }
    }

    private static void copiaCartella(Path origine, Path destinazione) throws IOException {
        Files.createDirectories(destinazione);
        try (Stream<Path> contenuto = Files.list(origine)) {
            for (Path file : contenuto.filter(Files::isRegularFile).toList()) {
                Files.copy(file, destinazione.resolve(file.getFileName().toString()));
            }
        }
    }

    private static void copia(Path origine, Path destinazione) throws IOException {
        Files.createDirectories(destinazione.getParent());
        Files.copy(origine, destinazione);
    }

    private static List<String> nomiDeiFile(Path cartella) throws IOException {
        if (!Files.isDirectory(cartella)) {
            return List.of();
        }
        try (Stream<Path> contenuto = Files.list(cartella)) {
            return contenuto.filter(Files::isRegularFile)
                    .map(p -> p.getFileName().toString()).sorted().toList();
        }
    }
}
