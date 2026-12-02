package it.circolo.prenotacampo.email;

import it.circolo.prenotacampo.configurazione.ProprietaApplicazione;
import jakarta.mail.internet.MimeMessage;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.mail.javamail.JavaMailSenderImpl;
import org.springframework.mail.javamail.MimeMessageHelper;
import org.springframework.stereotype.Component;

/**
 * Invio dei messaggi: usa il server SMTP se configurato nell'ambiente, altrimenti salva i messaggi
 * come file nella cartella locale indicata nella configurazione.
 */
@Component
public class MittenteEmail {

  private static final Logger log = LoggerFactory.getLogger(MittenteEmail.class);
  private static final DateTimeFormatter NOME_FILE =
      DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss");

  private final ObjectProvider<JavaMailSender> serverSmtp;
  private final ProprietaApplicazione proprieta;
  private final JavaMailSenderImpl compositore = new JavaMailSenderImpl();
  private final SecureRandom casuale = new SecureRandom();

  public MittenteEmail(ObjectProvider<JavaMailSender> serverSmtp, ProprietaApplicazione proprieta) {
    this.serverSmtp = serverSmtp;
    this.proprieta = proprieta;
  }

  /**
   * Invia il messaggio con un solo tentativo.
   *
   * @param messaggio messaggio da inviare
   * @throws Exception se l'invio o il salvataggio non riescono
   */
  public void invia(MessaggioEmail messaggio) throws Exception {
    JavaMailSender server = serverSmtp.getIfAvailable();
    MimeMessage mime = componi(server, messaggio);
    if (server != null) {
      server.send(mime);
      log.info(
          "Email \"{}\" inviata a {} tramite SMTP.", messaggio.oggetto(), messaggio.destinatario());
      return;
    }
    Path file = salva(mime);
    log.info(
        "Email \"{}\" per {} salvata in {} (nessun server SMTP configurato).",
        messaggio.oggetto(),
        messaggio.destinatario(),
        file.toAbsolutePath());
  }

  private MimeMessage componi(JavaMailSender server, MessaggioEmail messaggio) throws Exception {
    MimeMessage mime =
        server != null ? server.createMimeMessage() : compositore.createMimeMessage();
    MimeMessageHelper aiuto = new MimeMessageHelper(mime, true, "UTF-8");
    aiuto.setFrom(proprieta.email().mittente());
    aiuto.setTo(messaggio.destinatario());
    aiuto.setSubject(messaggio.oggetto());
    aiuto.setText(messaggio.testo(), false);
    for (Allegato allegato : messaggio.allegati()) {
      aiuto.addAttachment(
          allegato.nome(), new ByteArrayResource(allegato.contenuto()), allegato.tipoContenuto());
    }
    return mime;
  }

  private Path salva(MimeMessage mime) throws IOException, jakarta.mail.MessagingException {
    Path cartella = Path.of(proprieta.email().cartella());
    Files.createDirectories(cartella);
    String nome =
        NOME_FILE.format(
                Instant.now()
                    .truncatedTo(ChronoUnit.SECONDS)
                    .atZone(it.circolo.prenotacampo.dominio.OrarioItalia.ZONA))
            + "-"
            + Long.toHexString(casuale.nextLong() >>> 32)
            + ".eml";
    Path file = cartella.resolve(nome);
    try (OutputStream uscita = Files.newOutputStream(file)) {
      mime.writeTo(uscita);
    }
    return file;
  }
}
