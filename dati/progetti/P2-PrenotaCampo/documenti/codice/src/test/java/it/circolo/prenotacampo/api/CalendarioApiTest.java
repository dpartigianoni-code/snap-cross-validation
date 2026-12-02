package it.circolo.prenotacampo.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import it.circolo.prenotacampo.api.ClienteHttp.Risposta;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** RF01 calendario settimanale per campo, RNF10 prezzi dei turni liberi. */
class CalendarioApiTest extends ApiTestBase {

  @Test
  @DisplayName("I campi sono Tennis 1, Tennis 2 e Padel 1")
  void campiDelCircolo() {
    accediComeCliente();
    JsonNode campi = json(cliente.get("/api/campi"));
    assertThat(campi).hasSize(3);
    assertThat(nomi(campi)).containsExactly("Tennis 1", "Tennis 2", "Padel 1");
    assertThat(campi.get(0).get("tipo").asText()).isEqualTo("tennis");
    assertThat(campi.get(2).get("tipo").asText()).isEqualTo("padel");
  }

  @Test
  @DisplayName("Il calendario mostra sette giorni di turni dalle 08:00 alle 22:00")
  void setteGiorniDiTurni() {
    accediComeCliente();
    LocalDate dal = oggi();
    JsonNode turni = json(cliente.get("/api/calendario?campo_id=" + TENNIS_1 + "&dal=" + dal));

    assertThat(turni).hasSize(7 * 14);
    assertThat(turni.get(0).get("data").asText()).isEqualTo(dal.toString());
    assertThat(turni.get(0).get("ora_inizio").asInt()).isEqualTo(8);
    assertThat(turni.get(13).get("ora_inizio").asInt()).isEqualTo(21);
    assertThat(turni.get(turni.size() - 1).get("data").asText())
        .isEqualTo(dal.plusDays(6).toString());
  }

  @Test
  @DisplayName("Ogni turno libero riporta il prezzo, con la maggiorazione serale dalle 18:00")
  void prezziDeiTurni() {
    accediComeCliente();
    LocalDate dal = oggi().plusDays(2);

    JsonNode tennis = json(cliente.get("/api/calendario?campo_id=" + TENNIS_1 + "&dal=" + dal));
    assertThat(prezzo(tennis, dal, 10)).isEqualTo(1200);
    assertThat(prezzo(tennis, dal, 17)).isEqualTo(1200);
    assertThat(prezzo(tennis, dal, 18)).isEqualTo(1440);

    JsonNode padel = json(cliente.get("/api/calendario?campo_id=" + PADEL_1 + "&dal=" + dal));
    assertThat(prezzo(padel, dal, 10)).isEqualTo(1600);
    assertThat(prezzo(padel, dal, 18)).isEqualTo(1920);
  }

  @Test
  @DisplayName("I turni prenotati risultano occupati e quelli già iniziati risultano passati")
  void turniOccupatiEPassati() {
    accediComeCliente();
    LocalDate dal = oggi();
    Turno libero = turnoLontano();
    inserisciConfermata(TENNIS_1, libero.data(), libero.ora(), 1200, "OCCUP-ATO01");

    JsonNode turni = json(cliente.get("/api/calendario?campo_id=" + TENNIS_1 + "&dal=" + dal));
    assertThat(stato(turni, libero.data(), libero.ora())).isEqualTo("occupato");

    // Il turno delle 08:00 di oggi è passato se l'ora corrente è successiva alle 08:00.
    int oraCorrente = java.time.ZonedDateTime.now(it.circolo.prenotacampo.dominio.OrarioItalia.ZONA).getHour();
    if (oraCorrente > 8) {
      assertThat(stato(turni, dal, 8)).isEqualTo("passato");
    }
    assertThat(stato(turni, dal.plusDays(1), 10)).isEqualTo("libero");
  }

  @Test
  @DisplayName("L'occupazione di un campo non influenza gli altri campi")
  void occupazionePerCampo() {
    accediComeCliente();
    Turno turno = turnoLontano();
    inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1200, "OCCUP-ATO02");

    JsonNode tennis2 =
        json(cliente.get("/api/calendario?campo_id=" + TENNIS_2 + "&dal=" + oggi()));
    assertThat(stato(tennis2, turno.data(), turno.ora())).isEqualTo("libero");
  }

  @Test
  @DisplayName("Il calendario non si apre oltre l'intervallo prenotabile")
  void intervalloLimitato() {
    accediComeCliente();
    Risposta troppoAvanti =
        cliente.get("/api/calendario?campo_id=" + TENNIS_1 + "&dal=" + oggi().plusDays(20));
    assertThat(troppoAvanti.stato()).isEqualTo(400);
    assertThat(json(troppoAvanti).get("codice").asText()).isEqualTo("intervallo_non_valido");

    Risposta nelPassato =
        cliente.get("/api/calendario?campo_id=" + TENNIS_1 + "&dal=" + oggi().minusDays(1));
    assertThat(nelPassato.stato()).isEqualTo(400);
  }

  @Test
  @DisplayName("Un campo inesistente dà 404")
  void campoInesistente() {
    accediComeCliente();
    Risposta risposta = cliente.get("/api/calendario?campo_id=99&dal=" + oggi());
    assertThat(risposta.stato()).isEqualTo(404);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("campo_non_trovato");
  }

  @Test
  @DisplayName("Anche il gestore può consultare il calendario")
  void calendarioAncheAlGestore() {
    accediComeGestore();
    assertThat(cliente.get("/api/calendario?campo_id=" + TENNIS_1).stato()).isEqualTo(200);
  }

  private static List<String> nomi(JsonNode campi) {
    List<String> elenco = new ArrayList<>();
    campi.forEach(campo -> elenco.add(campo.get("nome").asText()));
    return elenco;
  }

  private static JsonNode turnoDi(JsonNode turni, LocalDate data, int ora) {
    for (JsonNode turno : turni) {
      if (turno.get("data").asText().equals(data.toString())
          && turno.get("ora_inizio").asInt() == ora) {
        return turno;
      }
    }
    throw new AssertionError("Turno non trovato: " + data + " ore " + ora);
  }

  private static int prezzo(JsonNode turni, LocalDate data, int ora) {
    return turnoDi(turni, data, ora).get("prezzo_centesimi").asInt();
  }

  private static String stato(JsonNode turni, LocalDate data, int ora) {
    return turnoDi(turni, data, ora).get("stato").asText();
  }
}
