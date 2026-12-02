package it.azienda.giropalestre.ingresso;

import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.modello.Ordine;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Ingresso 1 - JSON degli ordini validi restituito dal Registro ordini. */
class LettoreOrdiniValidiTest {

    private static final String UN_ORDINE = """
            [
              {
                "numero_ordine": "A-2026-0412",
                "data_ordine": "2026-10-18",
                "palestra": { "codice": "P03", "nome": "Fit Center Nord",
                              "indirizzo": "Via Roma 12, Milano", "zona": "NORD" },
                "prodotti": [
                  { "codice": "INT-050", "descrizione": "Proteine whey 1 kg", "quantita": 6 },
                  { "codice": "INT-051", "descrizione": "Creatina 500 g", "quantita": 2 }
                ]
              }
            ]
            """;

    @Test
    @DisplayName("Legge le nove proprieta' del formato di scambio")
    void leggeLeNoveProprieta() throws Exception {
        List<Ordine> ordini = LettoreOrdiniValidi.leggi(UN_ORDINE);

        assertEquals(1, ordini.size());
        Ordine ordine = ordini.get(0);
        assertEquals("A-2026-0412", ordine.numeroOrdine());
        assertEquals("2026-10-18", ordine.dataOrdine());
        assertEquals("P03", ordine.palestra().codice());
        assertEquals("Fit Center Nord", ordine.palestra().nome());
        assertEquals("Via Roma 12, Milano", ordine.palestra().indirizzo());
        assertEquals("NORD", ordine.palestra().zona());
        assertEquals(2, ordine.prodotti().size());
        assertEquals("INT-050", ordine.prodotti().get(0).codice());
        assertEquals("Proteine whey 1 kg", ordine.prodotti().get(0).descrizione());
        assertEquals(6, ordine.prodotti().get(0).quantita());
        assertEquals("INT-051", ordine.prodotti().get(1).codice());
    }

    @Test
    @DisplayName("Nessun ordine valido: array vuoto, nessun errore")
    void arrayVuoto() throws Exception {
        assertEquals(List.of(), LettoreOrdiniValidi.leggi("[]"));
    }

    @Test
    @DisplayName("Proprieta' non previste: ignorate, l'ordine resta pianificabile")
    void proprietaInAggiunta() throws Exception {
        List<Ordine> ordini = LettoreOrdiniValidi.leggi("""
                [ { "numero_ordine": "A-1", "data_ordine": "2026-10-18", "nota_interna": "x",
                    "palestra": { "codice": "P01", "nome": "N", "indirizzo": "I", "zona": "Z" },
                    "prodotti": [ { "codice": "C", "descrizione": "D", "quantita": 1 } ] } ]
                """);

        assertEquals(1, ordini.size());
        assertEquals("A-1", ordini.get(0).numeroOrdine());
    }

    @Test
    @DisplayName("JSON non valido: errore")
    void jsonNonValido() {
        assertThrows(ElaborazioneException.class, () -> LettoreOrdiniValidi.leggi("{ non json"));
        assertThrows(ElaborazioneException.class, () -> LettoreOrdiniValidi.leggi("  "));
    }

    @Test
    @DisplayName("Ordine senza codice o zona della palestra: non e' collocabile in un giro")
    void palestraIncompleta() {
        String senzaCodice = """
                [ { "numero_ordine": "A-1", "data_ordine": "2026-10-18",
                    "palestra": { "nome": "N", "indirizzo": "I", "zona": "Z" }, "prodotti": [] } ]
                """;
        ElaborazioneException errore =
                assertThrows(ElaborazioneException.class, () -> LettoreOrdiniValidi.leggi(senzaCodice));
        assertTrue(errore.getMessage().contains("palestra.codice"));

        String senzaZona = """
                [ { "numero_ordine": "A-1", "data_ordine": "2026-10-18",
                    "palestra": { "codice": "P01", "nome": "N", "indirizzo": "I" }, "prodotti": [] } ]
                """;
        assertTrue(assertThrows(ElaborazioneException.class, () -> LettoreOrdiniValidi.leggi(senzaZona))
                .getMessage().contains("palestra.zona"));
    }
}
