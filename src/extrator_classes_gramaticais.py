"""Extrator de termos e classes gramaticais em arquivos PDF (português do Brasil).

Dois modos de uso:
    classes  PDF -> texto -> spaCy (POS tagging) -> termos das classes pedidas
             (substantivos, verbos, adjetivos...) -> tabela -> CSV / XLSX
    termos   PDF -> texto -> contagem de um ou mais termos informados -> CSV / XLSX

Páginas sem texto selecionável (PDF escaneado) passam por OCR (Tesseract).

O módulo não depende do Google Colab: o mesmo código roda no notebook e
localmente (veja a função ``main`` no final do arquivo).
"""
from __future__ import annotations

import importlib
import re
import unicodedata
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import pandas as pd

CLASSES_PADRAO = ("NOUN", "PROPN")
MOTORES_PDF = ("pypdf")
MODOS_OCR = ("nao", "auto", "sempre")
COLUNAS = ["arquivo", "termo", "classe", "frequencia", "paginas"]
COLUNAS_CONTAGEM = ["arquivo", "termo", "ocorrencias", "paginas"]
MODOS = ("classes", "termos")

# Classes gramaticais (UPOS do spaCy) aceitas na extração.
CLASSES_VALIDAS = (
    "ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ",
    "NOUN", "NUM", "PART", "PRON", "PROPN", "SCONJ", "VERB",
)
# Palavras gramaticais: quase todas são "stopwords", então o filtro de
# stopwords não se aplica a elas (senão a lista sairia vazia).
CLASSES_FUNCIONAIS = frozenset({"ADP", "AUX", "CCONJ", "DET", "PART", "PRON", "SCONJ"})
# Nomes em português aceitos no lugar dos códigos (sem acento e em minúsculas).
APELIDOS_CLASSE = {
    "substantivo": ("NOUN",),
    "nome comum": ("NOUN",),
    "nome proprio": ("PROPN",),
    "substantivo proprio": ("PROPN",),
    "verbo": ("VERB",),
    "adjetivo": ("ADJ",),
    "adverbio": ("ADV",),
    "pronome": ("PRON",),
    "numeral": ("NUM",),
    "preposicao": ("ADP",),
    "conjuncao": ("CCONJ", "SCONJ"),
    "artigo": ("DET",),
    "determinante": ("DET",),
    "interjeicao": ("INTJ",),
    "auxiliar": ("AUX",),
    "particula": ("PART",),
}
# Página com menos caracteres que isso (após limpeza) é tratada como imagem.
MIN_CARACTERES_PAGINA = 20

_LIGATURAS = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}
_QUEBRA_COM_HIFEN = re.compile(r"(\w)-\s*\n\s*(\w)")


class PDFSemTextoError(Exception):
    """Nenhum texto obtido do PDF (nem por OCR, quando ele estava ativo)."""


class OCRIndisponivelError(Exception):
    """OCR pedido, mas bibliotecas, Tesseract ou idioma não estão instalados."""


# --------------------------------------------------------------------------
# 1. Leitura do PDF
# --------------------------------------------------------------------------
def extrair_texto_pdf(caminho: str | Path, motor: str = "pypdf") -> list[str]:
    """Devolve uma lista com o texto bruto de cada página do PDF."""
    if motor not in MOTORES_PDF:
        raise ValueError(f"Motor inválido: {motor!r}. Use um de {MOTORES_PDF}.")

    caminho = str(caminho)
    if motor == "pypdf":
        from pypdf import PdfReader

        leitor = PdfReader(caminho)
        if leitor.is_encrypted:
            leitor.decrypt("")  # PDFs protegidos apenas contra edição
        return [(pagina.extract_text() or "") for pagina in leitor.pages]

    import pdfplumber

    with pdfplumber.open(caminho) as pdf:
        return [(pagina.extract_text() or "") for pagina in pdf.pages]


def verificar_ocr(idioma: str = "por") -> None:
    """Confirma que o OCR pode rodar; senão levanta ``OCRIndisponivelError``.

    A mensagem de erro já traz o comando de instalação para o Colab.
    """
    try:
        import pypdfium2
        import pytesseract
    except ImportError as erro:
        raise OCRIndisponivelError(
            "Bibliotecas de OCR ausentes. Execute: pip install pytesseract pypdfium2"
        ) from erro

    try:
        instalados = pytesseract.get_languages(config="")
    except pytesseract.TesseractNotFoundError as erro:
        raise OCRIndisponivelError(
            "Tesseract não está instalado. No Colab: "
            "!apt-get -qq install -y tesseract-ocr tesseract-ocr-por"
        ) from erro

    faltando = [i for i in idioma.split("+") if i not in instalados]
    if faltando:
        raise OCRIndisponivelError(
            f"Idioma(s) do OCR não instalado(s): {', '.join(faltando)}. "
            "No Colab: !apt-get -qq install -y tesseract-ocr-por"
        )


