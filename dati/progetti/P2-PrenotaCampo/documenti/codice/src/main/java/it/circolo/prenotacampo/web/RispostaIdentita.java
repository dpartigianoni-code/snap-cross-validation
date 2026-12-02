package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.identita.Ruolo;

/**
 * Utente corrente restituito dal servizio di identita.
 *
 * @param nome nome e cognome, dal profilo del sito del circolo
 * @param email email verificata, dal profilo del sito del circolo
 * @param cellulare cellulare del profilo, eventualmente nullo
 * @param ruolo ruolo assegnato dal sito del circolo
 * @param simulata vero se l'identita e' simulata: il frontend mostra il comando di test "Accedi
 *     come" invece di reindirizzare alla pagina di accesso del sito del circolo
 */
public record RispostaIdentita(
    String nome, String email, String cellulare, Ruolo ruolo, boolean simulata) {}
