"""Parti comuni ai client."""


class ErroreModello(Exception):
    """Errore della chiamata al modello, con un messaggio comprensibile per l'utente."""


def nessun_avanzamento(stato, dettaglio=""):
    return None


def testo_unico(blocchi):
    """I blocchi uniti in un solo testo: è il prompt identico a quello dei provider con i blocchi in cache."""
    return "".join(t for t, _ in blocchi)
