package it.azienda.giropalestre;

/**
 * Errore che interrompe l'elaborazione: il job lo registra nel log e termina con
 * codice di uscita 1, senza scrivere le uscite ne' spostare i file di arrivo.
 */
public class ElaborazioneException extends Exception {

    private static final long serialVersionUID = 1L;

    public ElaborazioneException(String messaggio) {
        super(messaggio);
    }

    public ElaborazioneException(String messaggio, Throwable causa) {
        super(messaggio, causa);
    }
}
