"""SNAP cross-validation: conteggio per fase con più modelli LLM. Moduli dell'applicazione."""
import os

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FASI = ["Proposal", "Requirements", "Design", "Construction"]

# documenti usati da ogni fase (cumulativi)
DOCUMENTI_FASE = {
    "Proposal": ["proposta"],
    "Requirements": ["proposta", "requisiti"],
    "Design": ["proposta", "requisiti", "design"],
    "Construction": ["proposta", "requisiti", "design", "codice"],
}

NOMI_DOCUMENTI = {
    "proposta": "Proposta",
    "requisiti": "Requisiti",
    "design": "Design",
    "codice": "Codice",
}

# il documento che ogni fase aggiunge a quelli delle fasi precedenti
DOCUMENTO_DELLA_FASE = {"Proposal": "proposta", "Requirements": "requisiti", "Design": "design",
                        "Construction": "codice"}
