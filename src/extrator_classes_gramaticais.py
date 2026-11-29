"""Extrator de substantivos em arquivos PDF (português do Brasil).

Fluxo:
    PDF --(pypdf | pdfplumber)--> texto por página
        --(spaCy, POS tagging)--> tokens com classe gramatical
        --(filtro NOUN / PROPN)--> termos
        --(pandas)--> tabela consolidada --> CSV / XLSX

O módulo não depende do Google Colab: o mesmo código roda no notebook e
localmente (veja a função ``main`` no final do arquivo).
"""
from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import Any, Iterable, Sequence

import pandas as pd

CLASSES_PADRAO = ("NOUN", "PROPN")
MOTORES_PDF = ("pypdf", "pdfplumber")
MODOS_OCR = ("nao", "auto", "sempre")
COLUNAS = ["arquivo", "termo", "classe", "frequencia", "paginas"]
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
        import pypdfium2  # noqa: F401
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


def extrair_substantivos(
    paginas: Sequence[str],
    nlp: Any,
    classes: Iterable[str] = CLASSES_PADRAO,
    usar_lema: bool = False,
    minusculas: bool = True,
    min_caracteres: int = 2,
    ignorar_stopwords: bool = True,
) -> list[dict]:
    """Percorre as páginas e devolve um registro por substantivo encontrado.

    ``usar_lema`` e ``minusculas`` valem apenas para substantivos comuns
    (NOUN). Nomes próprios (PROPN) mantêm a grafia original, pois a inicial
    maiúscula faz parte da informação.
    """
    classes = set(classes)
    textos = [limpar_texto(p) for p in paginas]
    registros: list[dict] = []

    for numero, doc in enumerate(nlp.pipe(textos, batch_size=8), start=1):
        for token in doc:
            if token.pos_ not in classes or not token.is_alpha:
                continue
            if ignorar_stopwords and token.is_stop:
                continue

            termo = token.text
            if token.pos_ == "NOUN":
                if usar_lema and token.lemma_:
                    termo = token.lemma_
                if minusculas:
                    termo = termo.lower()

            if len(termo) < min_caracteres:
                continue
            registros.append({"pagina": numero, "termo": termo, "classe": token.pos_})

    return registros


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
def processar_pdf(
    caminho: str | Path,
    nlp: Any,
    motor: str = "pypdf",
    ocr: str = "auto",
    idioma_ocr: str = "por",
    dpi_ocr: int = 300,
    **opcoes,
) -> tuple[pd.DataFrame, list[int]]:
    """Lê um PDF (com OCR se preciso) e devolve ``(tabela, paginas_com_ocr)``.

    ``opcoes`` segue para :func:`extrair_substantivos`.
    """
    caminho = Path(caminho)
    paginas, paginas_ocr = extrair_paginas(
        caminho, motor=motor, ocr=ocr, idioma_ocr=idioma_ocr, dpi_ocr=dpi_ocr
    )
    if not any(p.strip() for p in paginas):
        raise PDFSemTextoError(
            "sem texto selecionável (PDF escaneado?). Ative o OCR."
            if ocr == "nao"
            else "nenhum texto reconhecido, nem por OCR."
        )
    registros = extrair_substantivos(paginas, nlp, **opcoes)
    return consolidar(registros, caminho.name), paginas_ocr


def listar_pdfs(pasta: str | Path) -> list[Path]:
    """Lista os PDFs de uma pasta (sem recursão), em ordem alfabética."""
    return sorted(
        p for p in Path(pasta).iterdir() if p.is_file() and p.suffix.lower() == ".pdf"
    )


