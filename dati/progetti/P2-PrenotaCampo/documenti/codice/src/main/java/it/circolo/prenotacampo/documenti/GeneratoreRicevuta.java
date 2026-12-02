package it.circolo.prenotacampo.documenti;

import com.lowagie.text.Document;
import com.lowagie.text.DocumentException;
import com.lowagie.text.Element;
import com.lowagie.text.Font;
import com.lowagie.text.FontFactory;
import com.lowagie.text.PageSize;
import com.lowagie.text.Paragraph;
import com.lowagie.text.pdf.PdfPTable;
import com.lowagie.text.pdf.PdfWriter;
import it.circolo.prenotacampo.configurazione.ProprietaApplicazione;
import it.circolo.prenotacampo.dominio.Prenotazione;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import org.springframework.stereotype.Component;

/** Ricevuta della prenotazione in formato PDF, generata con OpenPDF. */
@Component
public class GeneratoreRicevuta {

  private static final Font TITOLO = FontFactory.getFont(FontFactory.HELVETICA_BOLD, 16, Color.BLACK);
  private static final Font SOTTOTITOLO =
      FontFactory.getFont(FontFactory.HELVETICA_BOLD, 11, Color.BLACK);
  private static final Font NORMALE = FontFactory.getFont(FontFactory.HELVETICA, 11, Color.BLACK);

  private final ProprietaApplicazione proprieta;

  public GeneratoreRicevuta(ProprietaApplicazione proprieta) {
    this.proprieta = proprieta;
  }

  /** Nome del file proposto in allegato. */
  public String nomeFile(Prenotazione prenotazione) {
    return "ricevuta-" + prenotazione.codicePrenotazione() + ".pdf";
  }

  /**
   * Genera la ricevuta in PDF.
   *
   * @param riga prenotazione con il campo
   * @return contenuto del file PDF
   */
  public byte[] genera(PrenotazioneConCampo riga) {
    Prenotazione p = riga.prenotazione();
    ByteArrayOutputStream uscita = new ByteArrayOutputStream();
    Document documento = new Document(PageSize.A4, 48, 48, 48, 48);
    try {
      PdfWriter.getInstance(documento, uscita);
      documento.addTitle("Ricevuta prenotazione " + p.codicePrenotazione());
      documento.addCreator("PrenotaCampo");
      documento.open();

      documento.add(new Paragraph(proprieta.circolo().nome(), TITOLO));
      if (proprieta.circolo().indirizzo() != null && !proprieta.circolo().indirizzo().isBlank()) {
        documento.add(new Paragraph(proprieta.circolo().indirizzo(), NORMALE));
      }
      documento.add(spazio());
      documento.add(new Paragraph("Ricevuta di prenotazione", SOTTOTITOLO));
      documento.add(spazio());

      PdfPTable tabella = new PdfPTable(2);
      tabella.setWidthPercentage(100);
      tabella.setWidths(new float[] {35, 65});
      voce(tabella, "Codice prenotazione", p.codicePrenotazione());
      voce(tabella, "Cliente", p.nomeCliente());
      voce(tabella, "Email", p.emailCliente());
      voce(tabella, "Cellulare", p.cellulareCliente());
      voce(tabella, "Campo", riga.campo().nome());
      voce(tabella, "Data", FormatoItaliano.dataLunga(p.data()));
      voce(tabella, "Turno (ora italiana)", FormatoItaliano.turno(p.oraInizio()));
      voce(tabella, "Prezzo", FormatoItaliano.euro(p.prezzoCentesimi()));
      documento.add(tabella);

      documento.add(spazio());
      documento.add(
          new Paragraph(
              "Il pagamento del turno si effettua in sede. Conserva il codice di prenotazione.",
              NORMALE));
      documento.close();
    } catch (DocumentException e) {
      throw new IllegalStateException("Generazione della ricevuta PDF non riuscita.", e);
    }
    return uscita.toByteArray();
  }

  private static Paragraph spazio() {
    Paragraph paragrafo = new Paragraph(" ", NORMALE);
    paragrafo.setSpacingAfter(6);
    return paragrafo;
  }

  private static void voce(PdfPTable tabella, String etichetta, String valore) {
    tabella.addCell(cella(etichetta, SOTTOTITOLO));
    tabella.addCell(cella(valore, NORMALE));
  }

  private static com.lowagie.text.pdf.PdfPCell cella(String testo, Font font) {
    com.lowagie.text.pdf.PdfPCell cella =
        new com.lowagie.text.pdf.PdfPCell(new Paragraph(testo, font));
    cella.setPadding(6);
    cella.setHorizontalAlignment(Element.ALIGN_LEFT);
    return cella;
  }
}
