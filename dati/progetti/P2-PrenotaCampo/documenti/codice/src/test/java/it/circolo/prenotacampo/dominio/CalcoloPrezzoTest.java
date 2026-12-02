package it.circolo.prenotacampo.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** Requisiti sulle tariffe: funzione pura di calcolo del prezzo. */
class CalcoloPrezzoTest {

  @Test
  @DisplayName("Tariffe orarie fisse: tennis 12 euro, padel 16 euro")
  void tariffeOrarie() {
    assertThat(CalcoloPrezzo.prezzoCentesimi(TipoCampo.tennis, 8)).isEqualTo(1200);
    assertThat(CalcoloPrezzo.prezzoCentesimi(TipoCampo.padel, 8)).isEqualTo(1600);
  }

  @ParameterizedTest
  @CsvSource({
    "tennis, 8, 1200",
    "tennis, 17, 1200",
    "tennis, 18, 1440",
    "tennis, 21, 1440",
    "padel, 8, 1600",
    "padel, 17, 1600",
    "padel, 18, 1920",
    "padel, 21, 1920"
  })
  @DisplayName("Maggiorazione del 20% dai turni che iniziano alle 18:00")
  void maggiorazioneSerale(TipoCampo tipo, int oraInizio, int atteso) {
    assertThat(CalcoloPrezzo.prezzoCentesimi(tipo, oraInizio)).isEqualTo(atteso);
  }

  @Test
  @DisplayName("Nessun'altra maggiorazione: il prezzo dipende solo da tipo di campo e ora")
  void nessunAltraMaggiorazione() {
    for (int ora = 8; ora <= 17; ora++) {
      assertThat(CalcoloPrezzo.prezzoCentesimi(TipoCampo.tennis, ora)).isEqualTo(1200);
    }
    for (int ora = 18; ora <= 21; ora++) {
      assertThat(CalcoloPrezzo.prezzoCentesimi(TipoCampo.tennis, ora)).isEqualTo(1440);
    }
  }

  @Test
  @DisplayName("La maggiorazione serale si applica dalle 18:00 in poi")
  void sogliaMaggiorazione() {
    assertThat(CalcoloPrezzo.maggiorazioneSerale(17)).isFalse();
    assertThat(CalcoloPrezzo.maggiorazioneSerale(18)).isTrue();
  }
}