def ocr_pdf(
    caminho: str | Path,
    paginas: Iterable[int] | None = None,
    idioma: str = "por",
    dpi: int = 300,
) -> dict[int, str]:
    """Reconhece o texto de páginas do PDF por OCR (Tesseract).

    Args:
        caminho: PDF de entrada.
        paginas: índices **base 0** das páginas a processar; ``None`` = todas.
        idioma: código(s) Tesseract, ex.: ``"por"`` ou ``"por+eng"``.
        dpi: resolução de renderização. 300 é um bom equilíbrio; valores
            maiores melhoram textos pequenos, mas deixam o OCR mais lento.

    Returns:
        ``{indice_da_pagina: texto_reconhecido}``.
    """
    import pypdfium2 as pdfium
    import pytesseract

    pdf = pdfium.PdfDocument(str(caminho))
    try:
        indices = range(len(pdf)) if paginas is None else list(paginas)
        resultado: dict[int, str] = {}
        for i in indices:
            imagem = pdf[i].render(scale=dpi / 72).to_pil()
            resultado[i] = pytesseract.image_to_string(imagem, lang=idioma)
        return resultado
    finally:
        pdf.close()


def extrair_paginas(
    caminho: str | Path,
    motor: str = "pypdf",
    ocr: str = "auto",
    idioma_ocr: str = "por",
    dpi_ocr: int = 300,
    min_caracteres_pagina: int = MIN_CARACTERES_PAGINA,
) -> tuple[list[str], list[int]]:
    """Extrai o texto das páginas, usando OCR conforme o modo escolhido.

    Modos de ``ocr``:
        ``"nao"``    só texto selecionável (comportamento original);
        ``"auto"``   OCR apenas nas páginas sem texto selecionável (padrão);
        ``"sempre"`` OCR em todas as páginas (útil quando a camada de texto
                     do PDF é ruim); mais lento.

    Returns:
        ``(textos_por_pagina, paginas_com_ocr)``; a segunda lista usa numeração
        a partir de 1 e serve para registro/relatório.
    """
    if ocr not in MODOS_OCR:
        raise ValueError(f"Modo de OCR inválido: {ocr!r}. Use um de {MODOS_OCR}.")

    paginas = extrair_texto_pdf(caminho, motor=motor)
    if ocr == "nao":
        return paginas, []

    if ocr == "sempre":
        alvo = list(range(len(paginas)))
    else:
        alvo = [
            i for i, p in enumerate(paginas)
            if len(limpar_texto(p)) < min_caracteres_pagina
        ]
    if not alvo:
        return paginas, []

    verificar_ocr(idioma_ocr)
    reconhecido = ocr_pdf(caminho, alvo, idioma=idioma_ocr, dpi=dpi_ocr)
    for i, texto in reconhecido.items():
        paginas[i] = texto
    return paginas, [i + 1 for i in sorted(reconhecido)]


def limpar_texto(texto: str) -> str:
    """Normaliza o texto extraído do PDF antes da análise gramatical.

    - troca ligaduras tipográficas (ﬁ, ﬂ...) pelas letras comuns;
    - remove hífen opcional e junta palavras separadas por quebra de linha
      ("informa-\\nção" -> "informação");
    - colapsa espaços e quebras de linha.
    """
    for ligatura, letras in _LIGATURAS.items():
        texto = texto.replace(ligatura, letras)
    texto = texto.replace("\x00", " ").replace("\xad", "")
    texto = _QUEBRA_COM_HIFEN.sub(r"\1\2", texto)
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip()


# --------------------------------------------------------------------------
# 2. Análise gramatical (spaCy)
# --------------------------------------------------------------------------
def carregar_modelo(nome: str = "pt_core_news_sm"):
    """Carrega o modelo spaCy, baixando-o se ainda não estiver instalado.

    Parser e NER ficam desligados: só precisamos de POS tagging e lema.
    """
    import spacy

    desligar = ["parser", "ner"]
    try:
        return spacy.load(nome, exclude=desligar)
    except OSError:
        from spacy.cli import download

        download(nome)
        importlib.invalidate_caches()
        return spacy.load(nome, exclude=desligar)


