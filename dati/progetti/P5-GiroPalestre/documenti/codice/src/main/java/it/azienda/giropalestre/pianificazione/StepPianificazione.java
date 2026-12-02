package it.azienda.giropalestre.pianificazione;

import it.azienda.giropalestre.ElaborazioneException;
import it.azienda.giropalestre.ingresso.TabellaTempi;
import it.azienda.giropalestre.modello.ElencoGiri;
import it.azienda.giropalestre.modello.Giro;
import it.azienda.giropalestre.modello.Ordine;
import it.azienda.giropalestre.modello.OrdineConsegna;
import it.azienda.giropalestre.modello.PalestraTappa;
import it.azienda.giropalestre.modello.Tappa;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.TreeSet;

/**
 * Step di pianificazione: dagli ordini validi e dai tempi di percorrenza ai
 * giri, come funzioni pure (nessun accesso a file, nessuno stato condiviso).
 */
public final class StepPianificazione {

    /** Numero massimo di palestre in un giro. */
    public static final int MAX_PALESTRE_PER_GIRO = 5;

    private static final Comparator<Ordine> PER_NUMERO_ORDINE =
            Comparator.comparing(o -> Objects.toString(o.numeroOrdine(), ""));

    private StepPianificazione() {
    }

    /**
     * Pianificazione completa: composizione dei giri (step 4) e ordine di visita
     * di ogni giro (step 5).
     *
     * @param data   giorno di esecuzione del job, riportato nell'elenco
     * @param ordini ordini validi restituiti dal Registro ordini
     * @param tempi  tempi di percorrenza
     * @throws ElaborazioneException se manca un tempo necessario
     */
    public static ElencoGiri pianifica(LocalDate data, List<Ordine> ordini, TabellaTempi tempi)
            throws ElaborazioneException {
        List<List<PalestraConOrdini>> gruppi = componiGiri(ordini, tempi);
        return ordinaVisite(data, gruppi, tempi);
    }

    /**
     * Step 4 - composizione dei giri, deterministica:
     * <ol>
     *   <li>le palestre con almeno un ordine sono raggruppate per zona;</li>
     *   <li>le zone si elaborano in ordine alfabetico; finche' una zona ha
     *       palestre non assegnate si apre un nuovo giro con fino a 5 palestre
     *       della zona, in ordine di codice;</li>
     *   <li>un giro con meno di 5 palestre si completa con le palestre non
     *       assegnate della zona piu' vicina (minor tempo medio dalla zona del
     *       giro; a parita', codice zona minore), in ordine di codice palestra,
     *       passando di zona in zona per vicinanza.</li>
     * </ol>
     *
     * @return i gruppi di palestre, nell'ordine di apertura dei giri
     * @throws ElaborazioneException se manca un tempo fra zone necessario al completamento
     */
    public static List<List<PalestraConOrdini>> componiGiri(List<Ordine> ordini, TabellaTempi tempi)
            throws ElaborazioneException {
        Map<String, List<PalestraConOrdini>> nonAssegnate = raggruppaPerZona(palestreConOrdini(ordini));

        List<List<PalestraConOrdini>> gruppi = new ArrayList<>();
        for (String zona : List.copyOf(nonAssegnate.keySet())) {
            while (!nonAssegnate.get(zona).isEmpty()) {
                List<PalestraConOrdini> giro = new ArrayList<>();
                preleva(nonAssegnate, zona, giro);
                if (giro.size() < MAX_PALESTRE_PER_GIRO) {
                    completaConZoneVicine(giro, zona, nonAssegnate, tempi);
                }
                gruppi.add(List.copyOf(giro));
            }
        }
        return List.copyOf(gruppi);
    }

    /**
     * Step 5 - ordine di visita di ogni giro e composizione dell'elenco da
     * inviare al palmare e alla fatturazione.
     *
     * @throws ElaborazioneException se manca un tempo necessario al calcolo delle durate
     */
    public static ElencoGiri ordinaVisite(LocalDate data, List<List<PalestraConOrdini>> gruppi,
            TabellaTempi tempi) throws ElaborazioneException {
        List<Giro> giri = new ArrayList<>(gruppi.size());
        for (int i = 0; i < gruppi.size(); i++) {
            giri.add(giro(i + 1, gruppi.get(i), tempi));
        }
        return new ElencoGiri(DateTimeFormatter.ISO_LOCAL_DATE.format(data), giri);
    }

