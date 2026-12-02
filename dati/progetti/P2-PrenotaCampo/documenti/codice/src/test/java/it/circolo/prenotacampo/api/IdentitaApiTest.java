package it.circolo.prenotacampo.api;

import static org.assertj.core.api.Assertions.assertThat;

import it.circolo.prenotacampo.api.ClienteHttp.Risposta;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** RNF04 accesso e ruoli, RNF05 protezione CSRF. */
class IdentitaApiTest extends ApiTestBase {

  @Test
  @DisplayName("Senza accesso i servizi rispondono 401 con indicazioni per il frontend")
  void senzaAccesso401() {
    Risposta identita = cliente.get("/api/identita");
    assertThat(identita.stato()).isEqualTo(401);
    assertThat(json(identita).get("codice").asText()).isEqualTo("non_autenticato");
    assertThat(json(identita).get("messaggio").asText()).isNotBlank();
    assertThat(json(identita).get("modalita_identita").asText()).isEqualTo("simulata");
    assertThat(json(identita).get("url_accesso").asText())
        .isEqualTo("https://www.circolo.example/accesso");

    for (String percorso :
        new String[] {
          "/api/campi",
          "/api/calendario?campo_id=1",
          "/api/mie-prenotazioni",
          "/api/gestore/prenotazioni"
        }) {
      Risposta risposta = cliente.get(percorso);
      assertThat(risposta.stato()).as(percorso).isEqualTo(401);
      assertThat(json(risposta).get("codice").asText()).isEqualTo("non_autenticato");
    }
  }

  @Test
  @DisplayName("Il comando di test \"Accedi come\" imposta il ruolo nella sessione")
  void accediComeImpostaIlRuolo() {
    accediComeCliente();
    Risposta comeCliente = cliente.get("/api/identita");
    assertThat(comeCliente.stato()).isEqualTo(200);
    assertThat(json(comeCliente).get("ruolo").asText()).isEqualTo("cliente");
    assertThat(json(comeCliente).get("nome").asText()).isEqualTo("Giulia Rossi");
    assertThat(json(comeCliente).get("email").asText()).isEqualTo("giulia.rossi@example.it");
    assertThat(json(comeCliente).get("cellulare").asText()).isEqualTo("+393351234567");
    assertThat(json(comeCliente).get("simulata").asBoolean()).isTrue();

    accediComeGestore();
    assertThat(json(cliente.get("/api/identita")).get("ruolo").asText()).isEqualTo("gestore");
  }

  @Test
  @DisplayName("Le funzioni del gestore richiedono il ruolo gestore (403 per il cliente)")
  void funzioniGestoreSoloAlGestore() {
    accediComeCliente();
    Risposta elenco = cliente.get("/api/gestore/prenotazioni");
    assertThat(elenco.stato()).isEqualTo(403);
    assertThat(json(elenco).get("codice").asText()).isEqualTo("ruolo_non_autorizzato");

    accediComeGestore();
    assertThat(cliente.get("/api/gestore/prenotazioni").stato()).isEqualTo(200);
  }

  @Test
  @DisplayName("Il gestore non può prenotare per conto dei clienti")
  void gestoreNonPrenota() {
    accediComeGestore();
    Turno turno = turnoLontano();
    Risposta risposta =
        cliente.post("/api/prenotazioni", corpoPrenotazione(TENNIS_1, turno.data(), turno.ora()));
    assertThat(risposta.stato()).isEqualTo(403);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("solo_cliente");
  }

  @Test
  @DisplayName("Senza il token CSRF nell'intestazione gli invii sono rifiutati")
  void csrfObbligatorio() {
    accediComeCliente();
    assertThat(cliente.tokenCsrf()).isNotBlank();

    Turno turno = turnoLontano();
    Risposta risposta =
        cliente.postSenzaCsrf(
            "/api/prenotazioni", corpoPrenotazione(TENNIS_1, turno.data(), turno.ora()));

    assertThat(risposta.stato()).isEqualTo(403);
    assertThat(json(risposta).get("codice").asText()).isNotBlank();
    assertThat(json(risposta).get("messaggio").asText()).isNotBlank();
    assertThat(
            jdbc.sql("SELECT COUNT(*) FROM prenotazione").query(Long.class).single())
        .isZero();
  }

  @Test
  @DisplayName("L'informativa privacy è pubblica, consultabile anche senza accesso")
  void informativaPubblica() {
    Risposta risposta = cliente.get("/informativa-privacy");
    assertThat(risposta.stato()).isEqualTo(200);
    assertThat(risposta.tipoContenuto()).contains("text/html");
  }
}
