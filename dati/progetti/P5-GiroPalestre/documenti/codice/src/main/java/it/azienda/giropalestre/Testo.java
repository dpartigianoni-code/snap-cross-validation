package it.azienda.giropalestre;

/** Utilita' di testo usate nei messaggi di log. */
public final class Testo {

    /** Lunghezza massima di un valore riportato nel log. */
    private static final int MAX_LUNGHEZZA = 200;

    private Testo() {
    }

    /**
     * Rende un valore sicuro da inserire in una riga di log: toglie i caratteri
     * di controllo (che permetterebbero di falsificare righe di log) e tronca i
     * valori molto lunghi.
     */
    public static String perLog(Object valore) {
        if (valore == null) {
            return "(assente)";
        }
        StringBuilder pulito = new StringBuilder();
        String testo = valore.toString();
        for (int i = 0; i < testo.length() && pulito.length() < MAX_LUNGHEZZA; i++) {
            char c = testo.charAt(i);
            pulito.append(Character.isISOControl(c) ? ' ' : c);
        }
        if (testo.length() > pulito.length()) {
            pulito.append("...");
        }
        return pulito.toString();
    }
}
