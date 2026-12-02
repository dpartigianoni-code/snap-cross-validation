package it.circolo.prenotacampo.documenti;

import it.circolo.prenotacampo.configurazione.ProprietaApplicazione;
import it.circolo.prenotacampo.dominio.OrarioItalia;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import it.circolo.prenotacampo.dominio.Prenotazione;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import org.springframework.stereotype.Component;

/**
 * File per il calendario del telefono (.ics), generato direttamente.
 *
 * <p>Gli orari sono espressi in ora italiana con la definizione del fuso Europe/Rome, cosi' che
 * l'evento risulti corretto anche su telefoni impostati su un altro fuso.
 */
@Component
public class GeneratoreIcs {

  private static final String FINE_RIGA = "\r\n";
  private static final DateTimeFormatter LOCALE =
      DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss");
  private static final DateTimeFormatter UTC = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss'Z'");

  private final ProprietaApplicazione proprieta;

  public GeneratoreIcs(ProprietaApplicazione proprieta) {
    this.proprieta = proprieta;
  }

  /** Nome del file proposto in allegato. */
  public String nomeFile(Prenotazione prenotazione) {
    return "prenotazione-" + prenotazione.codicePrenotazione() + ".ics";
  }

  /**
   * Contenuto del file .ics per una prenotazione.
   *
   * @param riga prenotazione con il campo
   * @param generatoIl istante di generazione
   * @return contenuto del file, codificato in UTF-8
   */
  public byte[] genera(PrenotazioneConCampo riga, Instant generatoIl) {
    Prenotazione p = riga.prenotazione();
    String inizio =
        LOCALE.format(p.data().atTime(p.oraInizio(), 0));
    String fine = LOCALE.format(p.data().atTime(p.oraInizio(), 0).plusHours(1));
    String adesso =
        UTC.format(generatoIl.truncatedTo(ChronoUnit.SECONDS).atOffset(ZoneOffset.UTC));

    StringBuilder ics = new StringBuilder();
    riga(ics, "BEGIN:VCALENDAR");
    riga(ics, "VERSION:2.0");
    riga(ics, "PRODID:-//" + testo(proprieta.circolo().nome()) + "//PrenotaCampo//IT");
    riga(ics, "CALSCALE:GREGORIAN");
    riga(ics, "METHOD:PUBLISH");
    fusoItaliano(ics);
    riga(ics, "BEGIN:VEVENT");
    riga(ics, "UID:" + p.codicePrenotazione() + "@prenotacampo");
    riga(ics, "DTSTAMP:" + adesso);
    riga(ics, "DTSTART;TZID=" + OrarioItalia.ZONA.getId() + ":" + inizio);
    riga(ics, "DTEND;TZID=" + OrarioItalia.ZONA.getId() + ":" + fine);
    riga(ics, "SUMMARY:" + testo(riga.campo().nome() + " - " + proprieta.circolo().nome()));
    riga(
        ics,
        "DESCRIPTION:"
            + testo(
                "Codice prenotazione: "
                    + p.codicePrenotazione()
                    + ". Prezzo: "
                    + FormatoItaliano.euro(p.prezzoCentesimi())
                    + ". Da pagare in sede."));
    if (proprieta.circolo().indirizzo() != null && !proprieta.circolo().indirizzo().isBlank()) {
      riga(ics, "LOCATION:" + testo(proprieta.circolo().indirizzo()));
    }
    riga(ics, "END:VEVENT");
    riga(ics, "END:VCALENDAR");
    return ics.toString().getBytes(StandardCharsets.UTF_8);
  }

  private static void fusoItaliano(StringBuilder ics) {
    riga(ics, "BEGIN:VTIMEZONE");
    riga(ics, "TZID:" + OrarioItalia.ZONA.getId());
    riga(ics, "BEGIN:DAYLIGHT");
    riga(ics, "TZOFFSETFROM:+0100");
    riga(ics, "TZOFFSETTO:+0200");
    riga(ics, "TZNAME:CEST");
    riga(ics, "DTSTART:19700329T020000");
    riga(ics, "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU");
    riga(ics, "END:DAYLIGHT");
    riga(ics, "BEGIN:STANDARD");
    riga(ics, "TZOFFSETFROM:+0200");
    riga(ics, "TZOFFSETTO:+0100");
    riga(ics, "TZNAME:CET");
    riga(ics, "DTSTART:19701025T030000");
    riga(ics, "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU");
    riga(ics, "END:STANDARD");
    riga(ics, "END:VTIMEZONE");
  }

  private static void riga(StringBuilder ics, String contenuto) {
    ics.append(contenuto).append(FINE_RIGA);
  }

  private static String testo(String valore) {
    return valore
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n");
  }
}
