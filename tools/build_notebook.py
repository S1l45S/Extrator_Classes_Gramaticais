"""Gera notebooks/extrator_classes_gramaticais.ipynb a partir de src/extrator_classes_gramaticais.py.

Assim o código do notebook e o código testado são sempre o mesmo.
Uso:  python tools/build_notebook.py
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ / "src" / "extrator_classes_gramaticais.py"
DESTINO = RAIZ / "notebooks" / "extrator_classes_gramaticais.ipynb"
MARCADOR_CLI = "# --- CLI ---"


def md(texto: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": texto.strip("\n").splitlines(True)}


def code(texto: str, **meta) -> dict:
    return {
        "cell_type": "code",
        "metadata": meta,
        "execution_count": None,
        "outputs": [],
        "source": texto.strip("\n").splitlines(True),
    }


def codigo_do_modulo() -> str:
    fonte = FONTE.read_text(encoding="utf-8")
    return fonte.split(MARCADOR_CLI)[0].rstrip() + "\n"


CELULAS = [
    md("""
# Extrator de Classes Gramaticais em PDFs (pt-BR)

Lê PDFs de uma pasta do Google Drive (com OCR para os escaneados) e faz uma de duas coisas:

- **Modo `classes`** — lista os termos de uma ou mais **classes gramaticais**
  (substantivos, verbos, adjetivos...), identificadas com spaCy;
- **Modo `termos`** — **conta quantas vezes** um ou mais termos aparecem em cada arquivo.

O resultado é salvo em CSV/XLSX.

**Como usar**
1. Coloque os PDFs na pasta `entrada` do Drive.
2. Escolha o modo e ajuste os campos da célula 3 (campos interativos).
3. Menu **Ambiente de execução → Executar tudo** (ou `Ctrl + F9`).
4. Os resultados aparecem na pasta `saida` do Drive.
"""),
    md("## 1. Instalação (deixe sempre no topo)"),
    code(
        "!pip install -q pypdf pdfplumber spacy pandas openpyxl pytesseract pypdfium2\n"
        "!apt-get -qq update && apt-get -qq install -y tesseract-ocr tesseract-ocr-por > /dev/null",
        cellView="form",
    ),
    md("## 2. Conectar ao Google Drive"),
    code(
        '''
try:
    from google.colab import drive
    drive.mount("/content/drive")
except ImportError:
    print("Fora do Colab: usando o sistema de arquivos local.")
'''
    ),
    md("""
## 3. Parâmetros
Altere apenas esta célula. Para processar um PDF específico, digite o nome dele
(ex.: `relatorio.pdf`); deixe `todos` para processar a pasta inteira.

