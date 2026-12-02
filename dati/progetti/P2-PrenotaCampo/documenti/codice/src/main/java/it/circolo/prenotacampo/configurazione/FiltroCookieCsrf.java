package it.circolo.prenotacampo.configurazione;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Forza la generazione del token CSRF a ogni richiesta, cosi' che il cookie con il token sia sempre
 * presente nel browser prima del primo invio di un modulo.
 */
public final class FiltroCookieCsrf extends OncePerRequestFilter {

  @Override
  protected void doFilterInternal(
      HttpServletRequest richiesta, HttpServletResponse risposta, FilterChain catena)
      throws ServletException, IOException {
    CsrfToken token = (CsrfToken) richiesta.getAttribute(CsrfToken.class.getName());
    if (token != null) {
      token.getToken();
    }
    catena.doFilter(richiesta, risposta);
  }
}
