package it.circolo.prenotacampo.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import it.circolo.prenotacampo.api.ClienteHttp.Risposta;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** RF02 prenotazione, RNF06 consenso privacy, RNF08 esito dell'invio delle email. */
class PrenotazioneApiTest extends ApiTestBase {

  private static final Path CARTELLA_EMAIL = Path.of("target", "email-test");

  @BeforeEach
  void svuotaEmail() throws IOException {
    if (Files.isDirectory(CARTELLA_EMAIL)) {
      try (Stream<Path> file = Files.list(CARTELLA_EMAIL)) {
        for (Path voce : file.sorted(Comparator.reverseOrder()).toList()) {
          Files.deleteIfExists(voce);
        }
      }
    }
  }

  @Test
  @DisplayName("L'invio del modulo crea la prenotazione, senza pagina di riepilogo")
  void prenotazioneCreata() throws IOException {
    accediComeCliente();
    Turno turno = turnoLontano();

    Risposta risposta =
        cliente.post("/api/prenotazioni", corpoPrenotazione(PADEL_1, turno.data(), 18));

    assertThat(risposta.stato()).isEqualTo(201);
    JsonNode creata = json(risposta);
    assertThat(creata.get("campo_nome").asText()).isEqualTo("Padel 1");
    assertThat(creata.get("data").asText()).isEqualTo(turno.data().toString());
    assertThat(creata.get("ora_inizio").asInt()).isEqualTo(18);
    assertThat(creata.get("prezzo_centesimi").asInt()).isEqualTo(1920);
    assertThat(creata.get("codice_prenotazione").asText()).isNotBlank();

    long id = creata.get("id").asLong();
    assertThat(statoDi(id)).isEqualTo("confermata");
    assertThat(penaleDi(id)).isZero();
    assertThat(stringa(id, "nome_cliente")).isEqualTo("Giulia Rossi");
    assertThat(stringa(id, "email_cliente")).isEqualTo("giulia.rossi@example.it");
    assertThat(stringa(id, "cellulare_cliente")).isEqualTo("+393351234567");
    assertThat(stringa(id, "consenso_privacy_il")).isNotBlank();
    assertThat(stringa(id, "motivo_annullamento")).isNull();
    assertThat(stringa(id, "annullata_il")).isNull();
  }

