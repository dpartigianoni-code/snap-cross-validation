package it.circolo.prenotacampo.documenti;

import it.circolo.prenotacampo.web.PrenotazioneGestore;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.time.LocalDate;
import java.util.List;
import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellStyle;
import org.apache.poi.ss.usermodel.Font;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.util.CellRangeAddress;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.stereotype.Component;

/**
 * Esportazione in Excel (.xlsx) dell'elenco del gestore, con le stesse colonne e lo stesso ordine
 * mostrati a schermo.
 */
@Component
public class GeneratoreElencoExcel {

  private static final String[] INTESTAZIONI = {
    "Data",
    "Ora",
    "Campo",
    "Codice",
    "Nome",
    "Email",
    "Cellulare",
    "Prezzo (EUR)",
    "Penale (EUR)",
    "Stato",
    "Motivo annullamento"
  };

  private static final int[] LARGHEZZE = {
    2800, 2200, 2800, 3400, 6000, 8000, 4000, 3000, 3000, 3000, 6000
  };

  /** Nome del file proposto per il download. */
  public String nomeFile(LocalDate dal, LocalDate al) {
    return "prenotazioni-" + dal + "_" + al + ".xlsx";
  }

  /**
   * Genera il foglio di calcolo.
   *
   * @param righe righe dell'elenco, nello stesso ordine della pagina
   * @param dal primo giorno dell'intervallo
   * @param al ultimo giorno dell'intervallo
   * @return contenuto del file .xlsx
   */
  public byte[] genera(List<PrenotazioneGestore> righe, LocalDate dal, LocalDate al) {
    try (Workbook cartella = new XSSFWorkbook();
        ByteArrayOutputStream uscita = new ByteArrayOutputStream()) {
      Sheet foglio = cartella.createSheet("Prenotazioni");

      CellStyle stileIntestazione = cartella.createCellStyle();
      Font grassetto = cartella.createFont();
      grassetto.setBold(true);
      stileIntestazione.setFont(grassetto);

      CellStyle stileImporto = cartella.createCellStyle();
      stileImporto.setDataFormat(cartella.createDataFormat().getFormat("#,##0.00"));

      Row titolo = foglio.createRow(0);
      Cell cellaTitolo = titolo.createCell(0);
      cellaTitolo.setCellValue(
          "Prenotazioni dal "
              + FormatoItaliano.data(dal)
              + " al "
              + FormatoItaliano.data(al)
              + " (orari in ora italiana)");
      cellaTitolo.setCellStyle(stileIntestazione);
      foglio.addMergedRegion(new CellRangeAddress(0, 0, 0, INTESTAZIONI.length - 1));

      Row intestazione = foglio.createRow(1);
      for (int colonna = 0; colonna < INTESTAZIONI.length; colonna++) {
        Cell cella = intestazione.createCell(colonna);
        cella.setCellValue(INTESTAZIONI[colonna]);
        cella.setCellStyle(stileIntestazione);
        foglio.setColumnWidth(colonna, LARGHEZZE[colonna]);
      }
      foglio.createFreezePane(0, 2);

      int numeroRiga = 2;
      for (PrenotazioneGestore riga : righe) {
        Row corpo = foglio.createRow(numeroRiga++);
        corpo.createCell(0).setCellValue(FormatoItaliano.data(riga.data()));
        corpo.createCell(1).setCellValue(FormatoItaliano.turno(riga.oraInizio()));
        corpo.createCell(2).setCellValue(riga.campoNome());
        corpo.createCell(3).setCellValue(riga.codicePrenotazione());
        corpo.createCell(4).setCellValue(riga.nomeCliente());
        corpo.createCell(5).setCellValue(riga.emailCliente());
        corpo.createCell(6).setCellValue(riga.cellulareCliente());
        Cell prezzo = corpo.createCell(7);
        prezzo.setCellValue(riga.prezzoCentesimi() / 100.0);
        prezzo.setCellStyle(stileImporto);
        Cell penale = corpo.createCell(8);
        penale.setCellValue(riga.penaleCentesimi() / 100.0);
        penale.setCellStyle(stileImporto);
        corpo.createCell(9).setCellValue(riga.stato().name());
        corpo
            .createCell(10)
            .setCellValue(
                riga.motivoAnnullamento() == null ? "" : riga.motivoAnnullamento().descrizione());
      }

      cartella.write(uscita);
      return uscita.toByteArray();
    } catch (IOException e) {
      throw new IllegalStateException("Generazione del file Excel non riuscita.", e);
    }
  }
}
