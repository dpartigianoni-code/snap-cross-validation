package it.circolo.prenotacampo.documenti;

import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

/** Formattazione di date, orari e importi in italiano. */
public final class FormatoItaliano {

  /** Lingua e convenzioni usate in tutta l'applicazione. */
  public static final Locale LINGUA = Locale.of("it", "IT");

  private static final DateTimeFormatter DATA = DateTimeFormatter.ofPattern("dd/MM/yyyy", LINGUA);
  private static final DateTimeFormatter DATA_LUNGA =
      DateTimeFormatter.ofPattern("EEEE d MMMM yyyy", LINGUA);

  private FormatoItaliano() {}

  /** Data in formato gg/mm/aaaa. */
  public static String data(LocalDate data) {
    return DATA.format(data);
  }

  /** Data in formato esteso, per esempio "lunedi 12 ottobre 2026". */
  public static String dataLunga(LocalDate data) {
    return DATA_LUNGA.format(data);
  }

  /** Intervallo del turno, per esempio "18:00-19:00". */
  public static String turno(int oraInizio) {
    return String.format(LINGUA, "%02d:00-%02d:00", oraInizio, oraInizio + 1);
  }

  /** Ora di inizio, per esempio "18:00". */
  public static String ora(int oraInizio) {
    return String.format(LINGUA, "%02d:00", oraInizio);
  }

  /** Importo in euro, per esempio "14,40 EUR" scritto con il simbolo dell'euro. */
  public static String euro(int centesimi) {
    NumberFormat formato = NumberFormat.getCurrencyInstance(LINGUA);
    return formato.format(BigDecimal.valueOf(centesimi, 2));
  }
}
