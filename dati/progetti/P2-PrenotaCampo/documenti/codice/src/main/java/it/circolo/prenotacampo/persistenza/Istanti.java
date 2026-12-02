package it.circolo.prenotacampo.persistenza;

import it.circolo.prenotacampo.dominio.OrarioItalia;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;

/** Conversione fra istanti e testo ISO 8601 con fuso, come conservato nel database. */
public final class Istanti {

  private Istanti() {}

  /** Testo ISO 8601 con fuso (ora italiana) corrispondente all'istante, al secondo. */
  public static String testo(Instant istante) {
    if (istante == null) {
      return null;
    }
    return istante
        .atZone(OrarioItalia.ZONA)
        .truncatedTo(ChronoUnit.SECONDS)
        .toOffsetDateTime()
        .format(DateTimeFormatter.ISO_OFFSET_DATE_TIME);
  }

  /** Istante corrispondente al testo ISO 8601 con fuso. */
  public static Instant istante(String testo) {
    if (testo == null) {
      return null;
    }
    return OffsetDateTime.parse(testo, DateTimeFormatter.ISO_OFFSET_DATE_TIME).toInstant();
  }
}
