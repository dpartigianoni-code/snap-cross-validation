package it.azienda.giropalestre;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.Properties;

/**
 * Percorsi del job, letti da {@code config/giropalestre.properties}.
 * Le proprieta' assenti o vuote prendono il valore predefinito.
 */
public final class Configurazione {

    /** Percorso predefinito del file di configurazione, relativo alla cartella di lavoro. */
    public static final Path FILE_PREDEFINITO = Path.of("config", "giropalestre.properties");

    private final Path cartellaArrivi;
    private final Path cartellaElaborati;
    private final Path fileTempi;
    private final Path cartellaUscitaPalmare;
    private final Path cartellaUscitaFatturazione;
    private final Path fileLog;

    private Configurazione(Properties p, Path base) throws ElaborazioneException {
        this.cartellaArrivi = percorso(p, base, "cartella.arrivi", "arrivi");
        this.cartellaElaborati = percorso(p, base, "cartella.elaborati", "arrivi/elaborati");
        this.fileTempi = percorso(p, base, "file.tempi", "dati/tempi.csv");
        this.cartellaUscitaPalmare = percorso(p, base, "cartella.uscita.palmare", "uscita/palmare");
        this.cartellaUscitaFatturazione = percorso(p, base, "cartella.uscita.fatturazione", "uscita/fatturazione");
        this.fileLog = percorso(p, base, "file.log", "log/giropalestre.log");
    }

    /**
     * Legge la configurazione dal file indicato, risolvendo i percorsi relativi
     * rispetto a {@code base}. Se il file non esiste si usano i valori predefiniti.
     */
    public static Configurazione leggi(Path fileConfigurazione, Path base) throws ElaborazioneException {
        Properties proprieta = new Properties();
        if (Files.isRegularFile(fileConfigurazione)) {
            try (InputStream in = Files.newInputStream(fileConfigurazione)) {
                proprieta.load(new java.io.InputStreamReader(in, StandardCharsets.UTF_8));
            } catch (IOException e) {
                throw new ElaborazioneException(
                        "File di configurazione illeggibile: " + Testo.perLog(fileConfigurazione), e);
            }
        }
        return new Configurazione(proprieta, base);
    }

    private static Path percorso(Properties p, Path base, String chiave, String predefinito)
            throws ElaborazioneException {
        String valore = p.getProperty(chiave);
        if (valore == null || valore.isBlank()) {
            valore = predefinito;
        }
        try {
            Path indicato = Path.of(valore.trim());
            return (indicato.isAbsolute() ? indicato : base.resolve(indicato)).normalize();
        } catch (InvalidPathException e) {
            throw new ElaborazioneException(
                    "Percorso non valido per la proprieta' " + chiave + ": " + Testo.perLog(valore), e);
        }
    }

    public Path cartellaArrivi() {
        return cartellaArrivi;
    }

    public Path cartellaElaborati() {
        return cartellaElaborati;
    }

    public Path fileTempi() {
        return fileTempi;
    }

    public Path cartellaUscitaPalmare() {
        return cartellaUscitaPalmare;
    }

    public Path cartellaUscitaFatturazione() {
        return cartellaUscitaFatturazione;
    }

    public Path fileLog() {
        return fileLog;
    }
}
