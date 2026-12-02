package it.circolo.prenotacampo.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** Requisiti sui promemoria: funzione pura di selezione delle prenotazioni da avvisare. */
class SelezionePromemoriaTest {

  private static final LocalDate GIORNO = LocalDate.of(2026, 11, 10);
  private static final int ORA = 19;
  private static final Instant INIZIO = OrarioItalia.inizioTurno(GIORNO, ORA);

  private static Prenotazione prenotazione(
      StatoPrenotazione stato, boolean promemoriaInviato, Instant creataIl) {
    return new Prenotazione(
        1L,
        1L,
        GIORNO,
        ORA,
        "cliente-1",
        "Giulia Rossi",
        "giulia.rossi@example.it",
        "+393351234567",
        1440,
        0,
        false,
        "ABCDE-FGHJK",
        stato,
        null,
        null,
        creataIl,
        promemoriaInviato,
        creataIl);
  }

  @Test
  @DisplayName("Si avvisano le prenotazioni il cui turno inizia fra 23 e 24 ore")
  void finestraDiAnticipo() {
    Prenotazione prenotata = prenotazione(StatoPrenotazione.confermata, false, INIZIO.minus(Duration.ofDays(3)));

    assertThat(SelezionePromemoria.daAvvisare(INIZIO.minus(Duration.ofHours(24)), prenotata))
        .isTrue();
    assertThat(SelezionePromemoria.daAvvisare(INIZIO.minus(Duration.ofHours(23)), prenotata))
        .isTrue();
    assertThat(
            SelezionePromemoria.daAvvisare(
                INIZIO.minus(Duration.ofHours(24)).minusSeconds(1), prenotata))
        .isFalse();
    assertThat(
            SelezionePromemoria.daAvvisare(
                INIZIO.minus(Duration.ofHours(23)).plusSeconds(1), prenotata))
        .isFalse();
  }

  @Test
  @DisplayName("Nessun promemoria per le prenotazioni fatte meno di 24 ore prima del turno")
  void nessunPromemoriaSePrenotatoTardi() {
    Instant adesso = INIZIO.minus(Duration.ofHours(23).plusMinutes(30));
    Prenotazione tardiva =
        prenotazione(
            StatoPrenotazione.confermata, false, INIZIO.minus(Duration.ofHours(24)).plusSeconds(1));
    Prenotazione alLimite =
        prenotazione(StatoPrenotazione.confermata, false, INIZIO.minus(Duration.ofHours(24)));

    assertThat(SelezionePromemoria.daAvvisare(adesso, tardiva)).isFalse();
    assertThat(SelezionePromemoria.daAvvisare(adesso, alLimite)).isTrue();
  }

  @Test
  @DisplayName("Si avvisano solo le prenotazioni confermate e non ancora avvisate")
  void soloConfermateNonAncoraAvvisate() {
    Instant adesso = INIZIO.minus(Duration.ofHours(23).plusMinutes(30));
    Instant creata = INIZIO.minus(Duration.ofDays(3));

    assertThat(
            SelezionePromemoria.daAvvisare(
                adesso, prenotazione(StatoPrenotazione.annullata, false, creata)))
        .isFalse();
    assertThat(
            SelezionePromemoria.daAvvisare(
                adesso, prenotazione(StatoPrenotazione.confermata, true, creata)))
        .isFalse();
    assertThat(
            SelezionePromemoria.daAvvisare(
                adesso, prenotazione(StatoPrenotazione.confermata, false, creata)))
        .isTrue();
  }

  @Test
  @DisplayName("La selezione filtra l'elenco delle candidate")
  void filtraElenco() {
    Instant adesso = INIZIO.minus(Duration.ofHours(23).plusMinutes(30));
    Instant creata = INIZIO.minus(Duration.ofDays(3));
    List<Prenotazione> candidate =
        List.of(
            prenotazione(StatoPrenotazione.confermata, false, creata),
            prenotazione(StatoPrenotazione.confermata, true, creata),
            prenotazione(StatoPrenotazione.annullata, false, creata));

    assertThat(SelezionePromemoria.daAvvisare(adesso, candidate)).hasSize(1);
  }

  @Test
  @DisplayName("Gli intervalli restano corretti nel giorno del cambio dell'ora")
  void cambioOra() {
    // Il 29 marzo 2026 inizia l'ora legale: la notte dura 23 ore.
    LocalDate domenicaCambio = LocalDate.of(2026, 3, 29);
    Instant inizio = OrarioItalia.inizioTurno(domenicaCambio, 10);
    Prenotazione prenotata =
        new Prenotazione(
            1L,
            1L,
            domenicaCambio,
            10,
            "cliente-1",
            "Giulia Rossi",
            "giulia.rossi@example.it",
            "+393351234567",
            1200,
            0,
            false,
            "ABCDE-FGHJK",
            StatoPrenotazione.confermata,
            null,
            null,
            inizio.minus(Duration.ofDays(3)),
            false,
            inizio.minus(Duration.ofDays(3)));

    Instant ventitreOrePrima = inizio.minus(Duration.ofHours(23));
    assertThat(SelezionePromemoria.daAvvisare(ventitreOrePrima, prenotata)).isTrue();
    // Lo stesso istante espresso come ora locale cade il giorno prima alle 10:00 (non alle 11:00).
    assertThat(ventitreOrePrima.atZone(OrarioItalia.ZONA).getHour()).isEqualTo(10);
  }
}
