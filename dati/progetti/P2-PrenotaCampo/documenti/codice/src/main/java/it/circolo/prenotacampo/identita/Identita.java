package it.circolo.prenotacampo.identita;

/**
 * Utente corrente, come fornito dal sito del circolo.
 *
 * @param utenteId identificativo dell'utente sul sito del circolo
 * @param nome nome e cognome
 * @param email indirizzo di posta elettronica, gia' verificato dal sito del circolo
 * @param cellulare numero di cellulare presente nel profilo, eventualmente nullo
 * @param ruolo ruolo assegnato dal sito del circolo
 */
public record Identita(String utenteId, String nome, String email, String cellulare, Ruolo ruolo) {}
