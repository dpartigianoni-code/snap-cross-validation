package it.circolo.prenotacampo.servizio;

import static org.assertj.core.api.Assertions.assertThat;

import it.circolo.prenotacampo.dominio.OrarioItalia;
import it.circolo.prenotacampo.persistenza.Istanti;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.ActiveProfiles;

/**
 * RF07 promemoria tra 24 e 23 ore prima del turno, RNF09 un solo promemoria per prenotazione.
 *
 * <p>L'orologio dell'applicazione è fissato, così la finestra di anticipo cade sempre dentro
 * l'orario dei turni.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("test")
class PromemoriaTest {

  /** Istante dell'esecuzione: 10 novembre 2026, ore 10:30 italiane. */
  private static final Instant ADESSO =
      LocalDateTime.of(2026, 11, 10, 10, 30).atZone(OrarioItalia.ZONA).toInstant();

  private static final LocalDate DOMANI = LocalDate.of(2026, 11, 11);
  private static final Path CARTELLA_EMAIL = Path.of("target", "email-test");

  @TestConfiguration
  static class OrologioFisso {

    @Bean
    @Primary
    Clock orologioFisso() {
      return Clock.fixed(ADESSO, OrarioItalia.ZONA);
    }
  }

  @Autowired private ServizioPromemoria promemoria;

  @Autowired private JdbcClient jdbc;

  @BeforeEach
  void predisponi() throws IOException {
    jdbc.sql("DELETE FROM prenotazione").update();
    if (Files.isDirectory(CARTELLA_EMAIL)) {
      try (Stream<Path> file = Files.list(CARTELLA_EMAIL)) {
        for (Path voce : file.sorted(Comparator.reverseOrder()).toList()) {
          Files.deleteIfExists(voce);
        }
      }
    }
  }

  @Test
  @DisplayName("Si avvisa chi ha il turno fra 23 e 24 ore, una sola volta")
  void promemoriaUnaSolaVolta() throws IOException {
    long id = inserisci(DOMANI, 10, "PROME-M0001", ADESSO.minusSeconds(3 * 86_400), false);

    assertThat(promemoria.esegui()).isEqualTo(1);
    assertThat(promemoriaInviato(id)).isTrue();
    assertThat(messaggi()).hasSize(1);
    assertThat(Files.readString(messaggi().get(0))).contains("Promemoria prenotazione");

    assertThat(promemoria.esegui()).isZero();
    assertThat(messaggi()).hasSize(1);
  }

  @Test
  @DisplayName("Fuori dalla finestra di anticipo non si avvisa nessuno")
  void fuoriDallaFinestra() {
    inserisci(DOMANI, 12, "PROME-M0002", ADESSO.minusSeconds(3 * 86_400), false);
    inserisci(DOMANI, 8, "PROME-M0003", ADESSO.minusSeconds(3 * 86_400), false);
    inserisci(LocalDate.of(2026, 11, 12), 10, "PROME-M0004", ADESSO.minusSeconds(86_400), false);

    assertThat(promemoria.esegui()).isZero();
  }

  @Test
  @DisplayName("Nessun promemoria per le prenotazioni fatte meno di 24 ore prima del turno")
  void nessunPromemoriaSePrenotatoTardi() {
    Instant inizioTurno = OrarioItalia.inizioTurno(DOMANI, 10);
    inserisci(DOMANI, 10, "PROME-M0005", inizioTurno.minusSeconds(23 * 3600), false);

    assertThat(promemoria.esegui()).isZero();
  }

  @Test
  @DisplayName("Esattamente 24 ore di anticipo sulla prenotazione sono sufficienti")
  void esattamenteVentiquattroOrePrima() {
    Instant inizioTurno = OrarioItalia.inizioTurno(DOMANI, 10);
    long id = inserisci(DOMANI, 10, "PROME-M0006", inizioTurno.minusSeconds(24 * 3600), false);

    assertThat(promemoria.esegui()).isEqualTo(1);
    assertThat(promemoriaInviato(id)).isTrue();
  }

  @Test
  @DisplayName("Le prenotazioni annullate e quelle già avvisate non ricevono promemoria")
  void soloConfermateNonAncoraAvvisate() {
    inserisci(DOMANI, 10, "PROME-M0007", ADESSO.minusSeconds(3 * 86_400), true);
    inserisciAnnullata(DOMANI, 10, "PROME-M0008");

    assertThat(promemoria.esegui()).isZero();
  }

  @Test
  @DisplayName("Il promemoria è segnato come inviato anche se l'invio non riesce")
  void segnatoAncheSeLInvioFallisce() {
    // La cartella dei messaggi viene sostituita da un file: il salvataggio non può riuscire.
    long id = inserisci(DOMANI, 10, "PROME-M0009", ADESSO.minusSeconds(3 * 86_400), false);
    Path ostacolo = CARTELLA_EMAIL;
    try {
      Files.deleteIfExists(ostacolo);
      Files.createDirectories(ostacolo.getParent());
      Files.writeString(ostacolo, "non e' una cartella");

      assertThat(promemoria.esegui()).isEqualTo(1);
      assertThat(promemoriaInviato(id)).isTrue();
      assertThat(promemoria.esegui()).isZero();
    } catch (IOException e) {
      throw new IllegalStateException(e);
    } finally {
      try {
        Files.deleteIfExists(ostacolo);
      } catch (IOException ignorata) {
        // La cartella viene ricreata al primo invio successivo.
      }
    }
  }

  private List<Path> messaggi() throws IOException {
    if (!Files.isDirectory(CARTELLA_EMAIL)) {
      return List.of();
    }
    try (Stream<Path> file = Files.list(CARTELLA_EMAIL)) {
      return file.filter(voce -> voce.toString().endsWith(".eml")).sorted().toList();
    }
  }

  private boolean promemoriaInviato(long id) {
    return jdbc.sql("SELECT promemoria_inviato FROM prenotazione WHERE id = :id")
            .param("id", id)
            .query(Integer.class)
            .single()
        == 1;
  }

  private long inserisci(
      LocalDate data, int ora, String codice, Instant creataIl, boolean promemoriaInviato) {
    return inserisciRiga(data, ora, codice, creataIl, promemoriaInviato, "confermata", null, null);
  }

  private long inserisciAnnullata(LocalDate data, int ora, String codice) {
    return inserisciRiga(
        data,
        ora,
        codice,
        ADESSO.minusSeconds(3 * 86_400),
        false,
        "annullata",
        "gestore",
        ADESSO.minusSeconds(3600));
  }

  private long inserisciRiga(
      LocalDate data,
      int ora,
      String codice,
      Instant creataIl,
      boolean promemoriaInviato,
      String stato,
      String motivo,
      Instant annullataIl) {
    jdbc.sql(
            """
            INSERT INTO prenotazione (campo_id, data, ora_inizio, utente_id, nome_cliente,
                email_cliente, cellulare_cliente, prezzo_centesimi, penale_centesimi,
                penale_saldata, codice_prenotazione, stato, motivo_annullamento, annullata_il,
                consenso_privacy_il, promemoria_inviato, creata_il)
            VALUES (1, :data, :ora, 'cliente-1', 'Giulia Rossi', 'giulia.rossi@example.it',
                '+393351234567', 1200, 0, 0, :codice, :stato, :motivo, :annullata, :creata,
                :promemoria, :creata)
            """)
        .param("data", data.toString())
        .param("ora", ora)
        .param("codice", codice)
        .param("stato", stato)
        .param("motivo", motivo)
        .param("annullata", Istanti.testo(annullataIl))
        .param("creata", Istanti.testo(creataIl))
        .param("promemoria", promemoriaInviato ? 1 : 0)
        .update();
    return jdbc.sql("SELECT id FROM prenotazione WHERE codice_prenotazione = :codice")
        .param("codice", codice)
        .query(Long.class)
        .single();
  }
}
