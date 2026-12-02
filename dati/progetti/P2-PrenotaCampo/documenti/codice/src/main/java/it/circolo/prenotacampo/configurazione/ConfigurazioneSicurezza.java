package it.circolo.prenotacampo.configurazione;

import com.fasterxml.jackson.databind.ObjectMapper;
import it.circolo.prenotacampo.identita.FornitoreIdentita;
import it.circolo.prenotacampo.web.Errore;
import it.circolo.prenotacampo.web.ErroreNonAutenticato;
import jakarta.servlet.http.HttpServletResponse;
import java.nio.charset.StandardCharsets;
import org.springframework.boot.autoconfigure.condition.ConditionalOnWebApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.HeadersConfigurer.FrameOptionsConfig;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

/**
 * Regole di sicurezza: autorizzazione per ruolo sui servizi REST, protezione CSRF con token in un
 * cookie ripetuto in un'intestazione, intestazioni di sicurezza, risposte di errore in JSON.
 */
@Configuration
@ConditionalOnWebApplication(type = ConditionalOnWebApplication.Type.SERVLET)
public class ConfigurazioneSicurezza {

  private static final String POLITICA_CONTENUTI =
      "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
          + "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
          + "frame-ancestors 'none'";

  @Bean
  SecurityFilterChain catenaFiltri(
      HttpSecurity http, FornitoreIdentita fornitore, ObjectMapper jackson) throws Exception {
    http.csrf(
            csrf ->
                csrf.csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
                    .csrfTokenRequestHandler(new GestoreCsrfSpa()))
        .authorizeHttpRequests(
            regole ->
                regole
                    .requestMatchers("/api/identita", "/api/identita/**")
                    .permitAll()
                    .requestMatchers("/api/gestore/**")
                    .hasRole("GESTORE")
                    .requestMatchers("/api/**")
                    .authenticated()
                    .anyRequest()
                    .permitAll())
        .exceptionHandling(
            gestione ->
                gestione
                    .authenticationEntryPoint(puntoIngresso(fornitore, jackson))
                    .accessDeniedHandler(accessoNegato(jackson)))
        .headers(
            intestazioni ->
                intestazioni
                    .frameOptions(FrameOptionsConfig::deny)
                    .contentSecurityPolicy(csp -> csp.policyDirectives(POLITICA_CONTENUTI))
                    .referrerPolicy(Customizer.withDefaults()))
        .requestCache(cache -> cache.disable())
        .anonymous(Customizer.withDefaults())
        .formLogin(configurazione -> configurazione.disable())
        .httpBasic(configurazione -> configurazione.disable())
        .logout(configurazione -> configurazione.disable())
        .addFilterBefore(new FiltroIdentita(fornitore), AuthorizationFilter.class)
        .addFilterBefore(new FiltroCookieCsrf(), AuthorizationFilter.class);
    return http.build();
  }

  private AuthenticationEntryPoint puntoIngresso(
      FornitoreIdentita fornitore, ObjectMapper jackson) {
    return (richiesta, risposta, eccezione) ->
        scrivi(
            risposta,
            HttpServletResponse.SC_UNAUTHORIZED,
            jackson,
            new ErroreNonAutenticato(
                ErroreNonAutenticato.CODICE,
                ErroreNonAutenticato.MESSAGGIO,
                fornitore.simulata() ? "simulata" : "reale",
                fornitore.urlAccesso()));
  }

  private AccessDeniedHandler accessoNegato(ObjectMapper jackson) {
    return (richiesta, risposta, eccezione) -> {
      if (eccezione instanceof org.springframework.security.web.csrf.CsrfException) {
        scrivi(
            risposta,
            HttpServletResponse.SC_FORBIDDEN,
            jackson,
            new Errore(
                "csrf_non_valido",
                "Richiesta non valida: ricarica la pagina e riprova."));
        return;
      }
      scrivi(
          risposta,
          HttpServletResponse.SC_FORBIDDEN,
          jackson,
          new Errore("ruolo_non_autorizzato", "Non hai i permessi per questa operazione."));
    };
  }

  private static void scrivi(
      HttpServletResponse risposta, int stato, ObjectMapper jackson, Object corpo)
      throws java.io.IOException {
    risposta.setStatus(stato);
    risposta.setContentType(MediaType.APPLICATION_JSON_VALUE);
    risposta.setCharacterEncoding(StandardCharsets.UTF_8.name());
    risposta.getWriter().write(jackson.writeValueAsString(corpo));
  }
}
