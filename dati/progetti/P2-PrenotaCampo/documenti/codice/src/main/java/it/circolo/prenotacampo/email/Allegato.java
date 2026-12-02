package it.circolo.prenotacampo.email;

/**
 * Allegato di un messaggio di posta elettronica.
 *
 * @param nome nome del file
 * @param tipoContenuto tipo MIME
 * @param contenuto byte del file
 */
public record Allegato(String nome, String tipoContenuto, byte[] contenuto) {}
