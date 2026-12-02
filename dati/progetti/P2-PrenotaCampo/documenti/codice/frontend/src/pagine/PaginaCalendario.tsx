import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ErroreApi, leggi } from '../api/client';
import type { Campo, TurnoCalendario } from '../api/tipi';
import { Aiuto } from '../componenti/Aiuto';
import { Avviso } from '../componenti/Avviso';
import { TitoloPagina } from '../componenti/TitoloPagina';
import { usaIdentita } from '../contesto/ContestoIdentita';
import {
  aggiungiGiorni,
  dataLunga,
  euro,
  giornoMese,
  giornoSettimana,
  ora,
  turno,
} from '../utili/formato';

/** Giorni mostrati dal calendario. */
const GIORNI = 7;

/** Giorni, oltre a oggi, entro cui si può prenotare. */
const GIORNI_PRENOTABILI = 14;

/** Tariffe orarie fisse, in centesimi. */
const TARIFFA_TENNIS = 1200;
const TARIFFA_PADEL = 1600;

const ORE = Array.from({ length: 14 }, (_, indice) => indice + 8);

/** Calendario settimanale per campo, con i prezzi dei turni liberi. */
export function PaginaCalendario() {
  const { stato } = usaIdentita();
  const ruolo = stato.fase === 'autenticato' ? stato.utente.ruolo : null;

  const [campi, setCampi] = useState<Campo[]>([]);
  const [campoId, setCampoId] = useState<number | null>(null);
  const [oggi, setOggi] = useState<string | null>(null);
  const [dal, setDal] = useState<string | null>(null);
  const [caricato, setCaricato] = useState<string | null>(null);
  const [turni, setTurni] = useState<TurnoCalendario[]>([]);
  const [errore, setErrore] = useState<string | null>(null);
  const [inCaricamento, setInCaricamento] = useState(true);

  useEffect(() => {
    let annullato = false;
    leggi<Campo[]>('/api/campi')
      .then((elenco) => {
        if (annullato) {
          return;
        }
        setCampi(elenco);
        setCampoId(elenco.length > 0 ? elenco[0].id : null);
      })
      .catch((e: unknown) => {
        if (!annullato) {
          setErrore(messaggio(e));
          setInCaricamento(false);
        }
      });
    return () => {
      annullato = true;
    };
  }, []);

  const carica = useCallback(async (campo: number, giorno: string | null) => {
    setInCaricamento(true);
    setErrore(null);
    try {
      const percorso =
        giorno === null
          ? `/api/calendario?campo_id=${campo}`
          : `/api/calendario?campo_id=${campo}&dal=${giorno}`;
      const elenco = await leggi<TurnoCalendario[]>(percorso);
      setTurni(elenco);
      if (elenco.length > 0) {
        const primo = elenco[0].data;
        setDal(primo);
        setCaricato(`${campo}#${primo}`);
        if (giorno === null) {
          setOggi(primo);
        }
      }
    } catch (e: unknown) {
      setErrore(messaggio(e));
      setTurni([]);
    } finally {
      setInCaricamento(false);
    }
  }, []);

  useEffect(() => {
    if (campoId === null) {
      return;
    }
    if (dal !== null && `${campoId}#${dal}` === caricato) {
      return;
    }
    void carica(campoId, dal);
  }, [campoId, dal, caricato, carica]);

  const campoScelto = campi.find((campo) => campo.id === campoId) ?? null;

  const giorni = useMemo(() => {
    const unici: string[] = [];
    for (const voce of turni) {
      if (!unici.includes(voce.data)) {
        unici.push(voce.data);
      }
    }
    return unici.slice(0, GIORNI);
  }, [turni]);

  const indice = useMemo(() => {
    const mappa = new Map<string, TurnoCalendario>();
    for (const voce of turni) {
      mappa.set(`${voce.data}#${voce.ora_inizio}`, voce);
    }
    return mappa;
  }, [turni]);

  const ultimoGiorno = oggi === null ? null : aggiungiGiorni(oggi, GIORNI_PRENOTABILI - GIORNI + 1);

  function spostaSettimana(passo: number) {
    if (dal === null || oggi === null || ultimoGiorno === null) {
      return;
    }
    let nuovo = aggiungiGiorni(dal, passo);
    if (nuovo < oggi) {
      nuovo = oggi;
    }
    if (nuovo > ultimoGiorno) {
      nuovo = ultimoGiorno;
    }
    setDal(nuovo);
  }

  return (
    <section>
      <TitoloPagina testo="Calendario dei campi" />

      <div className="filtri">
        <div className="campo-modulo">
          <label htmlFor="campo">Campo</label>
          <select
            id="campo"
            name="campo"
            value={campoId ?? ''}
            onChange={(evento) => setCampoId(Number(evento.target.value))}
          >
            {campi.map((campo) => (
              <option key={campo.id} value={campo.id}>
                {campo.nome}
              </option>
            ))}
          </select>
        </div>
        <div className="navigazione-settimana">
          <button
            type="button"
            onClick={() => spostaSettimana(-GIORNI)}
            disabled={dal === null || oggi === null || dal <= oggi}
          >
            Settimana precedente
          </button>
          <button
            type="button"
            onClick={() => spostaSettimana(GIORNI)}
            disabled={dal === null || ultimoGiorno === null || dal >= ultimoGiorno}
          >
            Settimana successiva
          </button>
        </div>
      </div>

      <p className="periodo" role="status">
        {giorni.length > 0
          ? `Turni da ${dataLunga(giorni[0])} a ${dataLunga(giorni[giorni.length - 1])}, in ora italiana.`
          : 'Nessun turno da mostrare.'}
      </p>

      <p className="legenda">
        Tariffe orarie: tennis {euro(TARIFFA_TENNIS)}, padel {euro(TARIFFA_PADEL)}.
        <Aiuto etichetta="Come si calcolano i prezzi">
          Il prezzo del turno dipende dal tipo di campo: {euro(TARIFFA_TENNIS)} l&apos;ora per il
          tennis e {euro(TARIFFA_PADEL)} l&apos;ora per il padel. Ai turni che iniziano alle 18:00 o
          dopo si applica una maggiorazione serale del 20%. Non sono previste altre maggiorazioni.
          Il pagamento si effettua in sede.
        </Aiuto>
      </p>

      {errore && <Avviso tipo="errore">{errore}</Avviso>}

      {inCaricamento && <p role="status">Caricamento del calendario…</p>}

      {!inCaricamento && giorni.length > 0 && (
        <div
          className="tabella-scorrevole"
          tabIndex={0}
          role="region"
          aria-label="Calendario settimanale"
        >
          <table className="calendario">
            <caption>
              Turni di {campoScelto ? campoScelto.nome : 'campo'} da {dataLunga(giorni[0])} a{' '}
              {dataLunga(giorni[giorni.length - 1])}. I turni liberi mostrano il prezzo.
            </caption>
            <thead>
              <tr>
                <th scope="col">Turno</th>
                {giorni.map((giorno) => (
                  <th key={giorno} scope="col">
                    <span className="giorno-settimana">{giornoSettimana(giorno)}</span>{' '}
                    <span className="giorno-data">{giornoMese(giorno)}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ORE.map((oraInizio) => (
                <tr key={oraInizio}>
                  <th scope="row">{turno(oraInizio)}</th>
                  {giorni.map((giorno) => {
                    const voce = indice.get(`${giorno}#${oraInizio}`);
                    if (!voce) {
                      return <td key={giorno} />;
                    }
                    if (voce.stato === 'occupato') {
                      return (
                        <td key={giorno} className="turno-occupato">
                          Occupato
                        </td>
                      );
                    }
                    if (voce.stato === 'passato') {
                      return (
                        <td key={giorno} className="turno-passato">
                          Passato
                        </td>
                      );
                    }
                    if (ruolo !== 'cliente' || campoId === null) {
                      return (
                        <td key={giorno} className="turno-libero">
                          {euro(voce.prezzo_centesimi)}
                        </td>
                      );
                    }
                    return (
                      <td key={giorno} className="turno-libero">
                        <Link
                          className="pulsante-turno"
                          to={`/prenota?campo_id=${campoId}&data=${voce.data}&ora=${voce.ora_inizio}`}
                          aria-label={`Prenota ${campoScelto ? campoScelto.nome : ''} ${dataLunga(
                            voce.data,
                          )} alle ${ora(voce.ora_inizio)} al prezzo di ${euro(
                            voce.prezzo_centesimi,
                          )}`}
                        >
                          {euro(voce.prezzo_centesimi)}
                        </Link>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function messaggio(e: unknown): string {
  if (e instanceof ErroreApi) {
    return e.message;
  }
  return 'Non è stato possibile contattare il servizio. Riprova.';
}
