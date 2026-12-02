package it.circolo.prenotacampo.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Calcolo del prezzo di un turno: funzione pura.
 *
 * <p>Tariffa oraria fissa per tipo di campo (tennis 12 euro, padel 16 euro), maggiorata del 20% per
 * i turni che iniziano alle 18:00 o dopo. Nessun'altra maggiorazione. Arrotondamento al centesimo
 * con criterio "half-up".
 */
public final class CalcoloPrezzo {

  private static final BigDecimal MAGGIORAZIONE_SERALE = new BigDecimal("1.20");

  private CalcoloPrezzo() {}

  /**
   * Prezzo del turno in centesimi.
   *
   * @param tipo tipo di campo
   * @param oraInizio ora di inizio del turno (8-21)
   * @return prezzo in centesimi
   */
  public static int prezzoCentesimi(TipoCampo tipo, int oraInizio) {
    BigDecimal tariffa = BigDecimal.valueOf(tipo.tariffaOrariaCentesimi());
    if (oraInizio >= OrarioItalia.ORA_MAGGIORAZIONE_SERALE) {
      tariffa = tariffa.multiply(MAGGIORAZIONE_SERALE);
    }
    return tariffa.setScale(0, RoundingMode.HALF_UP).intValueExact();
  }

  /** Vero se al turno si applica la maggiorazione serale. */
  public static boolean maggiorazioneSerale(int oraInizio) {
    return oraInizio >= OrarioItalia.ORA_MAGGIORAZIONE_SERALE;
  }
}