def _sem_acentos(texto: str) -> str:
    """Remove acentos e cedilha (``informação`` -> ``informacao``)."""
    decomposto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def normalizar_classes(entrada: str | Iterable[str]) -> tuple[str, ...]:
    """Converte nomes/códigos de classes gramaticais em códigos UPOS do spaCy.

    Aceita códigos (``NOUN``, ``verb``) ou nomes em português, com ou sem
    acento e no singular ou plural (``substantivo``, ``nome próprio``,
    ``verbos``, ``conjunção``). Uma string pode listar várias classes
    separadas por vírgula ou ponto e vírgula.

    Raises:
        ValueError: classe desconhecida ou lista vazia.
    """
    itens = re.split(r"[;,]", entrada) if isinstance(entrada, str) else list(entrada)
    resultado: list[str] = []
    invalidos: list[str] = []

    for item in itens:
        bruto = str(item).strip()
        if not bruto:
            continue
        if bruto.upper() in CLASSES_VALIDAS:
            codigos: tuple[str, ...] | None = (bruto.upper(),)
        else:
            chave = re.sub(r"[\s_\-]+", " ", _sem_acentos(bruto).casefold())
            codigos = APELIDOS_CLASSE.get(chave)
            if codigos is None and chave.endswith("oes"):
                codigos = APELIDOS_CLASSE.get(chave[:-3] + "ao")
            if codigos is None:
                codigos = APELIDOS_CLASSE.get(chave.rstrip("s"))
        if codigos is None:
            invalidos.append(bruto)
            continue
        resultado += [c for c in codigos if c not in resultado]

    if invalidos:
        raise ValueError(
            f"Classe(s) desconhecida(s): {', '.join(invalidos)}. Use códigos "
            f"({', '.join(CLASSES_VALIDAS)}) ou nomes como substantivo, verbo, "
            "adjetivo, advérbio, nome próprio."
        )
    if not resultado:
        raise ValueError("Informe ao menos uma classe gramatical.")
    return tuple(resultado)


def extrair_termos(
    paginas: Sequence[str],
    nlp: Any,
    classes: str | Iterable[str] = CLASSES_PADRAO,
    usar_lema: bool = False,
    minusculas: bool = True,
    min_caracteres: int = 2,
    ignorar_stopwords: bool = True,
) -> list[dict]:
    """Percorre as páginas e devolve um registro por termo das classes pedidas.

    Args:
        classes: classes gramaticais (códigos UPOS ou nomes em português; veja
            :func:`normalizar_classes`).
        usar_lema: usa a forma de dicionário (casas -> casa, corriam -> correr).
        minusculas: converte para minúsculas.
        min_caracteres: descarta termos mais curtos.
        ignorar_stopwords: descarta palavras muito comuns ("ser", "ter"...).
            Não se aplica às classes funcionais (preposição, artigo, pronome,
            conjunção, auxiliar, partícula), que são quase só stopwords.

    ``usar_lema`` e ``minusculas`` valem para todas as classes **exceto nomes
    próprios** (PROPN), que mantêm a grafia: a inicial maiúscula é informação.
    """
    classes = set(normalizar_classes(classes))
    textos = [limpar_texto(p) for p in paginas]
    registros: list[dict] = []

    for numero, doc in enumerate(nlp.pipe(textos, batch_size=8), start=1):
        for token in doc:
            if token.pos_ not in classes or not token.is_alpha:
                continue
            if (
                ignorar_stopwords
                and token.is_stop
                and token.pos_ not in CLASSES_FUNCIONAIS
            ):
                continue

            termo = token.text
            if token.pos_ != "PROPN":
                if usar_lema and token.lemma_:
                    termo = token.lemma_
                if minusculas:
                    termo = termo.lower()

            if len(termo) < min_caracteres:
                continue
            registros.append({"pagina": numero, "termo": termo, "classe": token.pos_})

    return registros


# Nome antigo, mantido por compatibilidade (o padrão continua sendo NOUN + PROPN).
extrair_substantivos = extrair_termos


def consolidar(registros: Sequence[dict], arquivo: str) -> pd.DataFrame:
    """Agrupa os registros por (termo, classe) com frequência e páginas."""
    agregado: dict[tuple[str, str], dict] = {}
    for r in registros:
        item = agregado.setdefault((r["termo"], r["classe"]), {"freq": 0, "pags": set()})
        item["freq"] += 1
        item["pags"].add(r["pagina"])

    linhas = [
        {
            "arquivo": arquivo,
            "termo": termo,
            "classe": classe,
            "frequencia": v["freq"],
            "paginas": ", ".join(str(p) for p in sorted(v["pags"])),
        }
        for (termo, classe), v in agregado.items()
    ]
    linhas.sort(key=lambda l: (-l["frequencia"], l["termo"].casefold()))
    return pd.DataFrame(linhas, columns=COLUNAS)


