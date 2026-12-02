package it.azienda.giropalestre;

import it.azienda.giropalestre.ingresso.StepIngresso;
import it.azienda.giropalestre.ingresso.TabellaTempi;
import it.azienda.giropalestre.modello.ElencoGiri;
import it.azienda.giropalestre.modello.Ordine;
import it.azienda.giropalestre.pianificazione.PalestraConOrdini;
import it.azienda.giropalestre.pianificazione.StepPianificazione;
import it.azienda.giropalestre.uscita.StepUscita;

import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Punto di ingresso del job batch GiroPalestre: lo avvia lo scheduler del
 * sistema operativo una volta al giorno, esegue in sequenza i sette step
 * dell'elaborazione e restituisce l'esito con il codice di uscita
 * (0 riuscita, 1 errore). Nessuno scheduler interno, nessun processo attivo.
 */
public final class GiroPalestreJob {

    /** Codice di uscita restituito allo scheduler a elaborazione riuscita. */
    public static final int ESITO_RIUSCITA = 0;

    /** Codice di uscita restituito allo scheduler in caso di errore. */
    public static final int ESITO_ERRORE = 1;

    private GiroPalestreJob() {
    }

    public static void main(String[] argomenti) {
        int esito = esegui(Path.of("").toAbsolutePath().normalize(), LocalDate.now());
        System.exit(esito);
    }

    /**
     * Elaborazione completa di una giornata.
     *
     * @param cartellaLavoro cartella rispetto a cui si risolvono i percorsi configurati
     * @param data           giorno di esecuzione, riportato nell'elenco dei giri
     * @return {@link #ESITO_RIUSCITA} oppure {@link #ESITO_ERRORE}
     */
    public static int esegui(Path cartellaLavoro, LocalDate data) {
        Configurazione configurazione;
        Handler log = null;
        try {
            configurazione = Configurazione.leggi(
                    cartellaLavoro.resolve(Configurazione.FILE_PREDEFINITO), cartellaLavoro);
            log = Log.apri(configurazione.fileLog());
        } catch (ElaborazioneException e) {
            // Senza log su file non resta che l'errore standard, che lo scheduler raccoglie.
            System.err.println("GiroPalestre: " + e.getMessage());
            return ESITO_ERRORE;
        }

        Logger logger = Log.logger();
        try {
            logger.info(() -> "Avvio elaborazione del " + data + " in "
                    + Testo.perLog(cartellaLavoro));
            elabora(configurazione, data);
            logger.info("Elaborazione riuscita");
            return ESITO_RIUSCITA;
        } catch (ElaborazioneException e) {
            logger.log(Level.SEVERE, "Elaborazione interrotta: " + e.getMessage(), e);
            return ESITO_ERRORE;
        } catch (RuntimeException e) {
            logger.log(Level.SEVERE, "Elaborazione interrotta da un errore inatteso", e);
            return ESITO_ERRORE;
        } finally {
            log.close();
            Log.logger().removeHandler(log);
        }
    }

    /** I sette step dell'elaborazione, nell'ordine previsto. */
    private static void elabora(Configurazione configurazione, LocalDate data) throws ElaborazioneException {
        // 1 - elenco dei file arrivati dalle tre tipologie di gestionale
        List<Path> fileArrivati = StepIngresso.elencaFileArrivati(configurazione.cartellaArrivi());

        // 2 - il Registro ordini li controlla e restituisce i soli ordini validi
        List<Ordine> ordiniValidi = StepIngresso.chiamaRegistroOrdini(fileArrivati);

        // 3 - tempi di percorrenza
        TabellaTempi tempi = StepIngresso.leggiTempi(configurazione.fileTempi());

        // 4 - composizione dei giri
        List<List<PalestraConOrdini>> gruppi = StepPianificazione.componiGiri(ordiniValidi, tempi);
        Log.logger().info(() -> "Step 4 - giri composti: " + gruppi.size());

        // 5 - ordine di visita di ogni giro
        ElencoGiri elenco = StepPianificazione.ordinaVisite(data, gruppi, tempi);
        for (var giro : elenco.giri()) {
            Log.logger().info(() -> "Step 5 - giro " + giro.numeroGiro() + " zone " + giro.zone()
                    + " durata " + giro.durataMinuti() + " min, tappe "
                    + giro.tappe().stream().map(t -> t.palestra().codice()).toList());
        }

        // 6 - scrittura dell'elenco nelle due cartelle di uscita
        StepUscita.scriviElenco(elenco, configurazione.cartellaUscitaPalmare(),
                configurazione.cartellaUscitaFatturazione());

        // 7 - spostamento dei file letti: solo ora che gli step 1-6 sono riusciti
        StepUscita.spostaElaborati(fileArrivati, configurazione.cartellaElaborati());
    }
}
