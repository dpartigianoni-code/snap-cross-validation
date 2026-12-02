package it.circolo.prenotacampo.dominio;

/**
 * Campo del circolo.
 *
 * @param id identificativo
 * @param nome nome mostrato (per esempio "Tennis 1")
 * @param tipo tipo di campo
 */
public record Campo(long id, String nome, TipoCampo tipo) {}
