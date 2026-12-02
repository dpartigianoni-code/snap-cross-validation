package it.circolo.prenotacampo.configurazione;

import it.circolo.prenotacampo.identita.FornitoreIdentita;
import it.circolo.prenotacampo.identita.Identita;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Traduce l'utente restituito dall'interfaccia di identita nel contesto di sicurezza, in modo che
 * le regole di autorizzazione (401/403) siano applicate in un unico punto.
 */
public class FiltroIdentita extends OncePerRequestFilter {

  private final FornitoreIdentita fornitore;

  public FiltroIdentita(FornitoreIdentita fornitore) {
    this.fornitore = fornitore;
  }

  @Override
  protected void doFilterInternal(
      HttpServletRequest richiesta, HttpServletResponse risposta, FilterChain catena)
      throws ServletException, IOException {
    fornitore
        .utenteCorrente(richiesta)
        .ifPresent(utente -> SecurityContextHolder.getContext().setAuthentication(autenticazione(utente)));
    catena.doFilter(richiesta, risposta);
  }

  private static UsernamePasswordAuthenticationToken autenticazione(Identita utente) {
    SimpleGrantedAuthority ruolo =
        new SimpleGrantedAuthority("ROLE_" + utente.ruolo().name().toUpperCase());
    return UsernamePasswordAuthenticationToken.authenticated(utente, null, List.of(ruolo));
  }
}