# --------------------------------------------------------------------------
# 3. Orquestração
# --------------------------------------------------------------------------
def _exigir_texto(paginas: Sequence[str], ocr: str) -> None:
    if not any(p.strip() for p in paginas):
        raise PDFSemTextoError(
            "sem texto selecionável (PDF escaneado?). Ative o OCR."
            if ocr == "nao"
            else "nenhum texto reconhecido, nem por OCR."
        )


def processar_pdf(
    caminho: str | Path,
    nlp: Any,
    motor: str = "pypdf",
    ocr: str = "auto",
    idioma_ocr: str = "por",
    dpi_ocr: int = 300,
    min_caracteres_pagina: int = MIN_CARACTERES_PAGINA,
    **opcoes,
) -> tuple[pd.DataFrame, list[int]]:
    """Modo *classes*: lê um PDF (com OCR se preciso) e devolve os termos.

    Retorna ``(tabela, paginas_com_ocr)``. ``opcoes`` segue para
    :func:`extrair_termos` (``classes``, ``usar_lema``, ``minusculas``...).
    """
    caminho = Path(caminho)
    paginas, paginas_ocr = extrair_paginas(
        caminho, motor=motor, ocr=ocr, idioma_ocr=idioma_ocr, dpi_ocr=dpi_ocr,
        min_caracteres_pagina=min_caracteres_pagina,
    )
    _exigir_texto(paginas, ocr)
    registros = extrair_termos(paginas, nlp, **opcoes)
    return consolidar(registros, caminho.name), paginas_ocr


def listar_pdfs(pasta: str | Path) -> list[Path]:
    """Lista os PDFs de uma pasta (sem recursão), em ordem alfabética."""
    return sorted(
        p for p in Path(pasta).iterdir() if p.is_file() and p.suffix.lower() == ".pdf"
    )


def _selecionar_pdfs(pasta_entrada: str | Path, arquivo: str) -> list[Path]:
    pasta_entrada = Path(pasta_entrada)
    if arquivo.strip().lower() in ("", "todos"):
        return listar_pdfs(pasta_entrada)
    alvo = pasta_entrada / arquivo
    if not alvo.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {alvo}")
    return [alvo]


def _processar_lote(pdfs, processar_um, colunas):
    """Aplica ``processar_um(pdf) -> (tabela, paginas_ocr)`` a cada PDF.

    Um PDF problemático (escaneado sem OCR, corrompido, protegido) vira uma
    entrada em ``falhas`` e não interrompe os demais.
    """
    tabelas: list[pd.DataFrame] = []
    falhas: list[tuple[str, str]] = []
    ocr_usado: dict[str, list[int]] = {}
    for pdf in pdfs:
        try:
            tabela, paginas_ocr = processar_um(pdf)
            tabelas.append(tabela)
            if paginas_ocr:
                ocr_usado[pdf.name] = paginas_ocr
        except (PDFSemTextoError, OCRIndisponivelError) as erro:
            falhas.append((pdf.name, str(erro)))
        except Exception as erro:  # PDF corrompido, protegido por senha etc.
            falhas.append((pdf.name, f"{type(erro).__name__}: {erro}"))

    if not tabelas:
        return pd.DataFrame(columns=colunas), falhas, ocr_usado
    return pd.concat(tabelas, ignore_index=True), falhas, ocr_usado


def processar_pasta(
    pasta_entrada: str | Path,
    nlp: Any,
    arquivo: str = "todos",
    motor: str = "pypdf",
    **opcoes,
) -> tuple[pd.DataFrame, list[tuple[str, str]], dict[str, list[int]]]:
    """Modo *classes*: processa um PDF (``arquivo``) ou todos os PDFs da pasta.

    Devolve ``(tabela, falhas, ocr_usado)``:
        ``falhas``    lista de (arquivo, motivo);
        ``ocr_usado`` {arquivo: páginas (base 1) que precisaram de OCR}.
    ``opcoes`` aceita os parâmetros de :func:`processar_pdf` (``ocr``,
    ``idioma_ocr``, ``dpi_ocr``, ``min_caracteres_pagina``, ``classes``,
    ``usar_lema`` etc.).
    """
    pdfs = _selecionar_pdfs(pasta_entrada, arquivo)
    return _processar_lote(
        pdfs, lambda pdf: processar_pdf(pdf, nlp, motor=motor, **opcoes), COLUNAS
    )


