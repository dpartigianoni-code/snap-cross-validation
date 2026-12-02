package it.circolo.prenotacampo.dominio;

/**
 * Prenotazione insieme al campo a cui si riferisce, per gli elenchi e i documenti.
 *
 * @param prenotazione dati della prenotazione
 * @param campo campo prenotato
 */
public record PrenotazioneConCampo(Prenotazione prenotazione, Campo campo) {}
