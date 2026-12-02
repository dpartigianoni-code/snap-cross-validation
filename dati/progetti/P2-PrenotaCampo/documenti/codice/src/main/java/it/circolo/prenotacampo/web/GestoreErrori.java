package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.persistenza.TurnoOccupatoException;
import jakarta.validation.ConstraintViolationException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.NoHandlerFoundException;

/** Traduce le eccezioni dei servizi REST in risposte JSON {codice, messaggio} in italiano. */
@RestControllerAdvice(basePackages = "it.circolo.prenotacampo.web")
public class GestoreErrori {

  private static final Logger log = LoggerFactory.getLogger(GestoreErrori.class);

  @ExceptionHandler(ErroreApplicativo.class)
  ResponseEntity<Errore> erroreApplicativo(ErroreApplicativo e) {
    return ResponseEntity.status(e.stato()).body(e.corpo());
  }

  @ExceptionHandler(TurnoOccupatoException.class)
  ResponseEntity<Errore> turnoOccupato(TurnoOccupatoException e) {
    return ResponseEntity.status(HttpStatus.CONFLICT)
        .body(
            new Errore(
                "turno_non_disponibile",
                "Il turno non è più disponibile: scegline un altro."));
  }

  @ExceptionHandler({
    MethodArgumentNotValidException.class,
    ConstraintViolationException.class,
    MissingServletRequestParameterException.class,
    MethodArgumentTypeMismatchException.class,
    HttpMessageNotReadableException.class
  })
  ResponseEntity<Errore> datiNonValidi(Exception e) {
    return ResponseEntity.badRequest()
        .body(new Errore("dati_non_validi", messaggioValidazione(e)));
  }

  @ExceptionHandler(NoHandlerFoundException.class)
  ResponseEntity<Errore> nonTrovato(NoHandlerFoundException e) {
    return ResponseEntity.status(HttpStatus.NOT_FOUND)
        .body(new Errore("risorsa_non_trovata", "Risorsa non trovata."));
  }

  @ExceptionHandler(Exception.class)
  ResponseEntity<Errore> erroreInterno(Exception e) {
    log.error("Errore non previsto durante l'elaborazione della richiesta.", e);
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body(
            new Errore(
                "errore_interno", "Si è verificato un errore interno. Riprova più tardi."));
  }

  private static String messaggioValidazione(Exception e) {
    if (e instanceof MethodArgumentNotValidException validazione) {
      return validazione.getBindingResult().getFieldErrors().stream()
          .map(errore -> errore.getDefaultMessage())
          .filter(messaggio -> messaggio != null && !messaggio.isBlank())
          .findFirst()
          .orElse("Dati della richiesta non validi.");
    }
    if (e instanceof MissingServletRequestParameterException mancante) {
      return "Parametro obbligatorio mancante: " + mancante.getParameterName() + ".";
    }
    return "Dati della richiesta non validi.";
  }
}
