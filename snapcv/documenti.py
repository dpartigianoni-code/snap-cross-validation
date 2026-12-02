"""Lettura dei documenti caricati e raccolta dei file di codice."""
import io
import os
import re
import zipfile
from xml.etree import ElementTree

ESTENSIONI_DOCUMENTO = {".md", ".markdown", ".txt", ".text", ".html", ".htm", ".docx", ".pdf", ".rst", ".adoc"}

ESTENSIONI_CODICE = {
    ".java", ".kt", ".scala", ".py", ".js", ".jsx", ".ts", ".tsx", ".cs", ".vb",
    ".c", ".h", ".cpp", ".hpp", ".go", ".rb", ".php", ".swift", ".rs", ".cbl", ".cob",
    ".sql", ".html", ".htm", ".css", ".scss", ".vue", ".xml", ".json", ".yaml", ".yml",
    ".properties", ".toml", ".ini", ".cfg", ".gradle", ".sh", ".bat", ".ps1",
}
CARTELLE_ESCLUSE = {
    ".git", ".svn", ".idea", ".vscode", "node_modules", "target", "build", "dist", "out",
    "bin", "obj", "__pycache__", ".venv", "venv", ".gradle", ".mvn", "coverage",
}
CARTELLE_TEST = {"test", "tests", "__tests__", "spec", "specs"}
FILE_TEST = re.compile(r"(^test_.*\.py$|_test\.py$|Tests?\.(java|kt|cs)$|\.(test|spec)\.(js|jsx|ts|tsx)$)")
FILE_ESCLUSI = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock"}
MAX_BYTE_FILE = 300_000


class ErroreDocumento(Exception):
    pass


def _decodifica(dati):
    for codifica in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return dati.decode(codifica)
        except UnicodeDecodeError:
            continue
    return dati.decode("utf-8", errors="replace")


def _testo_docx(dati):
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        with zipfile.ZipFile(io.BytesIO(dati)) as z:
            xml = z.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise ErroreDocumento("il file .docx non è leggibile")
    radice = ElementTree.fromstring(xml)
    paragrafi = []
    for p in radice.iter(ns + "p"):
        pezzi = []
        for nodo in p.iter():
            if nodo.tag == ns + "t" and nodo.text:
                pezzi.append(nodo.text)
            elif nodo.tag == ns + "tab":
                pezzi.append("\t")
            elif nodo.tag in (ns + "br", ns + "cr"):
                pezzi.append("\n")
        stile = p.find(f"{ns}pPr/{ns}pStyle")
        testo = "".join(pezzi)
        if stile is not None and testo:
            valore = stile.get(ns + "val", "")
            livello = re.search(r"(\d)$", valore)
            if valore.lower().startswith(("heading", "titolo")) and livello:
                testo = "#" * int(livello.group(1)) + " " + testo
        paragrafi.append(testo)
    return "\n".join(paragrafi)


def _testo_pdf(dati):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ErroreDocumento("per leggere i PDF serve il pacchetto pypdf (pip install pypdf)")
    try:
        lettore = PdfReader(io.BytesIO(dati))
        return "\n\n".join((pagina.extract_text() or "") for pagina in lettore.pages)
    except Exception as e:  # PDF danneggiati o cifrati
        raise ErroreDocumento(f"il PDF non è leggibile ({e})")


def estrai_testo(nome_file, dati):
    """Testo di un documento caricato (.md, .txt, .html, .docx, .pdf)."""
    estensione = os.path.splitext(nome_file)[1].lower()
    if estensione not in ESTENSIONI_DOCUMENTO:
        raise ErroreDocumento(f"formato {estensione or 'senza estensione'} non supportato: usa .md, .txt, .docx o .pdf")
    if estensione == ".docx":
        testo = _testo_docx(dati)
    elif estensione == ".pdf":
        testo = _testo_pdf(dati)
    else:
        testo = _decodifica(dati)
    testo = testo.replace("\r\n", "\n").strip()
    if not testo:
        raise ErroreDocumento("il documento non contiene testo leggibile")
    return testo


def codice_ammesso(relativo, includi_test=True):
    """True se il file (percorso relativo con /) va tenuto tra il codice."""
    parti = [p for p in relativo.replace("\\", "/").split("/") if p]
    if not parti or any(p == ".." for p in parti):
        return False
    nome = parti[-1]
    if any(p in CARTELLE_ESCLUSE for p in parti[:-1]):
        return False
    if os.path.splitext(nome)[1].lower() not in ESTENSIONI_CODICE or nome in FILE_ESCLUSI:
        return False
    if not includi_test and (any(p.lower() in CARTELLE_TEST for p in parti[:-1]) or FILE_TEST.search(nome)):
        return False
    return True


def percorso_sicuro(radice, relativo):
    """Percorso dentro radice, senza uscire dalla cartella."""
    parti = [p for p in relativo.replace("\\", "/").split("/") if p not in ("", ".")]
    if any(p == ".." for p in parti) or not parti:
        raise ErroreDocumento(f"percorso non valido: {relativo}")
    finale = os.path.abspath(os.path.join(radice, *parti))
    if not finale.startswith(os.path.abspath(radice) + os.sep):
        raise ErroreDocumento(f"percorso non valido: {relativo}")
    return finale


def togli_radice_comune(percorsi):
    """Se tutti i file stanno in un'unica cartella principale, la toglie (es. 'code/app.py' → 'app.py')."""
    divisi = [p.replace("\\", "/").split("/") for p in percorsi]
    if divisi and all(len(d) > 1 for d in divisi) and len({d[0] for d in divisi}) == 1:
        return ["/".join(d[1:]) for d in divisi]
    return [p.replace("\\", "/") for p in percorsi]


def file_da_zip(dati):
    """Coppie (percorso relativo, contenuto) dei file di codice in uno zip."""
    try:
        z = zipfile.ZipFile(io.BytesIO(dati))
    except zipfile.BadZipFile:
        raise ErroreDocumento("il file .zip non è leggibile")
    voci = [i for i in z.infolist() if not i.is_dir()]
    nomi = togli_radice_comune([i.filename for i in voci])
    for info, nome in zip(voci, nomi):
        if codice_ammesso(nome) and info.file_size <= MAX_BYTE_FILE:
            yield nome, z.read(info)


def elenco_codice(radice, includi_test=False):
    """Elenco dei file che entrano nel prompt e di quelli esclusi."""
    inclusi, esclusi = [], []
    if not os.path.isdir(radice):
        return inclusi, esclusi
    for cartella, sottocartelle, file in os.walk(radice):
        sottocartelle.sort()
        for nome in sorted(file):
            percorso = os.path.join(cartella, nome)
            relativo = os.path.relpath(percorso, radice).replace(os.sep, "/")
            if not codice_ammesso(relativo, includi_test=True):
                continue
            if not includi_test and not codice_ammesso(relativo, includi_test=False):
                esclusi.append(relativo + " (test)")
            elif os.path.getsize(percorso) > MAX_BYTE_FILE:
                esclusi.append(relativo + " (troppo grande)")
            else:
                inclusi.append(relativo)
    return inclusi, esclusi


def raccogli_codice(radice, includi_test=False):
    """Testo del blocco <codice>: ogni file in <file path="...">."""
    inclusi, esclusi = elenco_codice(radice, includi_test)
    blocchi = []
    for relativo in inclusi:
        with open(os.path.join(radice, *relativo.split("/")), "rb") as f:
            contenuto = _decodifica(f.read()).replace("\r\n", "\n").strip()
        blocchi.append(f'<file path="{relativo}">\n{contenuto}\n</file>')
    return "\n".join(blocchi), inclusi, esclusi