# --------------------------------------------------------------------------
# 3b. Contagem de termos
# --------------------------------------------------------------------------
def separar_termos(texto: str | Iterable[str]) -> list[str]:
    """Transforma a entrada do usuário em uma lista de termos únicos.

    Uma string é dividida por ``;``, vírgula ou quebra de linha
    (``"casa; saúde pública"``). Uma lista é usada como está (cada item é um
    termo, mesmo com espaços). Duplicados (ignorando maiúsculas) são removidos
    e a ordem informada é mantida.
    """
    itens = re.split(r"[;,\n]", texto) if isinstance(texto, str) else list(texto)
    vistos: set[str] = set()
    termos: list[str] = []
    for item in itens:
        termo = " ".join(str(item).split())
        if termo and termo.casefold() not in vistos:
            vistos.add(termo.casefold())
            termos.append(termo)
    return termos


def _normalizar_busca(texto: str, diferenciar_maiusculas: bool, ignorar_acentos: bool) -> str:
    texto = _sem_acentos(texto) if ignorar_acentos else unicodedata.normalize("NFC", texto)
    return texto if diferenciar_maiusculas else texto.casefold()


def contar_termos(
    paginas: Sequence[str],
    termos: str | Iterable[str],
    diferenciar_maiusculas: bool = False,
    ignorar_acentos: bool = True,
) -> dict[str, dict[int, int]]:
    """Conta quantas vezes cada termo aparece em cada página.

    A busca é por **palavra inteira**: ``casa`` não conta em ``casas`` nem em
    ``brasa``; termos com várias palavras (``saúde pública``) são aceitos e
    ignoram quebras de linha entre as palavras. Palavras separadas por hífen no
    fim da linha são reunidas antes da busca (:func:`limpar_texto`). A contagem
    é feita **página a página**: um termo dividido entre o fim de uma página e
    o começo da seguinte não é contado.

    Returns:
        ``{termo: {pagina (base 1): ocorrencias}}``, com os termos na ordem
        informada; páginas sem ocorrência não aparecem.

    Raises:
        ValueError: nenhum termo informado.
    """
    termos = separar_termos(termos)
    if not termos:
        raise ValueError("Informe ao menos um termo para buscar.")

    textos = [
        _normalizar_busca(limpar_texto(p), diferenciar_maiusculas, ignorar_acentos)
        for p in paginas
    ]
    resultado: dict[str, dict[int, int]] = {}
    for termo in termos:
        partes = _normalizar_busca(termo, diferenciar_maiusculas, ignorar_acentos).split()
        padrao = re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, partes)) + r"(?!\w)")
        por_pagina = {}
        for numero, texto in enumerate(textos, start=1):
            achados = len(padrao.findall(texto))
            if achados:
                por_pagina[numero] = achados
        resultado[termo] = por_pagina
    return resultado


def tabela_contagem(resultado: dict[str, dict[int, int]], arquivo: str) -> pd.DataFrame:
    """Converte o resultado de :func:`contar_termos` em tabela (uma linha por termo).

    Termos sem nenhuma ocorrência aparecem com ``ocorrencias = 0``.
    """
    linhas = [
        {
            "arquivo": arquivo,
            "termo": termo,
            "ocorrencias": sum(por_pagina.values()),
            "paginas": ", ".join(f"{p} ({n}x)" for p, n in sorted(por_pagina.items())),
        }
        for termo, por_pagina in resultado.items()
    ]
    return pd.DataFrame(linhas, columns=COLUNAS_CONTAGEM)


def contar_termos_pdf(
    caminho: str | Path,
    termos: str | Iterable[str],
    motor: str = "pypdf",
    ocr: str = "auto",
    idioma_ocr: str = "por",
    dpi_ocr: int = 300,
    diferenciar_maiusculas: bool = False,
    ignorar_acentos: bool = True,
    min_caracteres_pagina: int = MIN_CARACTERES_PAGINA,
) -> tuple[pd.DataFrame, list[int]]:
    """Modo *termos*: conta os termos em um PDF. Retorna ``(tabela, paginas_com_ocr)``."""
    termos = separar_termos(termos)
    if not termos:
        raise ValueError("Informe ao menos um termo para buscar.")
    caminho = Path(caminho)
    paginas, paginas_ocr = extrair_paginas(
        caminho, motor=motor, ocr=ocr, idioma_ocr=idioma_ocr, dpi_ocr=dpi_ocr,
        min_caracteres_pagina=min_caracteres_pagina,
    )
    _exigir_texto(paginas, ocr)
    resultado = contar_termos(paginas, termos, diferenciar_maiusculas, ignorar_acentos)
    return tabela_contagem(resultado, caminho.name), paginas_ocr


