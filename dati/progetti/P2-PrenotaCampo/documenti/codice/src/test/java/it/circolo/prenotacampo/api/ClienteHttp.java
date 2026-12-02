package it.circolo.prenotacampo.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.CookieHandler;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

/**
 * Client HTTP per i test: conserva i cookie come un browser e ripete il token CSRF
 * nell'intestazione delle richieste che modificano dati.
 */
public class ClienteHttp {

  /** Risposta di un servizio REST. */
  public record Risposta(int stato, String corpo, byte[] byteCorpo, String tipoContenuto) {

    /** Corpo interpretato come JSON. */
    public JsonNode json(ObjectMapper jackson) {
      try {
        return jackson.readTree(corpo);
      } catch (IOException e) {
        throw new IllegalStateException("Corpo non JSON: " + corpo, e);
      }
    }
  }

  private static final String COOKIE_CSRF = "XSRF-TOKEN";
  private static final String INTESTAZIONE_CSRF = "X-XSRF-TOKEN";

  private final String base;
  private final CookieManager cookie;
  private final HttpClient http;

  public ClienteHttp(String base) {
    this.base = base;
    this.cookie = new CookieManager(null, CookiePolicy.ACCEPT_ALL);
    CookieHandler.setDefault(null);
    this.http =
        HttpClient.newBuilder()
            .cookieHandler(cookie)
            .connectTimeout(Duration.ofSeconds(10))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
  }

  /** Richiesta GET. */
  public Risposta get(String percorso) {
    return esegui(richiesta(percorso).GET().build());
  }

  /** Richiesta POST con corpo JSON; il token CSRF viene aggiunto automaticamente. */
  public Risposta post(String percorso, String corpoJson) {
    HttpRequest.Builder costruttore =
        richiesta(percorso)
            .header("Content-Type", "application/json")
            .POST(
                corpoJson == null
                    ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers.ofString(corpoJson));
    String token = tokenCsrf();
    if (token != null) {
      costruttore.header(INTESTAZIONE_CSRF, token);
    }
    return esegui(costruttore.build());
  }

  /** Richiesta POST senza il token CSRF, per verificare la protezione. */
  public Risposta postSenzaCsrf(String percorso, String corpoJson) {
    return esegui(
        richiesta(percorso)
            .header("Content-Type", "application/json")
            .POST(
                corpoJson == null
                    ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers.ofString(corpoJson))
            .build());
  }

  /** Token CSRF presente nei cookie, oppure null. */
  public String tokenCsrf() {
    List<HttpCookie> cookies = cookie.getCookieStore().getCookies();
    for (HttpCookie voce : cookies) {
      if (COOKIE_CSRF.equals(voce.getName())) {
        return voce.getValue();
      }
    }
    return null;
  }

  /** Dimentica i cookie: equivale a un browser nuovo. */
  public void dimenticaSessione() {
    cookie.getCookieStore().removeAll();
  }

  private HttpRequest.Builder richiesta(String percorso) {
    return HttpRequest.newBuilder(URI.create(base + percorso))
        .timeout(Duration.ofSeconds(30))
        .header("Accept", "application/json");
  }

  private Risposta esegui(HttpRequest richiesta) {
    try {
      HttpResponse<byte[]> risposta =
          http.send(richiesta, HttpResponse.BodyHandlers.ofByteArray());
      byte[] corpo = risposta.body();
      return new Risposta(
          risposta.statusCode(),
          new String(corpo, java.nio.charset.StandardCharsets.UTF_8),
          corpo,
          risposta.headers().firstValue("Content-Type").orElse(""));
    } catch (IOException e) {
      throw new IllegalStateException("Richiesta non riuscita: " + richiesta.uri(), e);
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      throw new IllegalStateException("Richiesta interrotta: " + richiesta.uri(), e);
    }
  }
}
