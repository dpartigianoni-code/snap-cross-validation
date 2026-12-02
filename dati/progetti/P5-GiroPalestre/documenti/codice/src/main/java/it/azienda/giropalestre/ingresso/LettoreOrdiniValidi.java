package it.azienda.giropalestre.ingresso;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.modello.Ordine;

import java.util.List;

/**
 * Lettura del JSON degli ordini validi restituito dal Registro ordini.
 * Nessun controllo di merito sugli ordini: si verifica solo che il documento
 * abbia la struttura del formato di scambio (Ingresso 1).
 */
public final class LettoreOrdiniValidi {

    private static final ObjectMapper MAPPER = JsonMapper.builder()
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .build();

    static {
        // Limiti espliciti sul documento in ingresso (difesa in profondita').
        MAPPER.getFactory().setStreamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(32)
                .maxNumberLength(20)
                .maxStringLength(100_000)
                .build());
    }

    private LettoreOrdiniValidi() {
    }

    /**
     * Converte il JSON degli ordini validi nella lista degli ordini.
     *
     * @throws ElaborazioneException se il JSON non ha la forma del formato di scambio
     */
    public static List<Ordine> leggi(String json) throws ElaborazioneException {
        if (json == null || json.isBlank()) {
            throw new ElaborazioneException("Il Registro ordini non ha restituito alcun JSON");
        }
        List<Ordine> ordini;
        try {
            ordini = MAPPER.readValue(json, new TypeReference<List<Ordine>>() {
            });
        } catch (JsonMappingException e) {
            throw new ElaborazioneException(
                    "JSON degli ordini validi non conforme al formato di scambio: " + e.getOriginalMessage(), e);
        } catch (JsonProcessingException e) {
            throw new ElaborazioneException(
                    "JSON degli ordini validi non valido: " + e.getOriginalMessage(), e);
        }
        if (ordini == null) {
            throw new ElaborazioneException("JSON degli ordini validi vuoto (atteso un array)");
        }
        for (int i = 0; i < ordini.size(); i++) {
            verificaStruttura(ordini.get(i), i);
        }
        return List.copyOf(ordini);
    }

    /**
     * Le proprieta' usate per pianificare devono esserci: senza codice e zona
     * della palestra l'ordine non e' collocabile in un giro. Non e' un controllo
     * sull'ordine, ma sulla forma del documento di scambio.
     */
    private static void verificaStruttura(Ordine ordine, int posizione) throws ElaborazioneException {
        if (ordine == null) {
            throw new ElaborazioneException(
                    "JSON degli ordini validi: elemento " + posizione + " nullo");
        }
        if (ordine.palestra() == null) {
            throw new ElaborazioneException("JSON degli ordini validi: elemento " + posizione
                    + " senza la proprieta' palestra");
        }
        if (vuoto(ordine.palestra().codice())) {
            throw new ElaborazioneException("JSON degli ordini validi: elemento " + posizione
                    + " senza palestra.codice");
        }
        if (vuoto(ordine.palestra().zona())) {
            throw new ElaborazioneException("JSON degli ordini validi: elemento " + posizione
                    + " senza palestra.zona");
        }
    }

    private static boolean vuoto(String valore) {
        return valore == null || valore.isBlank();
    }
}
