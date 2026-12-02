package it.azienda.giropalestre.ingresso;

import it.azienda.giropalestre.ElaborazioneException;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Ingresso 2 - file dei tempi di percorrenza (dati/tempi.csv). */
class LettoreTempiTest {

    @TempDir
    Path cartella;

    private Path scrivi(String contenuto) throws IOException {
        Path file = cartella.resolve("tempi.csv");
        Files.writeString(file, contenuto, StandardCharsets.UTF_8);
        return file;
    }

    @Test
    @DisplayName("Legge i tre tipi di tratta: magazzino-palestra, palestra-palestra, zona-zona")
    void leggeITreTipiDiTratta() throws Exception {
        TabellaTempi tempi = LettoreTempi.leggi(scrivi("""
                partenza;arrivo;minuti
                MAG;PAL03;14
                PAL03;MAG;16
                PAL03;PAL07;9
                NORD;CENTRO;12
                """));

        assertEquals(4, tempi.dimensione());
        assertEquals(14, tempi.minuti("MAG", "PAL03"));
        assertEquals(9, tempi.minuti("PAL03", "PAL07"));
        assertEquals(12, tempi.minuti("NORD", "CENTRO"));
    }

    @Test
    @DisplayName("Il tempo puo' essere diverso nei due sensi")
    void tempoDiversoNeiDueSensi() throws Exception {
        TabellaTempi tempi = LettoreTempi.leggi(scrivi("""
                partenza;arrivo;minuti
                MAG;PAL03;14
                PAL03;MAG;16
                """));

        assertEquals(14, tempi.minuti("MAG", "PAL03"));
        assertEquals(16, tempi.minuti("PAL03", "MAG"));
    }

    @Test
    @DisplayName("Una tratta assente e' segnalata come tempo mancante")
    void trattaAssente() throws Exception {
        TabellaTempi tempi = LettoreTempi.leggi(scrivi("""
                partenza;arrivo;minuti
                MAG;PAL03;14
                """));

        assertFalse(tempi.contiene("PAL03", "MAG"));
        ElaborazioneException errore =
                assertThrows(ElaborazioneException.class, () -> tempi.minuti("PAL03", "MAG"));
        assertTrue(errore.getMessage().contains("Tempo di percorrenza mancante"));
    }

    @Test
    @DisplayName("Righe vuote ignorate e BOM iniziale accettato")
    void righeVuoteEBom() throws Exception {
        TabellaTempi tempi = LettoreTempi.leggi(scrivi("﻿partenza;arrivo;minuti\n\nMAG;PAL01;7\n\n"));

        assertEquals(1, tempi.dimensione());
        assertEquals(7, tempi.minuti("MAG", "PAL01"));
    }

    @Test
    @DisplayName("File dei tempi mancante: errore")
    void fileMancante() {
        Path inesistente = cartella.resolve("assente.csv");
        ElaborazioneException errore =
                assertThrows(ElaborazioneException.class, () -> LettoreTempi.leggi(inesistente));
        assertTrue(errore.getMessage().contains("non trovato"));
    }

    @Test
    @DisplayName("Intestazione inattesa: errore")
    void intestazioneInattesa() throws Exception {
        Path file = scrivi("da;a;tempo\nMAG;PAL01;7\n");
        ElaborazioneException errore =
                assertThrows(ElaborazioneException.class, () -> LettoreTempi.leggi(file));
        assertTrue(errore.getMessage().contains("Intestazione inattesa"));
    }

    @Test
    @DisplayName("Numero di campi diverso da tre: errore")
    void campiErrati() throws Exception {
        Path file = scrivi("partenza;arrivo;minuti\nMAG;PAL01\n");
        assertThrows(ElaborazioneException.class, () -> LettoreTempi.leggi(file));
    }

    @Test
    @DisplayName("Minuti non interi o negativi: errore")
    void minutiNonValidi() throws Exception {
        Path testo = scrivi("partenza;arrivo;minuti\nMAG;PAL01;dodici\n");
        assertThrows(ElaborazioneException.class, () -> LettoreTempi.leggi(testo));

        Path negativo = cartella.resolve("negativo.csv");
        Files.writeString(negativo, "partenza;arrivo;minuti\nMAG;PAL01;-3\n", StandardCharsets.UTF_8);
        assertThrows(ElaborazioneException.class, () -> LettoreTempi.leggi(negativo));
    }

    @Test
    @DisplayName("Due tempi diversi per la stessa tratta: errore, nessuna scelta implicita")
    void trattaRipetutaInConflitto() throws Exception {
        Path file = scrivi("partenza;arrivo;minuti\nMAG;PAL01;7\nMAG;PAL01;9\n");
        ElaborazioneException errore =
                assertThrows(ElaborazioneException.class, () -> LettoreTempi.leggi(file));
        assertTrue(errore.getMessage().contains("due tempi diversi"));
    }

    @Test
    @DisplayName("File senza alcuna tratta: errore")
    void fileSenzaTratte() throws Exception {
        Path file = scrivi("partenza;arrivo;minuti\n");
        assertThrows(ElaborazioneException.class, () -> LettoreTempi.leggi(file));
    }

    @Test
    @DisplayName("Il file dei tempi di esempio in scambio/ e' leggibile e completo per le 10 palestre")
    void fileDiEsempio() throws Exception {
        Path esempio = Path.of("scambio", "dati", "tempi.csv");
        TabellaTempi tempi = LettoreTempi.leggi(esempio);

        for (int i = 1; i <= 10; i++) {
            String codice = String.format("PAL%02d", i);
            assertTrue(tempi.contiene("MAG", codice), "manca MAG->" + codice);
            assertTrue(tempi.contiene(codice, "MAG"), "manca " + codice + "->MAG");
        }
        assertTrue(tempi.contiene("NORD", "SUD"));
    }
}
