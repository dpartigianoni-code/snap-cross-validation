package it.circolo.prenotacampo.configurazione;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

/**
 * Gestione del token CSRF adatta a un'applicazione a pagina singola: il token viaggia in un cookie
 * leggibile dal frontend e viene ripetuto in un'intestazione della richiesta. Il confronto fra il
 * valore ricevuto e quello atteso e' eseguito a tempo costante da Spring Security.
 */
public final class GestoreCsrfSpa extends CsrfTokenRequestAttributeHandler {

  private final CsrfTokenRequestHandler delegato = new XorCsrfTokenRequestAttributeHandler();

  @Override
  public void handle(
      HttpServletRequest richiesta, HttpServletResponse risposta, Supplier<CsrfToken> token) {
    delegato.handle(richiesta, risposta, token);
  }

  @Override
  public String resolveCsrfTokenValue(HttpServletRequest richiesta, CsrfToken token) {
    // Il valore inviato nell'intestazione e' quello grezzo letto dal cookie.
    if (StringUtils.hasText(richiesta.getHeader(token.getHeaderName()))) {
      return super.resolveCsrfTokenValue(richiesta, token);
    }
    return delegato.resolveCsrfTokenValue(richiesta, token);
  }
}