    /**
     * Palestre con almeno un ordine valido: una voce per codice palestra, con
     * tutti i suoi ordini in ordine di numero d'ordine. I dati della palestra
     * sono quelli del suo primo ordine in quest'ordine.
     */
    public static List<PalestraConOrdini> palestreConOrdini(List<Ordine> ordini) {
        List<Ordine> perNumero = new ArrayList<>(ordini);
        perNumero.sort(PER_NUMERO_ORDINE);

        Map<String, List<Ordine>> perPalestra = new LinkedHashMap<>();
        for (Ordine ordine : perNumero) {
            perPalestra.computeIfAbsent(ordine.palestra().codice(), c -> new ArrayList<>()).add(ordine);
        }
        List<PalestraConOrdini> palestre = new ArrayList<>(perPalestra.size());
        perPalestra.forEach((codice, suoiOrdini) ->
                palestre.add(new PalestraConOrdini(suoiOrdini.get(0).palestra(), suoiOrdini)));
        return List.copyOf(palestre);
    }

    /** Palestre per zona (zone in ordine alfabetico, palestre in ordine di codice). */
    private static Map<String, List<PalestraConOrdini>> raggruppaPerZona(List<PalestraConOrdini> palestre) {
        Map<String, List<PalestraConOrdini>> perZona = new TreeMap<>();
        for (PalestraConOrdini palestra : palestre) {
            perZona.computeIfAbsent(palestra.zona(), z -> new ArrayList<>()).add(palestra);
        }
        perZona.values().forEach(lista -> lista.sort(Comparator.comparing(PalestraConOrdini::codice)));
        return perZona;
    }

    /** Sposta nel giro le palestre non assegnate della zona, fino a 5 in tutto. */
    private static void preleva(Map<String, List<PalestraConOrdini>> nonAssegnate, String zona,
            List<PalestraConOrdini> giro) {
        List<PalestraConOrdini> disponibili = nonAssegnate.get(zona);
        if (disponibili == null) {
            return;
        }
        while (!disponibili.isEmpty() && giro.size() < MAX_PALESTRE_PER_GIRO) {
            giro.add(disponibili.remove(0));
        }
    }

    /** Completa il giro con le palestre delle zone piu' vicine a quella del giro. */
    private static void completaConZoneVicine(List<PalestraConOrdini> giro, String zonaGiro,
            Map<String, List<PalestraConOrdini>> nonAssegnate, TabellaTempi tempi)
            throws ElaborazioneException {
        for (String vicina : zonePerVicinanza(zonaGiro, nonAssegnate, tempi)) {
            preleva(nonAssegnate, vicina, giro);
            if (giro.size() == MAX_PALESTRE_PER_GIRO) {
                return;
            }
        }
    }

    /**
     * Zone ancora con palestre non assegnate, diverse da quella del giro,
     * ordinate per tempo medio di percorrenza dalla zona del giro; a parita' di
     * tempo, per codice zona crescente.
     *
     * @throws ElaborazioneException se manca il tempo fra la zona del giro e una delle candidate
     */
    static List<String> zonePerVicinanza(String zonaGiro, Map<String, List<PalestraConOrdini>> nonAssegnate,
            TabellaTempi tempi) throws ElaborazioneException {
        List<String> candidate = new ArrayList<>();
        nonAssegnate.forEach((zona, palestre) -> {
            if (!zona.equals(zonaGiro) && !palestre.isEmpty()) {
                candidate.add(zona);
            }
        });
        Map<String, Integer> distanza = new TreeMap<>();
        for (String zona : candidate) {
            distanza.put(zona, tempi.minuti(zonaGiro, zona));
        }
        candidate.sort(Comparator.<String, Integer>comparing(distanza::get).thenComparing(Comparator.naturalOrder()));
        return candidate;
    }

    /** Un giro: ordine di visita piu' rapido, zone toccate, durata e tappe. */
    private static Giro giro(int numeroGiro, List<PalestraConOrdini> palestre, TabellaTempi tempi)
            throws ElaborazioneException {
        Map<String, PalestraConOrdini> perCodice = new LinkedHashMap<>();
        palestre.forEach(p -> perCodice.put(p.codice(), p));

        OrdineVisita.Sequenza sequenza = OrdineVisita.migliore(List.copyOf(perCodice.keySet()), tempi);

        List<Tappa> tappe = new ArrayList<>(sequenza.codici().size());
        for (int i = 0; i < sequenza.codici().size(); i++) {
            PalestraConOrdini palestra = perCodice.get(sequenza.codici().get(i));
            tappe.add(new Tappa(i + 1, PalestraTappa.da(palestra.palestra()),
                    palestra.ordini().stream().map(OrdineConsegna::da).toList()));
        }
        List<String> zone = new ArrayList<>(new TreeSet<>(palestre.stream().map(PalestraConOrdini::zona).toList()));
        return new Giro(numeroGiro, zone, sequenza.durataMinuti(), tappe);
    }
}
