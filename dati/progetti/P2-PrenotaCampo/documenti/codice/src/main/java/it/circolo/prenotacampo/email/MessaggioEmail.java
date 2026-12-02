package it.circolo.prenotacampo.email;

import java.util.List;

/**
 * Messaggio di posta elettronica da inviare.
 *
 * @param destinatario indirizzo del destinatario
 * @param oggetto oggetto del messaggio
 * @param testo corpo del messaggio, in testo semplice
 * @param allegati allegati, eventualmente vuoti
 */
public record MessaggioEmail(
    String destinatario, String oggetto, String testo, List<Allegato> allegati) {

  /** Messaggio senza allegati. */
  public static MessaggioEmail semplice(String destinatario, String oggetto, String testo) {
    return new MessaggioEmail(destinatario, oggetto, testo, List.of());
  }
}
