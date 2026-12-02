package it.circolo.prenotacampo.servizio;

import java.security.SecureRandom;
import org.springframework.stereotype.Component;

/**
 * Generatore del codice di prenotazione: casuale e non prevedibile.
 *
 * <p>Usa un alfabeto senza caratteri ambigui, cosi' che il codice sia facile da leggere e da
 * dettare. Non serve per annullare una prenotazione.
 */
@Component
public class GeneratoreCodice {

  private static final char[] ALFABETO = "ACDEFGHJKLMNPQRSTUVWXYZ2345679".toCharArray();
  private static final int LUNGHEZZA = 10;

  private final SecureRandom casuale = new SecureRandom();

  /** Nuovo codice di prenotazione. */
  public String nuovo() {
    StringBuilder codice = new StringBuilder(LUNGHEZZA + 1);
    for (int i = 0; i < LUNGHEZZA; i++) {
      if (i == LUNGHEZZA / 2) {
        codice.append('-');
      }
      codice.append(ALFABETO[casuale.nextInt(ALFABETO.length)]);
    }
    return codice.toString();
  }
}