def processar_pasta(
    pasta_entrada: str | Path,
    nlp: Any,
    arquivo: str = "todos",
    motor: str = "pypdf",
    **opcoes,
) -> tuple[pd.DataFrame, list[tuple[str, str]], dict[str, list[int]]]:
    """Processa um PDF (``arquivo``) ou todos os PDFs da pasta.

    Devolve ``(tabela, falhas, ocr_usado)``:
        ``falhas``    lista de (arquivo, motivo);
        ``ocr_usado`` {arquivo: páginas (base 1) que precisaram de OCR}.
    Um PDF problemático não interrompe os demais. ``opcoes`` aceita os
    parâmetros de :func:`processar_pdf` (``ocr``, ``idioma_ocr``, ``dpi_ocr``,
    ``classes``, ``usar_lema`` etc.).
    """
    pasta_entrada = Path(pasta_entrada)
    if arquivo.strip().lower() in ("", "todos"):
        pdfs = listar_pdfs(pasta_entrada)
    else:
        alvo = pasta_entrada / arquivo
        if not alvo.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {alvo}")
        pdfs = [alvo]

    tabelas: list[pd.DataFrame] = []
    falhas: list[tuple[str, str]] = []
    ocr_usado: dict[str, list[int]] = {}
    for pdf in pdfs:
        try:
            tabela, paginas_ocr = processar_pdf(pdf, nlp, motor=motor, **opcoes)
            tabelas.append(tabela)
            if paginas_ocr:
                ocr_usado[pdf.name] = paginas_ocr
        except (PDFSemTextoError, OCRIndisponivelError) as erro:
            falhas.append((pdf.name, str(erro)))
        except Exception as erro:  # PDF corrompido, protegido por senha etc.
            falhas.append((pdf.name, f"{type(erro).__name__}: {erro}"))

    if not tabelas:
        return pd.DataFrame(columns=COLUNAS), falhas, ocr_usado
    return pd.concat(tabelas, ignore_index=True), falhas, ocr_usado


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


def salvar_resultados(
    df: pd.DataFrame,
    pasta_saida: str | Path,
    nome_base: str = "substantivos",
    formato: str = "csv",
) -> list[Path]:
    """Grava a tabela em CSV, XLSX ou ambos e devolve os caminhos criados.

    O CSV usa ``;`` e UTF-8 com BOM para abrir corretamente no Excel em
    português. O XLSX traz duas abas: ``substantivos`` e ``resumo_geral``.
    """
    if formato not in ("csv", "xlsx", "ambos"):
        raise ValueError("formato deve ser 'csv', 'xlsx' ou 'ambos'")

    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    resumo = resumo_geral(df)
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
            df.to_excel(escritor, sheet_name="substantivos", index=False)
            resumo.to_excel(escritor, sheet_name="resumo_geral", index=False)
        criados.append(destino)

    return criados


# --- CLI ---  (esta seção NÃO é copiada para o notebook)
def main(argv: Sequence[str] | None = None) -> int:
    """Uso local: python src/extrator_substantivos.py data/entrada -o data/saida"""
    import argparse

    ap = argparse.ArgumentParser(description="Extrai substantivos de PDFs em português.")
    ap.add_argument("entrada", help="pasta com PDFs ou caminho de um PDF")
    ap.add_argument("-o", "--saida", default="data/saida", help="pasta de saída")
    ap.add_argument("--modelo", default="pt_core_news_sm")
    ap.add_argument("--motor", choices=MOTORES_PDF, default="pypdf")
    ap.add_argument("--formato", choices=("csv", "xlsx", "ambos"), default="csv")
    ap.add_argument("--lema", action="store_true", help="usar a forma de dicionário")
    ap.add_argument("--sem-proprios", action="store_true", help="ignorar nomes próprios")
    ap.add_argument("--min-caracteres", type=int, default=3)
    ap.add_argument("--ocr", choices=MODOS_OCR, default="auto",
                    help="nao | auto (só páginas sem texto) | sempre")
    ap.add_argument("--idioma-ocr", default="por")
    ap.add_argument("--dpi-ocr", type=int, default=300)
    args = ap.parse_args(argv)

    entrada = Path(args.entrada)
    pasta, arquivo = (entrada.parent, entrada.name) if entrada.is_file() else (entrada, "todos")
    nlp = carregar_modelo(args.modelo)
    df, falhas, ocr_usado = processar_pasta(
        pasta,
        nlp,
        arquivo=arquivo,
        motor=args.motor,
        ocr=args.ocr,
        idioma_ocr=args.idioma_ocr,
        dpi_ocr=args.dpi_ocr,
        classes=("NOUN",) if args.sem_proprios else CLASSES_PADRAO,
        usar_lema=args.lema,
        min_caracteres=args.min_caracteres,
    )
    for nome, paginas in ocr_usado.items():
        print(f"[ocr] {nome}: páginas {', '.join(map(str, paginas))}")
    for nome, motivo in falhas:
        print(f"[aviso] {nome}: {motivo}")
    if df.empty:
        print("Nenhum substantivo extraído.")
        return 1
    nome_base = Path(arquivo).stem if arquivo != "todos" else "substantivos"
    for caminho in salvar_resultados(df, args.saida, nome_base, args.formato):
        print(f"Gerado: {caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
