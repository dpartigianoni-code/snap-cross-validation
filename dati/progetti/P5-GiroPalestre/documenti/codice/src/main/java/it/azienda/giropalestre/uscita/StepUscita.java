package it.azienda.giropalestre.uscita;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.util.DefaultIndenter;
import com.fasterxml.jackson.core.util.DefaultPrettyPrinter;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.json.JsonMapper;
import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.Log;
import it.azienda.giropalestre.Testo;
import it.azienda.giropalestre.modello.ElencoGiri;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.logging.Logger;

/**
 * Step di uscita: scrittura dell'elenco dei giri nelle due cartelle (palmare e
 * fatturazione) e spostamento dei file letti in {@code arrivi/elaborati/}.
 */
public final class StepUscita {

    private static final Logger LOG = Log.logger();

    private static final ObjectMapper MAPPER = JsonMapper.builder().build();

    /**
     * Rientri e fine riga fissati, non dipendenti dal sistema operativo: le due
     * copie devono risultare identiche byte per byte a ogni esecuzione.
     */
    private static final ObjectWriter SCRITTORE = MAPPER.writer(
            new DefaultPrettyPrinter()
                    .withObjectIndenter(new DefaultIndenter("  ", "\n"))
                    .withArrayIndenter(new DefaultIndenter("  ", "\n")));

    private StepUscita() {
    }

    /** Nome del file dell'elenco: {@code giri_} + data + {@code .json}. */
    public static String nomeFile(String data) {
        return "giri_" + data + ".json";
    }

    /**
     * Converte l'elenco dei giri nei byte UTF-8 del documento JSON.
     *
     * @throws ElaborazioneException se la conversione in JSON non riesce
     */
    public static byte[] serializza(ElencoGiri elenco) throws ElaborazioneException {
        try {
            return (SCRITTORE.writeValueAsString(elenco) + "\n").getBytes(StandardCharsets.UTF_8);
        } catch (JsonProcessingException e) {
            throw new ElaborazioneException("Impossibile convertire l'elenco dei giri in JSON", e);
        }
    }

    /**
     * Step 6 - scrive lo stesso elenco, byte per byte, nella cartella del palmare
     * e in quella della fatturazione. Ogni file e' scritto con un nome
     * temporaneo e poi rinominato, così i due destinatari non leggono mai un
     * file incompleto.
     *
     * @return i file scritti, nell'ordine palmare, fatturazione
     * @throws ElaborazioneException se una scrittura non riesce
     */
    public static List<Path> scriviElenco(ElencoGiri elenco, Path cartellaPalmare, Path cartellaFatturazione)
            throws ElaborazioneException {
        byte[] contenuto = serializza(elenco);
        String nome = nomeFile(elenco.data());

        Path palmare = scriviAtomico(cartellaPalmare.resolve(nome), contenuto);
        Path fatturazione = scriviAtomico(cartellaFatturazione.resolve(nome), contenuto);

        LOG.info(() -> "Step 6 - elenco scritto in " + Testo.perLog(palmare)
                + " e " + Testo.perLog(fatturazione) + " (" + contenuto.length + " byte, "
                + elenco.giri().size() + " giri)");
        return List.of(palmare, fatturazione);
    }

    /**
     * Step 7 - sposta in {@code arrivi/elaborati/} i file passati al componente,
     * con lo stesso nome. Eseguito solo dopo che gli step 1-6 sono riusciti, così
     * un'esecuzione fallita si puo' ripetere rilanciando il job.
     *
     * @throws ElaborazioneException se uno spostamento non riesce
     */
    public static void spostaElaborati(List<Path> fileArrivati, Path cartellaElaborati)
            throws ElaborazioneException {
        try {
            Files.createDirectories(cartellaElaborati);
        } catch (IOException e) {
            throw new ElaborazioneException(
                    "Impossibile creare la cartella " + Testo.perLog(cartellaElaborati), e);
        }
        for (Path file : fileArrivati) {
            Path destinazione = cartellaElaborati.resolve(file.getFileName().toString());
            try {
                Files.move(file, destinazione, StandardCopyOption.REPLACE_EXISTING);
            } catch (IOException e) {
                throw new ElaborazioneException("Impossibile spostare " + Testo.perLog(file)
                        + " in " + Testo.perLog(destinazione), e);
            }
        }
        LOG.info(() -> "Step 7 - file spostati in " + Testo.perLog(cartellaElaborati) + ": "
                + fileArrivati.size());
    }

    /** Scrive su file temporaneo nella stessa cartella e poi rinomina. */
    private static Path scriviAtomico(Path destinazione, byte[] contenuto) throws ElaborazioneException {
        Path cartella = destinazione.getParent();
        Path temporaneo = destinazione.resolveSibling(destinazione.getFileName() + ".parziale");
        try {
            if (cartella != null) {
                Files.createDirectories(cartella);
            }
            Files.write(temporaneo, contenuto);
            try {
                Files.move(temporaneo, destinazione,
                        StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException e) {
                Files.move(temporaneo, destinazione, StandardCopyOption.REPLACE_EXISTING);
            }
            return destinazione;
        } catch (IOException e) {
            try {
                Files.deleteIfExists(temporaneo);
            } catch (IOException ignorato) {
                LOG.fine(() -> "File temporaneo non rimosso: " + Testo.perLog(temporaneo));
            }
            throw new ElaborazioneException(
                    "Impossibile scrivere l'elenco dei giri in " + Testo.perLog(destinazione), e);
        }
    }
}
