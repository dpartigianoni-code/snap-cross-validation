package it.circolo.prenotacampo.web;

import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

/**
 * Consegna la pagina del frontend per gli indirizzi gestiti da React Router, cosi' che i
 * collegamenti diretti e l'aggiornamento della pagina funzionino.
 */
@Controller
public class RotteFrontend {

  @GetMapping({"/", "/prenota", "/mie-prenotazioni", "/gestore", "/informativa-privacy"})
  String pagina() {
    return "forward:/index.html";
  }
}
