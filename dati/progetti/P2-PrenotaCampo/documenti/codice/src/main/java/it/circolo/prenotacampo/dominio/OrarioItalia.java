package it.circolo.prenotacampo.dominio;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.stream.IntStream;

/**
 * Orari del circolo e conversioni fra date/ore italiane e istanti reali.
 *
 * <p>Tutte le date e le ore mostrate, inviate per email, stampate nella ricevuta e scritte nel file
 * per il calendario sono in ora italiana. Gli intervalli temporali sono calcolati su istanti reali,
 * quindi restano corretti nei giorni del cambio dell'ora.
 */
public final class OrarioItalia {

  /** Fuso orario del circolo. */
  public static final ZoneId ZONA = ZoneId.of("Europe/Rome");

  /** Ora di inizio del primo turno. */
  public static final int PRIMA_ORA = 8;

  /** Ora di inizio dell'ultimo turno (termina alle 22:00). */
  public static final int ULTIMA_ORA = 21;

  /** Durata di un turno. */
  public static final Duration DURATA_TURNO = Duration.ofHours(1);

  /** Numero di giorni, oltre a oggi, entro cui si puo' prenotare. */
  public static final int GIORNI_PRENOTABILI = 14;

  /** Numero di giorni mostrati dal calendario. */
  public static final int GIORNI_CALENDARIO = 7;

  /** Ora da cui si applica la maggiorazione serale. */
  public static final int ORA_MAGGIORAZIONE_SERALE = 18;

  private OrarioItalia() {}

  /** Ore di inizio dei turni di una giornata, in ordine crescente. */
  public static List<Integer> oreTurni() {
    return IntStream.rangeClosed(PRIMA_ORA, ULTIMA_ORA).boxed().toList();
  }

  /** Vero se l'ora indicata e' un'ora di inizio valida. */
  public static boolean oraValida(int oraInizio) {
    return oraInizio >= PRIMA_ORA && oraInizio <= ULTIMA_ORA;
  }

  /** Istante di inizio del turno. */
  public static Instant inizioTurno(LocalDate data, int oraInizio) {
    return data.atTime(oraInizio, 0).atZone(ZONA).toInstant();
  }

  /** Istante di fine del turno. */
  public static Instant fineTurno(LocalDate data, int oraInizio) {
    return inizioTurno(data, oraInizio).plus(DURATA_TURNO);
  }

  /** Data corrente in ora italiana. */
  public static LocalDate oggi(Clock orologio) {
    return LocalDate.ofInstant(orologio.instant(), ZONA);
  }
}