| Campo | Para que serve |
|---|---|
| `modo` | `classes` = lista termos por classe gramatical · `termos` = conta termos |
| `classes_gramaticais` | Classes separadas por vírgula, em português ou código: `substantivo, verbo, adjetivo`, `nome próprio`, `advérbio`, `NOUN, VERB`... |
| `termos_busca` | Termos separados por `;` — ex.: `saúde; vigilância sanitária; SUS` |
| `considerar_acentos` / `diferenciar_maiusculas` | Por padrão `saude` encontra `Saúde` |
| `min_frequencia` | Esconde termos que aparecem menos vezes (modo `classes`) |
| `usar_ocr` | `auto` aplica OCR só nas páginas sem texto selecionável; `nao` desliga; `sempre` força OCR em todas |
"""),
    code(
        '''
#@title Parâmetros { display-mode: "form" }
#@markdown ### Onde estão os arquivos
pasta_base = "/content/drive/MyDrive/ExtratorClasses" #@param {type:"string"}
arquivo = "todos" #@param {type:"string"}

#@markdown ### O que fazer
modo = "classes" #@param ["classes", "termos"]

#@markdown **Modo classes** (lista os termos de cada classe gramatical)
classes_gramaticais = "substantivo, nome próprio" #@param {type:"string"}
modelo = "pt_core_news_sm" #@param ["pt_core_news_sm", "pt_core_news_md", "pt_core_news_lg"]
usar_forma_de_dicionario = False #@param {type:"boolean"}
converter_para_minusculas = True #@param {type:"boolean"}
incluir_palavras_muito_comuns = False #@param {type:"boolean"}
min_caracteres = 3 #@param {type:"slider", min:1, max:10, step:1}
min_frequencia = 1 #@param {type:"slider", min:1, max:20, step:1}
exibir_top_por_classe = 20 #@param {type:"slider", min:5, max:100, step:5}

#@markdown **Modo termos** (conta as ocorrências de cada termo)
termos_busca = "" #@param {type:"string"}
diferenciar_maiusculas = False #@param {type:"boolean"}
considerar_acentos = False #@param {type:"boolean"}

#@markdown ### Leitura do PDF e OCR
motor_pdf = "pypdf" #@param ["pypdf", "pdfplumber"]
usar_ocr = "auto" #@param ["auto", "nao", "sempre"]
idioma_ocr = "por" #@param {type:"string"}
resolucao_ocr_dpi = 300 #@param {type:"slider", min:150, max:400, step:50}
ocr_min_caracteres = 20 #@param {type:"slider", min:5, max:100, step:5}

#@markdown ### Saída
formato_saida = "ambos" #@param ["csv", "xlsx", "ambos"]
''',
        cellView="form",
    ),
    md("## 4. Funções (não precisa editar)\nCódigo gerado de `src/extrator_classes_gramaticais.py`."),
    code(codigo_do_modulo()),
    md("## 5. Executar"),
    code(
        '''
from IPython.display import display


def executar():
    """Roda o modo escolhido, mostra avisos, salva a saída e devolve a tabela."""
    base = Path(pasta_base)
    pasta_entrada, pasta_saida = base / "entrada", base / "saida"
    pasta_entrada.mkdir(parents=True, exist_ok=True)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    todos = arquivo.strip().lower() in ("", "todos")
    if todos and not listar_pdfs(pasta_entrada):
        print(f"Nenhum PDF encontrado em: {pasta_entrada}\\nCopie os arquivos para lá e execute novamente.")
        return None

    leitura = dict(
        motor=motor_pdf, ocr=usar_ocr, idioma_ocr=idioma_ocr,
        dpi_ocr=resolucao_ocr_dpi, min_caracteres_pagina=ocr_min_caracteres,
    )
    stem = None if todos else Path(arquivo).stem

    if modo == "termos":
        termos = separar_termos(termos_busca)
        if not termos:
            print("Modo 'termos': preencha o campo 'termos_busca' (separe vários termos com ;).")
            return None
        df, falhas, ocr_usado = contar_termos_pasta(
            pasta_entrada, termos, arquivo=arquivo,
            diferenciar_maiusculas=diferenciar_maiusculas,
            ignorar_acentos=not considerar_acentos, **leitura,
        )
        nome_base = f"{stem}_contagem" if stem else "contagem_termos"
    else:
        try:
            classes = normalizar_classes(classes_gramaticais)
        except ValueError as erro:
            print(erro)
            return None
        print(f"Carregando modelo {modelo}...")
        nlp = carregar_modelo(modelo)
        df, falhas, ocr_usado = processar_pasta(
            pasta_entrada, nlp, arquivo=arquivo, classes=classes,
            usar_lema=usar_forma_de_dicionario,
            minusculas=converter_para_minusculas,
            ignorar_stopwords=not incluir_palavras_muito_comuns,
            min_caracteres=min_caracteres, **leitura,
        )
        df = filtrar_frequencia(df, min_frequencia)
        nome_base = stem or "termos_por_classe"

    for nome, paginas in ocr_usado.items():
        print(f"[ocr] {nome}: páginas {', '.join(map(str, paginas))}")
    for nome, motivo in falhas:
        print(f"[aviso] {nome}: {motivo}")
    if df.empty:
        print("Nada encontrado.")
        return None

    if modo == "termos":
        caminhos = salvar_contagem(df, pasta_saida, nome_base, formato_saida)
    else:
        caminhos = salvar_resultados(df, pasta_saida, nome_base, formato_saida,
                                     por_classe=True, nome_aba="termos")
    for caminho in caminhos:
        print(f"Gerado: {caminho}")
    return df


resultado = executar()
'''
    ),
    md("## 6. Prévia dos resultados"),
    code(
        '''
if resultado is not None:
    if modo == "termos":
        print("Total por termo (todos os arquivos):")
        display(resumo_contagem(resultado))
        print("Detalhe por arquivo:")
        display(resultado)
    else:
        for classe, tabela in resumo_por_classe(resultado).items():
            print(f"\\n{classe}: {len(tabela)} termos distintos (top {exibir_top_por_classe})")
            display(tabela.head(exibir_top_por_classe))
'''
    ),
]

NOTEBOOK = {
    "cells": [dict(c, id=f"cel{i:02d}") for i, c in enumerate(CELULAS)],
    "metadata": {
        "colab": {"provenance": [], "name": "extrator_classes_gramaticais.ipynb"},
        "kernelspec": {"name": "python3", "display_name": "Python 3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

if __name__ == "__main__":
    DESTINO.parent.mkdir(exist_ok=True)
    DESTINO.write_text(json.dumps(NOTEBOOK, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Notebook gerado: {DESTINO.relative_to(RAIZ)}")
