package it.azienda.giropalestre.ingresso;

import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.Log;
import it.azienda.giropalestre.Testo;
import it.azienda.giropalestre.modello.Ordine;
import it.azienda.registroordini.RegistroOrdini;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.logging.Logger;
import java.util.stream.Stream;

/**
 * Step di ingresso del job: elenco dei file arrivati, chiamata al Registro
 * ordini e lettura dei tempi di percorrenza.
 */
public final class StepIngresso {

    private static final Logger LOG = Log.logger();

    private StepIngresso() {
    }

    /**
     * Elenca i file presenti nella cartella di arrivo, in ordine alfabetico di
     * nome. Le sottocartelle (fra cui {@code elaborati/}) sono ignorate.
     *
     * @throws ElaborazioneException se la cartella non esiste o non e' leggibile
     */
    public static List<Path> elencaFileArrivati(Path cartellaArrivi) throws ElaborazioneException {
        if (!Files.isDirectory(cartellaArrivi)) {
            throw new ElaborazioneException(
                    "Cartella di arrivo non trovata: " + Testo.perLog(cartellaArrivi));
        }
        List<Path> file = new ArrayList<>();
        try (Stream<Path> contenuto = Files.list(cartellaArrivi)) {
            contenuto.filter(Files::isRegularFile).forEach(file::add);
        } catch (IOException e) {
            throw new ElaborazioneException(
                    "Cartella di arrivo illeggibile: " + Testo.perLog(cartellaArrivi), e);
        }
        file.sort(Comparator.comparing(p -> p.getFileName().toString()));
        LOG.info(() -> "Step 1 - file in arrivo: " + file.size());
        for (Path p : file) {
            LOG.info(() -> "  file: " + Testo.perLog(p.getFileName()));
        }
        return List.copyOf(file);
    }

    /**
     * Passa al Registro ordini tutti i file arrivati, delle tre tipologie di
     * gestionale, e restituisce gli ordini che il componente dichiara validi.
     * Il job non ripete alcun controllo su di essi.
     *
     * @throws ElaborazioneException se il componente non riesce a elaborare o
     *                               restituisce un JSON non conforme
     */
    public static List<Ordine> chiamaRegistroOrdini(List<Path> fileArrivati) throws ElaborazioneException {
        String json;
        try {
            json = RegistroOrdini.elabora(fileArrivati);
        } catch (IOException e) {
            throw new ElaborazioneException("Il Registro ordini non ha potuto elaborare i file arrivati", e);
        }
        List<Ordine> ordini = LettoreOrdiniValidi.leggi(json);
        LOG.info(() -> "Step 2 - ordini validi dal Registro ordini: " + ordini.size());
        return ordini;
    }

    /**
     * Legge il file dei tempi di percorrenza.
     *
     * @throws ElaborazioneException se il file manca o non ha la struttura attesa
     */
    public static TabellaTempi leggiTempi(Path fileTempi) throws ElaborazioneException {
        TabellaTempi tempi = LettoreTempi.leggi(fileTempi);
        LOG.info(() -> "Step 3 - tratte caricate da " + Testo.perLog(fileTempi) + ": " + tempi.dimensione());
        return tempi;
    }
}
