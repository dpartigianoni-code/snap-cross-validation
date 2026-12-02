-- Schema di PrenotaCampo.
-- Importi in centesimi (interi); date come AAAA-MM-GG e ore come intero 8-21, in ora italiana;
-- istanti (colonne *_il) come data e ora ISO 8601 con fuso.

CREATE TABLE campo (
  id   INTEGER PRIMARY KEY,
  nome TEXT NOT NULL UNIQUE,
  tipo TEXT NOT NULL CHECK (tipo IN ('tennis', 'padel'))
);

CREATE TABLE prenotazione (
  id                  INTEGER PRIMARY KEY AUTOINCREMENT,
  campo_id            INTEGER NOT NULL REFERENCES campo (id),
  data                TEXT    NOT NULL,
  ora_inizio          INTEGER NOT NULL CHECK (ora_inizio BETWEEN 8 AND 21),
  utente_id           TEXT    NOT NULL,
  nome_cliente        TEXT    NOT NULL,
  email_cliente       TEXT    NOT NULL,
  cellulare_cliente   TEXT    NOT NULL,
  prezzo_centesimi    INTEGER NOT NULL CHECK (prezzo_centesimi >= 0),
  penale_centesimi    INTEGER NOT NULL DEFAULT 0 CHECK (penale_centesimi >= 0),
  penale_saldata      INTEGER NOT NULL DEFAULT 0 CHECK (penale_saldata IN (0, 1)),
  codice_prenotazione TEXT    NOT NULL UNIQUE,
  stato               TEXT    NOT NULL CHECK (stato IN ('confermata', 'annullata')),
  motivo_annullamento TEXT    CHECK (motivo_annullamento IN ('cliente', 'cliente_non_presentato', 'gestore')),
  annullata_il        TEXT,
  consenso_privacy_il TEXT    NOT NULL,
  promemoria_inviato  INTEGER NOT NULL DEFAULT 0 CHECK (promemoria_inviato IN (0, 1)),
  creata_il           TEXT    NOT NULL,
  CHECK (
    (stato = 'confermata' AND motivo_annullamento IS NULL AND annullata_il IS NULL)
    OR (stato = 'annullata' AND motivo_annullamento IS NOT NULL AND annullata_il IS NOT NULL)
  )
);

-- Un solo turno confermato per campo, data e ora: impedisce la doppia prenotazione.
CREATE UNIQUE INDEX ux_prenotazione_turno_confermato
  ON prenotazione (campo_id, data, ora_inizio)
  WHERE stato = 'confermata';

-- Indici per il calendario, per l'elenco del gestore e per i promemoria.
CREATE INDEX ix_prenotazione_data_ora ON prenotazione (data, ora_inizio);
CREATE INDEX ix_prenotazione_stato_data ON prenotazione (stato, data);
CREATE INDEX ix_prenotazione_utente_data ON prenotazione (utente_id, data);
