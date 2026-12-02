package it.circolo.prenotacampo.dominio;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

/**
 * Scelta delle prenotazioni da avvisare con il promemoria: funzione pura.
 *
 * <p>Si avvisano le prenotazioni confermate, non ancora avvisate, il cui turno inizia fra 23 e 24
 * ore dopo l'istante dell'esecuzione e che sono state create almeno 24 ore prima dell'inizio del
 * turno. Gli intervalli sono calcolati su istanti reali, quindi restano corretti nei giorni del
 * cambio dell'ora.
 */
public final class SelezionePromemoria {

  /** Limite inferiore dell'intervallo di anticipo. */
  public static final Duration ANTICIPO_MINIMO = Duration.ofHours(23);

  /** Limite superiore dell'intervallo di anticipo. */
  public static final Duration ANTICIPO_MASSIMO = Duration.ofHours(24);

  private SelezionePromemoria() {}

  /**
   * Vero se la prenotazione deve ricevere il promemoria in questa esecuzione.
   *
   * @param adesso istante dell'esecuzione
   * @param prenotazione prenotazione da valutare
   * @return vero se va avvisata
   */
  public static boolean daAvvisare(Instant adesso, Prenotazione prenotazione) {
    if (prenotazione.stato() != StatoPrenotazione.confermata || prenotazione.promemoriaInviato()) {
      return false;
    }
    Instant inizio = prenotazione.inizioTurno();
    Duration anticipo = Duration.between(adesso, inizio);
    if (anticipo.compareTo(ANTICIPO_MINIMO) < 0 || anticipo.compareTo(ANTICIPO_MASSIMO) > 0) {
      return false;
    }
    Duration preavvisoPrenotazione = Duration.between(prenotazione.creataIl(), inizio);
    return preavvisoPrenotazione.compareTo(ANTICIPO_MASSIMO) >= 0;
  }

  /**
   * Prenotazioni da avvisare fra quelle candidate.
   *
   * @param adesso istante dell'esecuzione
   * @param candidate prenotazioni da valutare
   * @return sottoinsieme da avvisare, nell'ordine ricevuto
   */
  public static List<Prenotazione> daAvvisare(Instant adesso, List<Prenotazione> candidate) {
    return candidate.stream().filter(p -> daAvvisare(adesso, p)).toList();
  }
}
