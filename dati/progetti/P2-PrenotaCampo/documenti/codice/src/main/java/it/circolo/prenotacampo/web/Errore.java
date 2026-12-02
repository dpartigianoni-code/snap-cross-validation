package it.circolo.prenotacampo.web;

/**
 * Corpo JSON di ogni risposta di errore dei servizi REST.
 *
 * @param codice codice stabile dell'errore
 * @param messaggio messaggio in italiano, mostrabile all'utente
 */
public record Errore(String codice, String messaggio) {}
