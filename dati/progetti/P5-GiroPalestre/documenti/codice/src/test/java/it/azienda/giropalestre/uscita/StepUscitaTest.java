package it.azienda.giropalestre.uscita;

import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.modello.ElencoGiri;
import it.azienda.giropalestre.modello.Giro;
import it.azienda.giropalestre.modello.OrdineConsegna;
import it.azienda.giropalestre.modello.PalestraTappa;
import it.azienda.giropalestre.modello.Prodotto;
import it.azienda.giropalestre.modello.Tappa;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** US03 - elenco dei giri scritto nelle due cartelle di uscita. */
class StepUscitaTest {

    @TempDir
    Path cartella;

    private static ElencoGiri elencoDiProva() {
        return new ElencoGiri("2026-10-19", List.of(new Giro(1, List.of("NORD"), 57,
                List.of(new Tappa(1,
                        new PalestraTappa("P03", "Fit Center Nord", "Via Roma 12, Milano"),
                        List.of(new OrdineConsegna("A-2026-0412", "2026-10-18",
                                List.of(new Prodotto("INT-050", "Proteine whey 1 kg", 6)))))))));
    }

    @Test
    @DisplayName("Il nome del file e' giri_ + data + .json")
    void nomeDelFile() {
        assertEquals("giri_2026-10-19.json", StepUscita.nomeFile("2026-10-19"));
    }

    @Test
    @DisplayName("Il JSON ha le proprieta' e la gerarchia del formato di uscita")
    void formatoDelJson() throws Exception {
        String json = new String(StepUscita.serializza(elencoDiProva()), StandardCharsets.UTF_8);

        assertEquals("""
                {
                  "data" : "2026-10-19",
                  "giri" : [
                    {
                      "numero_giro" : 1,
                      "zone" : [
                        "NORD"
                      ],
                      "durata_minuti" : 57,
                      "tappe" : [
                        {
                          "posizione" : 1,
                          "palestra" : {
                            "codice" : "P03",
                            "nome" : "Fit Center Nord",
                            "indirizzo" : "Via Roma 12, Milano"
                          },
                          "ordini" : [
                            {
                              "numero_ordine" : "A-2026-0412",
                              "data_ordine" : "2026-10-18",
                              "prodotti" : [
                                {
                                  "codice" : "INT-050",
                                  "descrizione" : "Proteine whey 1 kg",
                                  "quantita" : 6
                                }
                              ]
                            }
                          ]
                        }
                      ]
                    }
                  ]
                }
                """, json);
        assertFalse(json.contains("zona"), "la zona della palestra non compare nelle tappe");
    }

    @Test
    @DisplayName("Palmare e fatturazione ricevono lo stesso file, byte per byte")
    void dueCopieIdentiche() throws Exception {
        Path palmare = cartella.resolve("uscita/palmare");
        Path fatturazione = cartella.resolve("uscita/fatturazione");

        List<Path> scritti = StepUscita.scriviElenco(elencoDiProva(), palmare, fatturazione);

        assertEquals(List.of(palmare.resolve("giri_2026-10-19.json"),
                fatturazione.resolve("giri_2026-10-19.json")), scritti);
        assertArrayEquals(Files.readAllBytes(scritti.get(0)), Files.readAllBytes(scritti.get(1)));
        assertArrayEquals(StepUscita.serializza(elencoDiProva()), Files.readAllBytes(scritti.get(0)));
    }

    @Test
    @DisplayName("Nessun file parziale resta nelle cartelle di uscita")
    void nessunFileParziale() throws Exception {
        Path palmare = cartella.resolve("palmare");
        StepUscita.scriviElenco(elencoDiProva(), palmare, cartella.resolve("fatturazione"));

        try (Stream<Path> contenuto = Files.list(palmare)) {
            assertEquals(List.of("giri_2026-10-19.json"),
                    contenuto.map(p -> p.getFileName().toString()).sorted().toList());
        }
    }

    @Test
    @DisplayName("Una nuova esecuzione dello stesso giorno sostituisce l'elenco precedente")
    void riscritturaDelloStessoGiorno() throws Exception {
        Path palmare = cartella.resolve("palmare");
        Path fatturazione = cartella.resolve("fatturazione");
        StepUscita.scriviElenco(new ElencoGiri("2026-10-19", List.of()), palmare, fatturazione);

        StepUscita.scriviElenco(elencoDiProva(), palmare, fatturazione);

        String json = Files.readString(palmare.resolve("giri_2026-10-19.json"), StandardCharsets.UTF_8);
        assertTrue(json.contains("\"numero_giro\" : 1"));
    }

    @Test
    @DisplayName("Elenco senza giri: scritto comunque con giri vuoto")
    void elencoSenzaGiri() throws Exception {
        List<Path> scritti = StepUscita.scriviElenco(new ElencoGiri("2026-10-19", List.of()),
                cartella.resolve("palmare"), cartella.resolve("fatturazione"));

        assertEquals("""
                {
                  "data" : "2026-10-19",
                  "giri" : [ ]
                }
                """, Files.readString(scritti.get(0), StandardCharsets.UTF_8));
    }

    @Test
    @DisplayName("Scrittura impossibile: errore, nessun file di uscita")
    void scritturaImpossibile() throws Exception {
        Path ostacolo = cartella.resolve("palmare");
        Files.writeString(ostacolo, "non e' una cartella");

        assertThrows(ElaborazioneException.class, () -> StepUscita.scriviElenco(elencoDiProva(),
                ostacolo, cartella.resolve("fatturazione")));
    }

    @Test
    @DisplayName("I file letti sono spostati in arrivi/elaborati con lo stesso nome")
    void spostamentoDeiFileLetti() throws Exception {
        Path arrivi = Files.createDirectories(cartella.resolve("arrivi"));
        Path primo = Files.writeString(arrivi.resolve("A_PAL01.csv"), "x");
        Path secondo = Files.writeString(arrivi.resolve("C_PAL08.xml"), "y");
        Path elaborati = cartella.resolve("arrivi/elaborati");

        StepUscita.spostaElaborati(List.of(primo, secondo), elaborati);

        assertFalse(Files.exists(primo));
        assertFalse(Files.exists(secondo));
        assertEquals("x", Files.readString(elaborati.resolve("A_PAL01.csv")));
        assertEquals("y", Files.readString(elaborati.resolve("C_PAL08.xml")));
    }

    @Test
    @DisplayName("Un file con lo stesso nome gia' elaborato viene sostituito")
    void spostamentoConNomeGiaPresente() throws Exception {
        Path arrivi = Files.createDirectories(cartella.resolve("arrivi"));
        Path elaborati = Files.createDirectories(cartella.resolve("arrivi/elaborati"));
        Files.writeString(elaborati.resolve("A_PAL01.csv"), "vecchio");
        Path nuovo = Files.writeString(arrivi.resolve("A_PAL01.csv"), "nuovo");

        StepUscita.spostaElaborati(List.of(nuovo), elaborati);

        assertEquals("nuovo", Files.readString(elaborati.resolve("A_PAL01.csv")));
    }
}
