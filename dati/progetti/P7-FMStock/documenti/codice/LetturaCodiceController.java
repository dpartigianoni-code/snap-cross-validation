// C:\tesi\repo\tesi-snap-P7\src\main\java\it\fmstock\p7\LetturaCodiceController.java
package it.fmstock.p7;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

/**
 * Endpoint condiviso dai pulsanti di scansione nelle operazioni
 * di inserimento, ricerca e rimozione del prodotto.
 */
@RestController
@RequestMapping("/api/prodotti")
public class LetturaCodiceController {

    public record RichiestaLettura(String codiceLetto) {}

    public record DatiProdotto(
            String codiceProdotto,
            String scadenza,
            String nome,
            String marca,
            String lotto
    ) {}

    @PostMapping(
            value = "/letture-codice",
            consumes = "application/json",
            produces = "application/json"
    )
    public DatiProdotto leggi(@RequestBody RichiestaLettura richiesta) {
        if (richiesta == null || richiesta.codiceLetto() == null) {
            throw nonValido("Codice letto obbligatorio");
        }

        String[] campi = richiesta.codiceLetto().split("\\|", -1);

        if (campi.length != 6 || !"V1".equals(campi[0])) {
            throw nonValido(
                    "Formato richiesto: V1|codiceProdotto|scadenza|nome|marca|lotto"
            );
        }

        for (int i = 1; i < campi.length; i++) {
            if (campi[i].isBlank()) {
                throw nonValido("Tutti i campi del prodotto sono obbligatori");
            }
        }

        if (!campi[2].matches("[0-9]{4}-[0-9]{2}-[0-9]{2}")) {
            throw nonValido("Scadenza non valida: usare YYYY-MM-DD");
        }

        try {
            LocalDate.parse(campi[2], DateTimeFormatter.ISO_LOCAL_DATE);
        } catch (DateTimeParseException e) {
            throw nonValido(
                    "Scadenza non valida: usare una data reale in formato YYYY-MM-DD"
            );
        }

        return new DatiProdotto(
                campi[1],
                campi[2],
                campi[3],
                campi[4],
                campi[5]
        );
    }

    private static ResponseStatusException nonValido(String messaggio) {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, messaggio);
    }
}