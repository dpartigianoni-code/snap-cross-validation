package it.azienda.giropalestre;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.logging.FileHandler;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.SimpleFormatter;

/** Log tecnico del job, scritto con java.util.logging sul file configurato. */
public final class Log {

    /** Nome del logger di tutto il job. */
    public static final String NOME = "it.azienda.giropalestre";

    private Log() {
    }

    public static Logger logger() {
        return Logger.getLogger(NOME);
    }

    /**
     * Collega al logger del job un file di log in append, codifica UTF-8.
     * Gli altri handler (compresa la console) vengono staccati: l'esito per lo
     * scheduler passa dal codice di uscita, i dettagli dal file di log.
     *
     * @return l'handler collegato, da chiudere alla fine dell'elaborazione
     */
    public static Handler apri(Path fileLog) throws ElaborazioneException {
        Logger logger = logger();
        logger.setUseParentHandlers(false);
        for (Handler vecchio : logger.getHandlers()) {
            logger.removeHandler(vecchio);
            vecchio.close();
        }
        try {
            Path cartella = fileLog.getParent();
            if (cartella != null) {
                Files.createDirectories(cartella);
            }
            FileHandler handler = new FileHandler(fileLog.toString().replace("%", "%%"), true);
            handler.setEncoding("UTF-8");
            handler.setFormatter(new FormatoRiga());
            handler.setLevel(Level.ALL);
            logger.setLevel(Level.INFO);
            logger.addHandler(handler);
            return handler;
        } catch (IOException e) {
            throw new ElaborazioneException("Impossibile aprire il log " + Testo.perLog(fileLog), e);
        }
    }

    /** Una riga per messaggio: data e ora, livello, messaggio. */
    private static final class FormatoRiga extends SimpleFormatter {

        private static final String FORMATO = "%1$tF %1$tT %2$-7s %3$s%n";

        @Override
        public synchronized String format(LogRecord record) {
            String riga = String.format(FORMATO,
                    new java.util.Date(record.getMillis()),
                    record.getLevel().getName(),
                    formatMessage(record));
            Throwable errore = record.getThrown();
            if (errore == null) {
                return riga;
            }
            java.io.StringWriter traccia = new java.io.StringWriter();
            errore.printStackTrace(new java.io.PrintWriter(traccia));
            return riga + traccia;
        }
    }
}
