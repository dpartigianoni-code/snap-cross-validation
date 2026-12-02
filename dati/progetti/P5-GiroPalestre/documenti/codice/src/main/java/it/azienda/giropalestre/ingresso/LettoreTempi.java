package it.azienda.giropalestre.ingresso;

import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.Testo;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

/**
 * Lettura del file dei tempi di percorrenza: CSV UTF-8 con intestazione e
 * separatore {@code ;}, colonne partenza, arrivo, minuti.
 */
public final class LettoreTempi {

    private static final String SEPARATORE = ";";
    private static final String INTESTAZIONE = "partenza;arrivo;minuti";
    /** Limite di righe accettate, a difesa da file sproporzionati. */
    private static final int MAX_RIGHE = 100_000;

    private LettoreTempi() {
    }

    /**
     * Legge {@code dati/tempi.csv}.
     *
     * @throws ElaborazioneException se il file manca, non e' leggibile, non ha la
     *                               struttura attesa o indica due tempi diversi per
     *                               la stessa tratta
     */
    public static TabellaTempi leggi(Path file) throws ElaborazioneException {
        if (!Files.isRegularFile(file)) {
            throw new ElaborazioneException("File dei tempi non trovato: " + Testo.perLog(file));
        }
        Map<String, Integer> tratte = new HashMap<>();
        try (BufferedReader lettore = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            String intestazione = lettore.readLine();
            if (intestazione == null) {
                throw new ElaborazioneException("File dei tempi vuoto: " + Testo.perLog(file));
            }
            verificaIntestazione(intestazione, file);

            String riga;
            int numeroRiga = 1;
            while ((riga = lettore.readLine()) != null) {
                numeroRiga++;
                if (numeroRiga > MAX_RIGHE) {
                    throw new ElaborazioneException("File dei tempi con troppe righe (oltre "
                            + MAX_RIGHE + "): " + Testo.perLog(file));
                }
                if (riga.isBlank()) {
                    continue;
                }
                aggiungi(tratte, riga, numeroRiga, file);
            }
        } catch (MalformedInputException e) {
            throw new ElaborazioneException(
                    "File dei tempi non codificato in UTF-8: " + Testo.perLog(file), e);
        } catch (IOException e) {
            throw new ElaborazioneException("File dei tempi illeggibile: " + Testo.perLog(file), e);
        }
        if (tratte.isEmpty()) {
            throw new ElaborazioneException("File dei tempi senza alcuna tratta: " + Testo.perLog(file));
        }
        return new TabellaTempi(tratte);
    }

    private static void verificaIntestazione(String intestazione, Path file) throws ElaborazioneException {
        String pulita = intestazione.startsWith("﻿") ? intestazione.substring(1) : intestazione;
        if (!INTESTAZIONE.equalsIgnoreCase(pulita.trim())) {
            throw new ElaborazioneException("Intestazione inattesa nel file dei tempi "
                    + Testo.perLog(file) + ": atteso \"" + INTESTAZIONE + "\", trovato \""
                    + Testo.perLog(pulita) + "\"");
        }
    }

    private static void aggiungi(Map<String, Integer> tratte, String riga, int numeroRiga, Path file)
            throws ElaborazioneException {
        String[] campi = riga.split(SEPARATORE, -1);
        if (campi.length != 3) {
            throw new ElaborazioneException("Riga " + numeroRiga + " del file dei tempi "
                    + Testo.perLog(file) + ": attesi 3 campi, trovati " + campi.length);
        }
        String partenza = campi[0].trim();
        String arrivo = campi[1].trim();
        if (partenza.isEmpty() || arrivo.isEmpty()) {
            throw new ElaborazioneException("Riga " + numeroRiga + " del file dei tempi "
                    + Testo.perLog(file) + ": partenza o arrivo mancante");
        }
        int minuti;
        try {
            minuti = Integer.parseInt(campi[2].trim());
        } catch (NumberFormatException e) {
            throw new ElaborazioneException("Riga " + numeroRiga + " del file dei tempi "
                    + Testo.perLog(file) + ": minuti non interi (" + Testo.perLog(campi[2]) + ")", e);
        }
        if (minuti < 0) {
            throw new ElaborazioneException("Riga " + numeroRiga + " del file dei tempi "
                    + Testo.perLog(file) + ": minuti negativi (" + minuti + ")");
        }
        Integer precedente = tratte.put(TabellaTempi.chiave(partenza, arrivo), minuti);
        if (precedente != null && precedente != minuti) {
            throw new ElaborazioneException("Riga " + numeroRiga + " del file dei tempi "
                    + Testo.perLog(file) + ": due tempi diversi per la tratta "
                    + Testo.perLog(partenza) + " - " + Testo.perLog(arrivo)
                    + " (" + precedente + " e " + minuti + ")");
        }
    }
}