  @Test
  @DisplayName("La conferma arriva per email con ricevuta PDF e file per il calendario")
  void emailDiConfermaConAllegati() throws IOException {
    accediComeCliente();
    Turno turno = turnoLontano();

    cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, turno.data(), turno.ora()));

    List<Path> messaggi = messaggiSalvati();
    assertThat(messaggi).hasSize(1);
    String contenuto = Files.readString(messaggi.get(0), StandardCharsets.UTF_8);
    assertThat(contenuto).contains("giulia.rossi@example.it");
    assertThat(contenuto).contains("Prenotazione confermata");
    assertThat(contenuto).contains("application/pdf");
    assertThat(contenuto).contains("text/calendar");
    assertThat(contenuto).contains(".ics");
  }

  @Test
  @DisplayName("Senza il consenso all'informativa privacy la prenotazione non si crea")
  void consensoObbligatorio() {
    accediComeCliente();
    Turno turno = turnoLontano();
    String corpo =
        """
        {"campo_id":%d,"data":"%s","ora_inizio":%d,"cellulare":"+393351234567",
         "consenso_privacy":false}
        """
            .formatted(TENNIS_1, turno.data(), turno.ora());

    Risposta risposta = cliente.post("/api/prenotazioni", corpo);

    assertThat(risposta.stato()).isEqualTo(400);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("consenso_privacy_mancante");
    assertThat(quantePrenotazioni()).isZero();
  }

  @Test
  @DisplayName("Il cellulare deve avere il prefisso +39 e 9 o 10 cifre")
  void cellulareValidato() {
    accediComeCliente();
    Turno turno = turnoLontano();

    for (String numero : new String[] {"3351234567", "+3933512345", "+39335123456789", ""}) {
      String corpo =
          """
          {"campo_id":%d,"data":"%s","ora_inizio":%d,"cellulare":"%s","consenso_privacy":true}
          """
              .formatted(TENNIS_1, turno.data(), turno.ora(), numero);
      Risposta risposta = cliente.post("/api/prenotazioni", corpo);
      assertThat(risposta.stato()).as(numero).isEqualTo(400);
      assertThat(json(risposta).get("codice").asText()).isEqualTo("cellulare_non_valido");
    }

    String corpoValido =
        """
        {"campo_id":%d,"data":"%s","ora_inizio":%d,"cellulare":"+39 335 123 4567",
         "consenso_privacy":true}
        """
            .formatted(TENNIS_1, turno.data(), turno.ora());
    Risposta accettata = cliente.post("/api/prenotazioni", corpoValido);
    assertThat(accettata.stato()).isEqualTo(201);
    assertThat(stringa(json(accettata).get("id").asLong(), "cellulare_cliente"))
        .isEqualTo("+393351234567");
  }

  @Test
  @DisplayName("Un turno già prenotato non è più disponibile")
  void turnoGiaPrenotato() {
    accediComeCliente();
    Turno turno = turnoLontano();
    inserisciPrenotazione(
        TENNIS_1,
        turno.data(),
        turno.ora(),
        "altro-cliente",
        1200,
        0,
        false,
        "ALTRO-CLIEN",
        "confermata",
        null,
        null,
        false,
        Instant.now());

    Risposta risposta =
        cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, turno.data(), turno.ora()));

    assertThat(risposta.stato()).isEqualTo(409);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("turno_non_disponibile");
  }

  @Test
  @DisplayName("Un turno annullato torna disponibile")
  void turnoAnnullatoTornaLibero() {
    accediComeCliente();
    Turno turno = turnoLontano();
    inserisciPrenotazione(
        TENNIS_1,
        turno.data(),
        turno.ora(),
        "altro-cliente",
        1200,
        0,
        false,
        "ANNUL-LATO1",
        "annullata",
        "gestore",
        Instant.now(),
        false,
        Instant.now());

    Risposta risposta =
        cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, turno.data(), turno.ora()));

    assertThat(risposta.stato()).isEqualTo(201);
  }

  @Test
  @DisplayName("Non si prenota un turno già iniziato")
  void turnoPassato() {
    accediComeCliente();
    Risposta risposta = cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, oggi(), 8));

    int oraCorrente =
        java.time.ZonedDateTime.now(it.circolo.prenotacampo.dominio.OrarioItalia.ZONA).getHour();
    if (oraCorrente >= 8) {
      assertThat(risposta.stato()).isEqualTo(400);
      assertThat(json(risposta).get("codice").asText()).isEqualTo("turno_passato");
    } else {
      assertThat(risposta.stato()).isEqualTo(201);
    }
  }

  @Test
  @DisplayName("Si prenota da oggi fino a quattordici giorni")
  void intervalloPrenotabile() {
    accediComeCliente();

    Risposta oltreIlLimite =
        cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, oggi().plusDays(15), 10));
    assertThat(oltreIlLimite.stato()).isEqualTo(400);
    assertThat(json(oltreIlLimite).get("codice").asText()).isEqualTo("data_non_valida");

    Risposta nelPassato =
        cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, oggi().minusDays(1), 10));
    assertThat(nelPassato.stato()).isEqualTo(400);
    assertThat(json(nelPassato).get("codice").asText()).isEqualTo("data_non_valida");

    Risposta ultimoGiorno =
        cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, oggi().plusDays(14), 10));
    assertThat(ultimoGiorno.stato()).isEqualTo(201);
  }

  @Test
  @DisplayName("Turni fuori dall'orario 08:00-22:00 non sono validi")
  void orarioLimitato() {
    accediComeCliente();
    LocalDate data = oggi().plusDays(2);

    assertThat(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 7)).stato())
        .isEqualTo(400);
    assertThat(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 22)).stato())
        .isEqualTo(400);
    assertThat(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 8)).stato())
        .isEqualTo(201);
  }

  @Test
  @DisplayName("Massimo due prenotazioni future confermate per cliente")
  void massimoDuePrenotazioniFuture() {
    accediComeCliente();
    LocalDate data = oggi().plusDays(4);

    assertThat(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 10)).stato())
        .isEqualTo(201);
    assertThat(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 11)).stato())
        .isEqualTo(201);

    Risposta terza = cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 12));
    assertThat(terza.stato()).isEqualTo(409);
    assertThat(json(terza).get("codice").asText()).isEqualTo("limite_prenotazioni");
  }

  @Test
  @DisplayName("Le prenotazioni passate e annullate non contano nel limite di due")
  void limiteSoloSulleFutureConfermate() {
    accediComeCliente();
    LocalDate data = oggi().plusDays(4);
    inserisciPrenotazione(
        TENNIS_2,
        oggi().minusDays(2),
        10,
        UTENTE_CLIENTE,
        1200,
        0,
        false,
        "PASSA-TA001",
        "confermata",
        null,
        null,
        true,
        Instant.now().minusSeconds(400_000));
    inserisciPrenotazione(
        TENNIS_2,
        data,
        9,
        UTENTE_CLIENTE,
        1200,
        0,
        false,
        "ANNUL-LATA2",
        "annullata",
        "cliente",
        Instant.now(),
        false,
        Instant.now());

    assertThat(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 10)).stato())
        .isEqualTo(201);
    assertThat(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 11)).stato())
        .isEqualTo(201);
  }

  @Test
  @DisplayName("Con una penale non saldata non si può prenotare")
  void penaleApertaBloccaLaPrenotazione() {
    accediComeCliente();
    inserisciPrenotazione(
        TENNIS_2,
        oggi().minusDays(3),
        10,
        UTENTE_CLIENTE,
        1200,
        600,
        false,
        "PENAL-E0001",
        "annullata",
        "cliente",
        Instant.now().minusSeconds(100_000),
        false,
        Instant.now().minusSeconds(400_000));

    Risposta risposta =
        cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, oggi().plusDays(4), 10));

    assertThat(risposta.stato()).isEqualTo(409);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("penale_aperta");
  }

  @Test
  @DisplayName("Una penale saldata dai tecnici non blocca più le prenotazioni")
  void penaleSaldataNonBlocca() {
    accediComeCliente();
    inserisciPrenotazione(
        TENNIS_2,
        oggi().minusDays(3),
        10,
        UTENTE_CLIENTE,
        1200,
        600,
        true,
        "PENAL-E0002",
        "annullata",
        "cliente",
        Instant.now().minusSeconds(100_000),
        false,
        Instant.now().minusSeconds(400_000));

    assertThat(
            cliente
                .post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, oggi().plusDays(4), 10))
                .stato())
        .isEqualTo(201);
  }

  @Test
  @DisplayName("Ogni prenotazione riceve un codice diverso e non prevedibile")
  void codiciDiversi() {
    accediComeCliente();
    LocalDate data = oggi().plusDays(5);
    String primo =
        json(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 10)))
            .get("codice_prenotazione")
            .asText();
    String secondo =
        json(cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, data, 11)))
            .get("codice_prenotazione")
            .asText();

    assertThat(primo).isNotEqualTo(secondo);
    assertThat(primo).hasSizeGreaterThanOrEqualTo(10);
  }

  private List<Path> messaggiSalvati() throws IOException {
    if (!Files.isDirectory(CARTELLA_EMAIL)) {
      return List.of();
    }
    try (Stream<Path> file = Files.list(CARTELLA_EMAIL)) {
      return file.filter(voce -> voce.toString().endsWith(".eml")).sorted().toList();
    }
  }

  private long quantePrenotazioni() {
    return jdbc.sql("SELECT COUNT(*) FROM prenotazione").query(Long.class).single();
  }

  private String stringa(long id, String colonna) {
    return jdbc.sql("SELECT " + colonna + " FROM prenotazione WHERE id = :id")
        .param("id", id)
        .query(String.class)
        .optional()
        .orElse(null);
  }
}
