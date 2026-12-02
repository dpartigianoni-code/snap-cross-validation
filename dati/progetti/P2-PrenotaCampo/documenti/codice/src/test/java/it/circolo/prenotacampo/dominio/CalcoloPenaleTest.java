package it.circolo.prenotacampo.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import it.circolo.prenotacampo.dominio.CalcoloPenale.EsitoAnnullamentoCliente;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** Requisiti su penale e annullamento: funzioni pure. */
class CalcoloPenaleTest {

  private static final LocalDate GIORNO = LocalDate.of(2026, 11, 10);
  private static final int ORA = 18;
  private static final Instant INIZIO = OrarioItalia.inizioTurno(GIORNO, ORA);
  private static final Instant FINE = OrarioItalia.fineTurno(GIORNO, ORA);

  @Test
  @DisplayName("La penale è il 50% del prezzo, arrotondato half-up")
  void penaleMeta() {
    assertThat(CalcoloPenale.penaleCentesimi(1200)).isEqualTo(600);
    assertThat(CalcoloPenale.penaleCentesimi(1440)).isEqualTo(720);
    assertThat(CalcoloPenale.penaleCentesimi(1600)).isEqualTo(800);
    assertThat(CalcoloPenale.penaleCentesimi(1920)).isEqualTo(960);
    assertThat(CalcoloPenale.penaleCentesimi(1201)).isEqualTo(601);
  }

  @Test
  @DisplayName("Annullamento gratuito se mancano più di 24 ore all'inizio del turno")
  void gratuitoOltre24Ore() {
    Instant adesso = INIZIO.minus(Duration.ofHours(24)).minusSeconds(1);
    assertThat(CalcoloPenale.valutaAnnullamentoCliente(adesso, INIZIO, FINE))
        .isEqualTo(EsitoAnnullamentoCliente.gratuito);
    assertThat(CalcoloPenale.penaleAnnullamentoCliente(adesso, INIZIO, FINE, 1440)).isZero();
  }

  @Test
  @DisplayName("Penale del 50% da 24 ore prima fino alla fine del turno")
  void penaleEntro24Ore() {
    Instant esattamente24Ore = INIZIO.minus(Duration.ofHours(24));
    Instant unOraPrima = INIZIO.minus(Duration.ofHours(1));
    Instant turnoIniziato = INIZIO.plus(Duration.ofMinutes(30));
    Instant unAttimoPrimaDellaFine = FINE.minusSeconds(1);

    for (Instant adesso :
        new Instant[] {esattamente24Ore, unOraPrima, turnoIniziato, unAttimoPrimaDellaFine}) {
      assertThat(CalcoloPenale.valutaAnnullamentoCliente(adesso, INIZIO, FINE))
          .isEqualTo(EsitoAnnullamentoCliente.con_penale);
      assertThat(CalcoloPenale.penaleAnnullamentoCliente(adesso, INIZIO, FINE, 1440))
          .isEqualTo(720);
    }
  }

  @Test
  @DisplayName("Dopo la fine del turno il cliente non può annullare")
  void nonConsentitoDopoLaFine() {
    assertThat(CalcoloPenale.valutaAnnullamentoCliente(FINE, INIZIO, FINE))
        .isEqualTo(EsitoAnnullamentoCliente.non_consentito);
    assertThat(CalcoloPenale.valutaAnnullamentoCliente(FINE.plusSeconds(1), INIZIO, FINE))
        .isEqualTo(EsitoAnnullamentoCliente.non_consentito);
  }

  @Test
  @DisplayName("Annullamento del gestore: penale solo con \"cliente non presentato\"")
  void penaleGestore() {
    assertThat(CalcoloPenale.penaleAnnullamentoGestore(MotivoAnnullamento.gestore, 1440)).isZero();
    assertThat(
            CalcoloPenale.penaleAnnullamentoGestore(
                MotivoAnnullamento.cliente_non_presentato, 1440))
        .isEqualTo(720);
  }

  @Test
  @DisplayName("\"Cliente non presentato\" è ammesso solo dall'inizio del turno in poi")
  void clienteNonPresentatoSoloDallInizio() {
    assertThat(CalcoloPenale.clienteNonPresentatoAmmesso(INIZIO.minusSeconds(1), INIZIO)).isFalse();
    assertThat(CalcoloPenale.clienteNonPresentatoAmmesso(INIZIO, INIZIO)).isTrue();
    assertThat(CalcoloPenale.clienteNonPresentatoAmmesso(FINE.plusSeconds(1), INIZIO)).isTrue();
  }

  @Test
  @DisplayName("Le soglie restano corrette nel giorno del cambio dell'ora")
  void cambioOra() {
    // Il 25 ottobre 2026 l'ora legale termina: la notte dura 25 ore.
    LocalDate domenicaCambio = LocalDate.of(2026, 10, 25);
    Instant inizio = OrarioItalia.inizioTurno(domenicaCambio, 10);
    Instant fine = OrarioItalia.fineTurno(domenicaCambio, 10);
    Instant ventiquattroOrePrima = inizio.minus(Duration.ofHours(24));

    assertThat(CalcoloPenale.valutaAnnullamentoCliente(ventiquattroOrePrima, inizio, fine))
        .isEqualTo(EsitoAnnullamentoCliente.con_penale);
    assertThat(
            CalcoloPenale.valutaAnnullamentoCliente(
                ventiquattroOrePrima.minusSeconds(1), inizio, fine))
        .isEqualTo(EsitoAnnullamentoCliente.gratuito);
    // Lo stesso istante espresso come ora locale cade il giorno prima alle 11:00 (non alle 10:00).
    assertThat(ventiquattroOrePrima.atZone(OrarioItalia.ZONA).getHour()).isEqualTo(11);
  }
}
