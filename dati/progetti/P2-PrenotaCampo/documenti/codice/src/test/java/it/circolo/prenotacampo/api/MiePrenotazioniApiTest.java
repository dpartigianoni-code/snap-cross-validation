package it.circolo.prenotacampo.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import it.circolo.prenotacampo.api.ClienteHttp.Risposta;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** RF03 "Le mie prenotazioni" e RF04 annullamento da parte del cliente. */
class MiePrenotazioniApiTest extends ApiTestBase {

  @Test
  @DisplayName("Il cliente vede le proprie prenotazioni dal giorno corrente, in ordine crescente")
  void elencoOrdinato() {
    accediComeCliente();
    LocalDate domani = oggi().plusDays(1);
    inserisciConfermata(TENNIS_1, oggi().plusDays(5), 9, 1200, "TERZA-00001");
    inserisciConfermata(TENNIS_1, domani, 18, 1440, "SECON-DA001");
    inserisciConfermata(PADEL_1, domani, 9, 1600, "PRIMA-00001");
    inserisciPrenotazione(
        TENNIS_2,
        oggi().minusDays(1),
        10,
        UTENTE_CLIENTE,
        1200,
        0,
        false,
        "IERI-000001",
        "confermata",
        null,
        null,
        true,
        Instant.now().minusSeconds(200_000));
    inserisciPrenotazione(
        TENNIS_2,
        domani,
        20,
        "altro-cliente",
        1440,
        0,
        false,
        "ALTRU-I0001",
        "confermata",
        null,
        null,
        false,
        Instant.now());

    JsonNode elenco = json(cliente.get("/api/mie-prenotazioni"));

    assertThat(codici(elenco)).containsExactly("PRIMA-00001", "SECON-DA001", "TERZA-00001");
    JsonNode prima = elenco.get(0);
    assertThat(prima.get("data").asText()).isEqualTo(domani.toString());
    assertThat(prima.get("ora_inizio").asInt()).isEqualTo(9);
    assertThat(prima.get("campo_nome").asText()).isEqualTo("Padel 1");
    assertThat(prima.get("prezzo_centesimi").asInt()).isEqualTo(1600);
    assertThat(prima.get("penale_centesimi").asInt()).isZero();
    assertThat(prima.get("stato").asText()).isEqualTo("confermata");
  }

  @Test
  @DisplayName("L'elenco comprende le prenotazioni annullate con il loro stato")
  void comprendeLeAnnullate() {
    accediComeCliente();
    inserisciPrenotazione(
        TENNIS_1,
        oggi().plusDays(2),
        10,
        UTENTE_CLIENTE,
        1200,
        600,
        false,
        "ANNUL-LATA1",
        "annullata",
        "cliente",
        Instant.now(),
        false,
        Instant.now().minusSeconds(100_000));

    JsonNode elenco = json(cliente.get("/api/mie-prenotazioni"));

    assertThat(elenco).hasSize(1);
    assertThat(elenco.get(0).get("stato").asText()).isEqualTo("annullata");
    assertThat(elenco.get(0).get("motivo_annullamento").asText()).isEqualTo("cliente");
    assertThat(elenco.get(0).get("penale_centesimi").asInt()).isEqualTo(600);
    assertThat(elenco.get(0).get("annullabile").asBoolean()).isFalse();
    assertThat(elenco.get(0).get("penale_prevista_centesimi").isNull()).isTrue();
  }

  @Test
  @DisplayName("Oltre 24 ore prima del turno l'annullamento è gratuito e immediato")
  void annullamentoGratuito() {
    accediComeCliente();
    Turno turno = turnoLontano();
    long id = inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1200, "GRATI-S0001");

    JsonNode elenco = json(cliente.get("/api/mie-prenotazioni"));
    assertThat(elenco.get(0).get("annullabile").asBoolean()).isTrue();
    assertThat(elenco.get(0).get("penale_prevista_centesimi").asInt()).isZero();

    Risposta risposta = cliente.post("/api/mie-prenotazioni/" + id + "/annullamento", null);

