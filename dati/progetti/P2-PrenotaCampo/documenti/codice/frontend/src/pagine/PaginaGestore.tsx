import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ErroreApi, invia, leggi } from '../api/client';
import type { MotivoAnnullamento, PrenotazioneGestore, RispostaAnnullamento } from '../api/tipi';
import { Avviso } from '../componenti/Avviso';
import { TitoloPagina } from '../componenti/TitoloPagina';
import {
  aggiungiGiorni,
  dataBreve,
  descrizioneMotivo,
  descrizioneStato,
  euro,
  oggiItalia,
  turno,
} from '../utili/formato';

interface Filtri {
  dal: string;
  al: string;
  stato: '' | 'confermata' | 'annullata';
}

function filtriIniziali(): Filtri {
  const oggi = oggiItalia();
  return { dal: oggi, al: aggiungiGiorni(oggi, 7), stato: '' };
}

function queryFiltri(filtri: Filtri): string {
  const parametri = new URLSearchParams({ dal: filtri.dal, al: filtri.al });
  if (filtri.stato) {
    parametri.set('stato', filtri.stato);
  }
  return parametri.toString();
}

/** Elenco delle prenotazioni per il gestore, con esportazione in Excel e annullamento. */
export function PaginaGestore() {
  const [modulo, setModulo] = useState<Filtri>(filtriIniziali);
  const [filtri, setFiltri] = useState<Filtri>(filtriIniziali);
  const [righe, setRighe] = useState<PrenotazioneGestore[]>([]);
  const [inCaricamento, setInCaricamento] = useState(true);
  const [errore, setErrore] = useState<string | null>(null);
  const [conferma, setConferma] = useState<string | null>(null);
  const [daAnnullare, setDaAnnullare] = useState<PrenotazioneGestore | null>(null);
  const [motivo, setMotivo] = useState<MotivoAnnullamento | null>(null);
  const [inAnnullamento, setInAnnullamento] = useState(false);
  const pannello = useRef<HTMLHeadingElement>(null);

  const carica = useCallback(async (richiesti: Filtri) => {
    setInCaricamento(true);
    try {
      setRighe(
        await leggi<PrenotazioneGestore[]>(`/api/gestore/prenotazioni?${queryFiltri(richiesti)}`),
      );
      setErrore(null);
    } catch (e: unknown) {
      setErrore(
        e instanceof ErroreApi
          ? e.message
          : 'Non è stato possibile leggere l’elenco. Riprova.',
      );
      setRighe([]);
    } finally {
      setInCaricamento(false);
    }
  }, []);

  useEffect(() => {
    void carica(filtri);
  }, [carica, filtri]);

  useEffect(() => {
    if (daAnnullare) {
      pannello.current?.focus();
    }
  }, [daAnnullare]);

  function applica(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setConferma(null);
    setDaAnnullare(null);
    setFiltri(modulo);
  }

  function chiediAnnullamento(riga: PrenotazioneGestore) {
    setConferma(null);
    setErrore(null);
    setMotivo(riga.cliente_non_presentato_ammesso ? null : 'gestore');
    setDaAnnullare(riga);
  }

  async function annulla() {
    if (!daAnnullare || !motivo) {
      return;
    }
    setInAnnullamento(true);
    setErrore(null);
    try {
      const esito = await invia<RispostaAnnullamento>(
        `/api/gestore/prenotazioni/${daAnnullare.id}/annullamento`,
        { motivo },
      );
      setConferma(
        esito.penale_centesimi > 0
          ? `Prenotazione ${daAnnullare.codice_prenotazione} annullata (${descrizioneMotivo(
              esito.motivo_annullamento,
            ).toLowerCase()}) con penale di ${euro(esito.penale_centesimi)}.`
          : `Prenotazione ${daAnnullare.codice_prenotazione} annullata senza penale.`,
      );
      setDaAnnullare(null);
      await carica(filtri);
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

  return (
    <section>
      <TitoloPagina testo="Elenco delle prenotazioni" />

      <form className="filtri" onSubmit={applica}>
        <div className="campo-modulo">
          <label htmlFor="dal">Dal giorno</label>
          <input
            id="dal"
            name="dal"
            type="date"
            required
            value={modulo.dal}
            onChange={(evento) => setModulo({ ...modulo, dal: evento.target.value })}
          />
        </div>
        <div className="campo-modulo">
          <label htmlFor="al">Al giorno</label>
          <input
            id="al"
            name="al"
            type="date"
            required
            value={modulo.al}
            onChange={(evento) => setModulo({ ...modulo, al: evento.target.value })}
          />
        </div>
        <div className="campo-modulo">
          <label htmlFor="stato">Stato</label>
          <select
            id="stato"
            name="stato"
            value={modulo.stato}
            onChange={(evento) =>
              setModulo({ ...modulo, stato: evento.target.value as Filtri['stato'] })
            }
          >
            <option value="">Confermate e annullate</option>
            <option value="confermata">Solo confermate</option>
            <option value="annullata">Solo annullate</option>
          </select>
        </div>
        <div className="azioni">
          <button type="submit">Applica filtri</button>
          <a
            className="scarica"
            href={`/api/gestore/prenotazioni.xlsx?${queryFiltri(filtri)}`}
            download
          >
            Scarica in Excel
          </a>
        </div>
      </form>

      <p className="nota">
        L&apos;elenco può partire al massimo da sei mesi fa. Il file Excel contiene le stesse righe e
        le stesse colonne mostrate qui.
      </p>

      {conferma && <Avviso tipo="conferma">{conferma}</Avviso>}
      {errore && <Avviso tipo="errore">{errore}</Avviso>}

      {inCaricamento && <p role="status">Caricamento dell&apos;elenco…</p>}

      {!inCaricamento && righe.length === 0 && (
        <p role="status">Nessuna prenotazione nell&apos;intervallo scelto.</p>
      )}

      {!inCaricamento && righe.length > 0 && (
        <div
          className="tabella-scorrevole"
          tabIndex={0}
          role="region"
          aria-label="Elenco delle prenotazioni"
        >
          <table>
            <caption>
              Prenotazioni dal {dataBreve(filtri.dal)} al {dataBreve(filtri.al)}, in ordine di data e
              ora crescenti. Orari in ora italiana.
            </caption>
            <thead>
              <tr>
                <th scope="col">Data</th>
                <th scope="col">Ora</th>
                <th scope="col">Campo</th>
                <th scope="col">Codice</th>
                <th scope="col">Nome</th>
                <th scope="col">Email</th>
                <th scope="col">Cellulare</th>
                <th scope="col">Prezzo</th>
                <th scope="col">Penale</th>
                <th scope="col">Stato</th>
                <th scope="col">Motivo annullamento</th>
                <th scope="col">Azioni</th>
              </tr>
            </thead>
            <tbody>
              {righe.map((riga) => (
                <tr key={riga.id}>
                  <td>{dataBreve(riga.data)}</td>
                  <td>{turno(riga.ora_inizio)}</td>
                  <td>{riga.campo_nome}</td>
                  <td>{riga.codice_prenotazione}</td>
                  <td>{riga.nome_cliente}</td>
                  <td>{riga.email_cliente}</td>
                  <td>{riga.cellulare_cliente}</td>
                  <td>{euro(riga.prezzo_centesimi)}</td>
                  <td>{riga.penale_centesimi > 0 ? euro(riga.penale_centesimi) : '—'}</td>
                  <td>{descrizioneStato(riga.stato)}</td>
                  <td>{descrizioneMotivo(riga.motivo_annullamento) || '—'}</td>
                  <td>
                    {riga.annullabile ? (
                      <button type="button" onClick={() => chiediAnnullamento(riga)}>
                        Annulla
                        <span className="solo-lettori">
                          {' '}
                          la prenotazione {riga.codice_prenotazione}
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

      {daAnnullare && (
        <div className="conferma">
          <h2 id="titolo-annullamento" tabIndex={-1} ref={pannello}>
            Annulla la prenotazione {daAnnullare.codice_prenotazione}
          </h2>
          <p>
            {daAnnullare.nome_cliente}, {daAnnullare.campo_nome}, {dataBreve(daAnnullare.data)},
            turno {turno(daAnnullare.ora_inizio)}, prezzo {euro(daAnnullare.prezzo_centesimi)}.
          </p>
          <fieldset>
            <legend>Motivo dell&apos;annullamento</legend>
            <div className="scelta">
              <input
                id="motivo-non-presentato"
                type="radio"
                name="motivo"
                value="cliente_non_presentato"
                checked={motivo === 'cliente_non_presentato'}
                disabled={!daAnnullare.cliente_non_presentato_ammesso}
                aria-describedby="aiuto-non-presentato"
                onChange={() => setMotivo('cliente_non_presentato')}
              />
              <label htmlFor="motivo-non-presentato">
                Cliente non presentato (penale di{' '}
                {euro(Math.round(daAnnullare.prezzo_centesimi / 2))})
              </label>
            </div>
            <p id="aiuto-non-presentato" className="aiuto-campo">
              {daAnnullare.cliente_non_presentato_ammesso
                ? 'La penale è il 50% del prezzo e si paga in sede.'
                : 'Selezionabile solo dall’inizio del turno in poi.'}
            </p>
            <div className="scelta">
              <input
                id="motivo-gestore"
                type="radio"
                name="motivo"
                value="gestore"
                checked={motivo === 'gestore'}
                onChange={() => setMotivo('gestore')}
              />
              <label htmlFor="motivo-gestore">Annullata dal gestore (nessuna penale)</label>
            </div>
          </fieldset>
          <div className="azioni">
            <button type="button" disabled={inAnnullamento || !motivo} onClick={() => void annulla()}>
              Conferma l&apos;annullamento
            </button>
            <button type="button" disabled={inAnnullamento} onClick={() => setDaAnnullare(null)}>
              Chiudi senza annullare
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
