import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ErroreApi, invia, leggi } from '../api/client';
import type { MiaPrenotazione, RispostaAnnullamento } from '../api/tipi';
import { Aiuto } from '../componenti/Aiuto';
import { Avviso } from '../componenti/Avviso';
import { TitoloPagina } from '../componenti/TitoloPagina';
import { dataBreve, descrizioneStato, euro, turno } from '../utili/formato';

/** Elenco delle prenotazioni del cliente e annullamento. */
export function PaginaMiePrenotazioni() {
  const posizione = useLocation();
  const messaggioIniziale =
    posizione.state && typeof posizione.state === 'object' && 'messaggio' in posizione.state
      ? String((posizione.state as { messaggio: unknown }).messaggio)
      : null;

  const [prenotazioni, setPrenotazioni] = useState<MiaPrenotazione[]>([]);
  const [inCaricamento, setInCaricamento] = useState(true);
  const [errore, setErrore] = useState<string | null>(null);
  const [conferma, setConferma] = useState<string | null>(messaggioIniziale);
  const [daConfermare, setDaConfermare] = useState<MiaPrenotazione | null>(null);
  const [inAnnullamento, setInAnnullamento] = useState(false);
  const pannello = useRef<HTMLHeadingElement>(null);

  const carica = useCallback(async () => {
    setInCaricamento(true);
    try {
      setPrenotazioni(await leggi<MiaPrenotazione[]>('/api/mie-prenotazioni'));
      setErrore(null);
    } catch (e: unknown) {
      setErrore(
        e instanceof ErroreApi
          ? e.message
          : 'Non è stato possibile leggere le tue prenotazioni. Riprova.',
      );
    } finally {
      setInCaricamento(false);
    }
  }, []);

  useEffect(() => {
    void carica();
  }, [carica]);

  useEffect(() => {
    if (daConfermare) {
      pannello.current?.focus();
    }
  }, [daConfermare]);

  async function annulla(prenotazione: MiaPrenotazione) {
    setInAnnullamento(true);
    setErrore(null);
    try {
      const esito = await invia<RispostaAnnullamento>(
        `/api/mie-prenotazioni/${prenotazione.id}/annullamento`,
      );
      setConferma(
        esito.penale_centesimi > 0
          ? `Prenotazione ${prenotazione.codice_prenotazione} annullata. Penale di ${euro(
              esito.penale_centesimi,
            )} da pagare in sede.`
          : `Prenotazione ${prenotazione.codice_prenotazione} annullata senza penale.`,
      );
      setDaConfermare(null);
      await carica();
    } catch (e: unknown) {
      setErrore(
        e instanceof ErroreApi
          ? e.message
          : 'Non è stato possibile annullare la prenotazione. Riprova.',
      );
    } finally {
      setInAnnullamento(false);
    }
  }

  function chiediAnnullamento(prenotazione: MiaPrenotazione) {
    setConferma(null);
    if ((prenotazione.penale_prevista_centesimi ?? 0) > 0) {
      setDaConfermare(prenotazione);
      return;
    }
    void annulla(prenotazione);
  }

  return (
    <section>
      <TitoloPagina testo="Le mie prenotazioni" />

      {conferma && <Avviso tipo="conferma">{conferma}</Avviso>}
      {errore && <Avviso tipo="errore">{errore}</Avviso>}

      {inCaricamento && <p role="status">Caricamento delle prenotazioni…</p>}

      {!inCaricamento && prenotazioni.length === 0 && (
        <p>
          Non hai prenotazioni da oggi in poi. <Link to="/">Vai al calendario</Link> per prenotare un
          turno.
        </p>
      )}

      {!inCaricamento && prenotazioni.length > 0 && (
        <div
          className="tabella-scorrevole"
          tabIndex={0}
          role="region"
          aria-label="Elenco delle mie prenotazioni"
        >
          <table>
            <caption>
              Prenotazioni dal giorno corrente in poi, in ordine di data e ora crescenti. Orari in
              ora italiana.
            </caption>
            <thead>
              <tr>
                <th scope="col">Data</th>
                <th scope="col">Ora</th>
                <th scope="col">Campo</th>
                <th scope="col">Codice</th>
                <th scope="col">Prezzo</th>
                <th scope="col">Penale</th>
                <th scope="col">Stato</th>
                <th scope="col">Azioni</th>
              </tr>
            </thead>
            <tbody>
              {prenotazioni.map((prenotazione) => (
                <tr key={prenotazione.id}>
                  <td>{dataBreve(prenotazione.data)}</td>
                  <td>{turno(prenotazione.ora_inizio)}</td>
                  <td>{prenotazione.campo_nome}</td>
                  <td>{prenotazione.codice_prenotazione}</td>
                  <td>{euro(prenotazione.prezzo_centesimi)}</td>
                  <td>
                    {prenotazione.penale_centesimi > 0
                      ? euro(prenotazione.penale_centesimi)
                      : '—'}
                  </td>
                  <td>{descrizioneStato(prenotazione.stato)}</td>
                  <td>
                    {prenotazione.annullabile ? (
                      <button
                        type="button"
                        disabled={inAnnullamento}
                        onClick={() => chiediAnnullamento(prenotazione)}
                      >
                        Annulla
                        <span className="solo-lettori">
                          {' '}
                          la prenotazione {prenotazione.codice_prenotazione}
                        </span>
                      </button>
                    ) : (
                      '—'
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {daConfermare && (
        <div className="conferma" role="group" aria-labelledby="titolo-conferma">
          <h2 id="titolo-conferma" tabIndex={-1} ref={pannello}>
            Confermi l&apos;annullamento?
          </h2>
          <p>
            Annullando la prenotazione {daConfermare.codice_prenotazione} del{' '}
            {dataBreve(daConfermare.data)} alle {turno(daConfermare.ora_inizio)} è prevista una
            penale di {euro(daConfermare.penale_prevista_centesimi ?? 0)}.
            <Aiuto etichetta="Come funziona la penale">
              La penale si paga in sede. Finché la penale non è saldata non è possibile effettuare
              altre prenotazioni.
            </Aiuto>
          </p>
          <div className="azioni">
            <button
              type="button"
              disabled={inAnnullamento}
              onClick={() => void annulla(daConfermare)}
            >
              Annulla la prenotazione e accetta la penale
            </button>
            <button type="button" disabled={inAnnullamento} onClick={() => setDaConfermare(null)}>
              Mantieni la prenotazione
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