def contar_termos_pasta(
    pasta_entrada: str | Path,
    termos: str | Iterable[str],
    arquivo: str = "todos",
    motor: str = "pypdf",
    **opcoes,
) -> tuple[pd.DataFrame, list[tuple[str, str]], dict[str, list[int]]]:
    """Modo *termos*: conta os termos em um PDF ou em todos da pasta.

    Mesmo retorno de :func:`processar_pasta`. ``opcoes`` aceita ``ocr``,
    ``idioma_ocr``, ``dpi_ocr``, ``min_caracteres_pagina``,
    ``diferenciar_maiusculas`` e ``ignorar_acentos``.
    Não usa spaCy, então roda sem carregar nenhum modelo.
    """
    termos = separar_termos(termos)
    if not termos:
        raise ValueError("Informe ao menos um termo para buscar.")
    pdfs = _selecionar_pdfs(pasta_entrada, arquivo)
    return _processar_lote(
        pdfs,
        lambda pdf: contar_termos_pdf(pdf, termos, motor=motor, **opcoes),
        COLUNAS_CONTAGEM,
    )


# --------------------------------------------------------------------------
# 4. Saída
# --------------------------------------------------------------------------
def resumo_geral(df: pd.DataFrame) -> pd.DataFrame:
    """Soma as frequências de cada termo em todos os PDFs processados."""
    if df.empty:
        return pd.DataFrame(columns=["termo", "classe", "frequencia", "arquivos"])
    resumo = df.groupby(["termo", "classe"], as_index=False).agg(
        frequencia=("frequencia", "sum"), arquivos=("arquivo", "nunique")
    )
    return resumo.sort_values(
        ["frequencia", "termo"], ascending=[False, True], kind="mergesort"
    ).reset_index(drop=True)


def filtrar_frequencia(df: pd.DataFrame, minimo: int = 1) -> pd.DataFrame:
    """Mantém só os termos com ``frequencia >= minimo`` (por arquivo)."""
    return df[df["frequencia"] >= minimo].reset_index(drop=True)