    assertThat(risposta.stato()).isEqualTo(200);
    assertThat(json(risposta).get("stato").asText()).isEqualTo("annullata");
    assertThat(json(risposta).get("motivo_annullamento").asText()).isEqualTo("cliente");
    assertThat(json(risposta).get("penale_centesimi").asInt()).isZero();
    assertThat(statoDi(id)).isEqualTo("annullata");
    assertThat(penaleDi(id)).isZero();
  }

  @Test
  @DisplayName("Entro 24 ore dal turno l'annullamento comporta la penale del 50%")
  void annullamentoConPenale() {
    accediComeCliente();
    Turno turno = turnoEntro24Ore();
    long id = inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1440, "PENAL-E0003");

    JsonNode elenco = json(cliente.get("/api/mie-prenotazioni"));
    assertThat(elenco.get(0).get("annullabile").asBoolean()).isTrue();
    assertThat(elenco.get(0).get("penale_prevista_centesimi").asInt()).isEqualTo(720);

    Risposta risposta = cliente.post("/api/mie-prenotazioni/" + id + "/annullamento", null);

    assertThat(risposta.stato()).isEqualTo(200);
    assertThat(json(risposta).get("penale_centesimi").asInt()).isEqualTo(720);
    assertThat(penaleDi(id)).isEqualTo(720);
    assertThat(statoDi(id)).isEqualTo("annullata");
  }

  @Test
  @DisplayName("Dopo la fine del turno il cliente non può più annullare")
  void turnoTerminato() {
    accediComeCliente();
    long id =
        inserisciPrenotazione(
            TENNIS_1,
            oggi().minusDays(1),
            10,
            UTENTE_CLIENTE,
            1200,
            0,
            false,
            "TERMI-NATO1",
            "confermata",
            null,
            null,
            true,
            Instant.now().minusSeconds(200_000));

    Risposta risposta = cliente.post("/api/mie-prenotazioni/" + id + "/annullamento", null);

    assertThat(risposta.stato()).isEqualTo(409);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("turno_terminato");
    assertThat(statoDi(id)).isEqualTo("confermata");
  }

  @Test
  @DisplayName("Il cliente non può annullare le prenotazioni di altri")
  void soloLeProprie() {
    accediComeCliente();
    long id =
        inserisciPrenotazione(
            TENNIS_1,
            oggi().plusDays(3),
            10,
            "altro-cliente",
            1200,
            0,
            false,
            "ALTRU-I0002",
            "confermata",
            null,
            null,
            false,
            Instant.now());

    Risposta risposta = cliente.post("/api/mie-prenotazioni/" + id + "/annullamento", null);

    assertThat(risposta.stato()).isEqualTo(404);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("prenotazione_non_trovata");
    assertThat(statoDi(id)).isEqualTo("confermata");
  }

  @Test
  @DisplayName("Una prenotazione già annullata non si annulla di nuovo")
  void annullamentoRipetuto() {
    accediComeCliente();
    Turno turno = turnoLontano();
    long id = inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1200, "DOPPI-O0001");

    assertThat(cliente.post("/api/mie-prenotazioni/" + id + "/annullamento", null).stato())
        .isEqualTo(200);
    Risposta seconda = cliente.post("/api/mie-prenotazioni/" + id + "/annullamento", null);

    assertThat(seconda.stato()).isEqualTo(409);
    assertThat(json(seconda).get("codice").asText()).isEqualTo("prenotazione_non_confermata");
  }

  @Test
  @DisplayName("L'annullamento liquida il turno e ne consente la riprenotazione")
  void turnoLiberatoDopoAnnullamento() {
    accediComeCliente();
    Turno turno = turnoLontano();
    long id = inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1200, "LIBER-ATO01");

    cliente.post("/api/mie-prenotazioni/" + id + "/annullamento", null);

    assertThat(
            cliente
                .post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, turno.data(), turno.ora()))
                .stato())
        .isEqualTo(201);
  }

  private static List<String> codici(JsonNode elenco) {
    List<String> codici = new ArrayList<>();
    elenco.forEach(riga -> codici.add(riga.get("codice_prenotazione").asText()));
    return codici;
  }
}