def resumo_por_classe(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Lista de termos de cada classe gramatical: ``{classe: tabela}``.

    Cada tabela traz ``termo, frequencia, arquivos`` (soma entre os PDFs),
    do mais para o menos frequente.
    """
    return {
        classe: resumo_geral(df[df["classe"] == classe]).drop(columns="classe")
        for classe in sorted(df["classe"].unique())
    }


def resumo_contagem(df: pd.DataFrame) -> pd.DataFrame:
    """Totais da busca de termos, na ordem em que os termos foram informados."""
    colunas = ["termo", "ocorrencias_total", "arquivos_com_ocorrencia", "arquivos_analisados"]
    if df.empty:
        return pd.DataFrame(columns=colunas)
    grupos = df.groupby("termo", sort=False)
    resumo = pd.DataFrame(
        {
            "ocorrencias_total": grupos["ocorrencias"].sum(),
            "arquivos_com_ocorrencia": grupos["ocorrencias"].apply(lambda s: int((s > 0).sum())),
            "arquivos_analisados": grupos["arquivo"].nunique(),
        }
    ).reset_index()
    return resumo[colunas]


def _validar_formato(formato: str) -> None:
    if formato not in ("csv", "xlsx", "ambos"):
        raise ValueError("formato deve ser 'csv', 'xlsx' ou 'ambos'")


def salvar_resultados(
    df: pd.DataFrame,
    pasta_saida: str | Path,
    nome_base: str = "substantivos",
    formato: str = "csv",
    por_classe: bool = False,
    nome_aba: str = "substantivos",
) -> list[Path]:
    """Grava a tabela do modo *classes* em CSV, XLSX ou ambos.

    O CSV usa ``;`` e UTF-8 com BOM para abrir corretamente no Excel em
    português. O XLSX traz as abas ``<nome_aba>`` (detalhado) e
    ``resumo_geral``. Com ``por_classe=True`` há também uma lista de termos
    para cada classe (uma aba por classe no XLSX; um ``<nome_base>_<CLASSE>.csv``
    por classe no CSV). Devolve os caminhos criados.
    """
    _validar_formato(formato)
    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    resumo = resumo_geral(df)
    classes = resumo_por_classe(df) if por_classe and not df.empty else {}
    criados: list[Path] = []

    if formato in ("csv", "ambos"):
        destino = pasta_saida / f"{nome_base}.csv"
        df.to_csv(destino, sep=";", index=False, encoding="utf-8-sig")
        destino_resumo = pasta_saida / f"{nome_base}_resumo.csv"
        resumo.to_csv(destino_resumo, sep=";", index=False, encoding="utf-8-sig")
        criados += [destino, destino_resumo]
        for classe, tabela in classes.items():
            destino_classe = pasta_saida / f"{nome_base}_{classe}.csv"
            tabela.to_csv(destino_classe, sep=";", index=False, encoding="utf-8-sig")
            criados.append(destino_classe)

    if formato in ("xlsx", "ambos"):
        destino = pasta_saida / f"{nome_base}.xlsx"
        with pd.ExcelWriter(destino, engine="openpyxl") as escritor:
            df.to_excel(escritor, sheet_name=nome_aba, index=False)
            resumo.to_excel(escritor, sheet_name="resumo_geral", index=False)
            for classe, tabela in classes.items():
                tabela.to_excel(escritor, sheet_name=classe, index=False)
        criados.append(destino)

    return criados


def salvar_contagem(
    df: pd.DataFrame,
    pasta_saida: str | Path,
    nome_base: str = "contagem_termos",
    formato: str = "csv",
) -> list[Path]:
    """Grava a tabela do modo *termos*: ``contagem`` (por arquivo) e ``resumo``."""
    _validar_formato(formato)
    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    resumo = resumo_contagem(df)
    criados: list[Path] = []

    if formato in ("csv", "ambos"):
        destino = pasta_saida / f"{nome_base}.csv"
        df.to_csv(destino, sep=";", index=False, encoding="utf-8-sig")
        destino_resumo = pasta_saida / f"{nome_base}_resumo.csv"
        resumo.to_csv(destino_resumo, sep=";", index=False, encoding="utf-8-sig")
        criados += [destino, destino_resumo]

    if formato in ("xlsx", "ambos"):
        destino = pasta_saida / f"{nome_base}.xlsx"
        with pd.ExcelWriter(destino, engine="openpyxl") as escritor:
            df.to_excel(escritor, sheet_name="contagem", index=False)
            resumo.to_excel(escritor, sheet_name="resumo", index=False)
        criados.append(destino)

    return criados


# --- CLI ---  (esta seção NÃO é copiada para o notebook)
def _criar_parser():
    import argparse

    ap = argparse.ArgumentParser(
        description="Extrai termos por classe gramatical ou conta termos em PDFs (pt-BR).",
        epilog=(
            "Exemplos:\n"
            "  %(prog)s data/entrada --classes substantivo verbo\n"
            "  %(prog)s data/entrada/relatorio.pdf --modo termos --termos saude 'vigilância sanitária'\n"
            "  %(prog)s --listar-classes"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("entrada", nargs="?", help="pasta com PDFs ou caminho de um PDF")
    ap.add_argument("-o", "--saida", default="data/saida", help="pasta de saída (padrão: data/saida)")
    ap.add_argument("--nome-saida", help="nome base dos arquivos gerados (sem extensão)")
    ap.add_argument("--formato", choices=("csv", "xlsx", "ambos"), default="csv")
    ap.add_argument("--modo", choices=MODOS, default="classes",
                    help="classes: lista termos por classe gramatical; termos: conta termos")

    g = ap.add_argument_group("modo classes")
    g.add_argument("--classes", nargs="+", default=list(CLASSES_PADRAO), metavar="CLASSE",
                   help="códigos (NOUN VERB ADJ...) ou nomes ('nome próprio'); padrão: NOUN PROPN")
    g.add_argument("--modelo", default="pt_core_news_sm", help="modelo spaCy (sm, md ou lg)")
    g.add_argument("--lema", action="store_true", help="usar a forma de dicionário (lema)")
    g.add_argument("--sem-minusculas", action="store_true", help="manter a caixa original")
    g.add_argument("--incluir-stopwords", action="store_true", help="não descartar palavras muito comuns")
    g.add_argument("--min-caracteres", type=int, default=3)
    g.add_argument("--min-frequencia", type=int, default=1, help="descarta termos menos frequentes (por arquivo)")
    g.add_argument("--top", type=int, default=20, help="termos exibidos no terminal por classe")

    t = ap.add_argument_group("modo termos")
    t.add_argument("--termos", nargs="+", metavar="TERMO",
                   help="um ou mais termos (use aspas para termos com espaço)")
    t.add_argument("--termos-arquivo", help="arquivo .txt com um termo por linha (# comenta)")
    t.add_argument("--diferenciar-maiusculas", action="store_true")
    t.add_argument("--considerar-acentos", action="store_true", help="'saude' deixa de casar com 'saúde'")

    p = ap.add_argument_group("leitura do PDF e OCR")
    p.add_argument("--motor", choices=MOTORES_PDF, default="pypdf")
    p.add_argument("--ocr", choices=MODOS_OCR, default="auto", help="nao | auto (só páginas sem texto) | sempre")
    p.add_argument("--idioma-ocr", default="por")
    p.add_argument("--dpi-ocr", type=int, default=300)
    p.add_argument("--ocr-min-caracteres", type=int, default=MIN_CARACTERES_PAGINA,
                   help="no modo auto, páginas com menos caracteres que isso passam por OCR")

    ap.add_argument("--listar-classes", action="store_true", help="mostra as classes aceitas e sai")
    return ap


def _ler_termos_cli(args, ap) -> list[str]:
    termos = list(args.termos or [])
    if args.termos_arquivo:
        linhas = Path(args.termos_arquivo).read_text(encoding="utf-8-sig").splitlines()
        termos += [l.strip() for l in linhas if l.strip() and not l.lstrip().startswith("#")]
    termos = separar_termos(termos)
    if not termos:
        ap.error("o modo 'termos' exige --termos e/ou --termos-arquivo")
    return termos


def main(argv: Sequence[str] | None = None) -> int:
    ap = _criar_parser()
    args = ap.parse_args(argv)

    if args.listar_classes:
        print("Códigos:", ", ".join(CLASSES_VALIDAS))
        print("Nomes em português:", ", ".join(sorted(APELIDOS_CLASSE)))
        return 0
    if not args.entrada:
        ap.error("informe a pasta ou o PDF de entrada")

    entrada = Path(args.entrada)
    pasta, arquivo = (entrada.parent, entrada.name) if entrada.is_file() else (entrada, "todos")
    leitura = dict(motor=args.motor, ocr=args.ocr, idioma_ocr=args.idioma_ocr, dpi_ocr=args.dpi_ocr,
                   min_caracteres_pagina=args.ocr_min_caracteres)
    sufixo_arquivo = Path(arquivo).stem if arquivo != "todos" else None

    if args.modo == "termos":
        termos = _ler_termos_cli(args, ap)
        df, falhas, ocr_usado = contar_termos_pasta(
            pasta, termos, arquivo=arquivo,
            diferenciar_maiusculas=args.diferenciar_maiusculas,
            ignorar_acentos=not args.considerar_acentos,
            **leitura,
        )
        padrao = f"{sufixo_arquivo}_contagem" if sufixo_arquivo else "contagem_termos"
    else:
        try:
            classes = normalizar_classes(args.classes)
        except ValueError as erro:
            ap.error(str(erro))
        nlp = carregar_modelo(args.modelo)
        df, falhas, ocr_usado = processar_pasta(
            pasta, nlp, arquivo=arquivo, classes=classes,
            usar_lema=args.lema, minusculas=not args.sem_minusculas,
            ignorar_stopwords=not args.incluir_stopwords,
            min_caracteres=args.min_caracteres, **leitura,
        )
        df = filtrar_frequencia(df, args.min_frequencia)
        padrao = sufixo_arquivo or "termos_por_classe"

    for nome, paginas in ocr_usado.items():
        print(f"[ocr] {nome}: páginas {', '.join(map(str, paginas))}")
    for nome, motivo in falhas:
        print(f"[aviso] {nome}: {motivo}")
    if df.empty:
        print("Nada encontrado.")
        return 1

    nome_base = args.nome_saida or padrao
    if args.modo == "termos":
        print(resumo_contagem(df).to_string(index=False))
        caminhos = salvar_contagem(df, args.saida, nome_base, args.formato)
    else:
        for classe, tabela in resumo_por_classe(df).items():
            print(f"\n== {classe}: {len(tabela)} termos distintos (top {args.top}) ==")
            print(tabela.head(args.top).to_string(index=False))
        caminhos = salvar_resultados(df, args.saida, nome_base, args.formato,
                                     por_classe=True, nome_aba="termos")
    print()
    for caminho in caminhos:
        print(f"Gerado: {caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
