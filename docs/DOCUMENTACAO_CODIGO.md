# Documentação do código (implementações)

Referência de tudo o que está implementado em `src/extrator_substantivos.py`. A
visão geral e as decisões de projeto estão em [`ARQUITETURA`](ARQUITETURA.md).

## Convenções

- Docstrings em português, com `Args`, `Returns` e `Raises` quando houver parâmetros relevantes.
- *Type hints* em todas as funções públicas.
- Páginas: **base 1** nos resultados mostrados ao usuário; **base 0** nos índices internos (`ocr_pdf`).
- Mudou o comportamento de uma função? Atualize **este arquivo**, o `CHANGELOG.md`, o
  `RELATORIO_ATIVIDADES.md` e, se for demanda nova, o `DEMANDAS.md`. O checklist está no
  modelo de Pull Request.

## Constantes e exceções

| Nome | Valor / uso |
|---|---|
| `CLASSES_PADRAO` | `("NOUN", "PROPN")`: substantivos comuns e próprios |
| `MOTORES_PDF` | `("pypdf", "pdfplumber")` |
| `MODOS_OCR` | `("nao", "auto", "sempre")` |
| `COLUNAS` | colunas da tabela final: `arquivo, termo, classe, frequencia, paginas` |
| `MIN_CARACTERES_PAGINA` | `20`: página com menos caracteres é considerada imagem (OCR no modo `auto`) |
| `PDFSemTextoError` | nenhum texto obtido, nem por OCR quando ativo |
| `OCRIndisponivelError` | OCR pedido sem bibliotecas, Tesseract ou idioma instalados (a mensagem traz o comando de instalação) |

## Leitura e OCR

### `extrair_texto_pdf(caminho, motor="pypdf") -> list[str]`
Texto **selecionável** de cada página. `motor` define a biblioteca (`pypdf` ou `pdfplumber`).
PDFs protegidos só contra edição são abertos com senha vazia. Levanta `ValueError` para motor inválido.

### `verificar_ocr(idioma="por") -> None`
Checa `pytesseract`, `pypdfium2`, o executável do Tesseract e o idioma pedido
(aceita combinações como `"por+eng"`). Levanta `OCRIndisponivelError` com instruções.

### `ocr_pdf(caminho, paginas=None, idioma="por", dpi=300) -> dict[int, str]`
Renderiza as páginas (`pypdfium2`, `dpi/72` de escala) e reconhece o texto com
`pytesseract.image_to_string`. `paginas` são índices base 0; `None` = todas.
Retorna `{índice: texto}`.

### `extrair_paginas(caminho, motor, ocr, idioma_ocr, dpi_ocr, min_caracteres_pagina) -> (textos, paginas_com_ocr)`
Combina as duas fontes de texto:

| `ocr` | Comportamento |
|---|---|
| `"nao"` | só texto selecionável |
| `"auto"` (padrão) | OCR apenas nas páginas com menos de `min_caracteres_pagina` caracteres |
| `"sempre"` | OCR em todas as páginas (substitui o texto nativo; mais lento) |

`paginas_com_ocr` usa base 1 e alimenta o relatório mostrado ao usuário.

```python
textos, usadas = extrair_paginas("scan.pdf", ocr="auto", idioma_ocr="por")
```

## Limpeza e análise gramatical

### `limpar_texto(texto) -> str`
Troca ligaduras (ﬁ, ﬂ…), remove caracteres nulos e hífen opcional, junta palavras
quebradas por hífen no fim da linha (`informa-\nção` → `informação`) e normaliza espaços.

### `carregar_modelo(nome="pt_core_news_sm")`
Carrega o modelo spaCy (sem `parser` e `ner`); baixa automaticamente se não estiver instalado.

### `extrair_substantivos(paginas, nlp, classes, usar_lema, minusculas, min_caracteres, ignorar_stopwords) -> list[dict]`
Um registro `{pagina, termo, classe}` por ocorrência. Ignora tokens não alfabéticos,
stopwords (opcional) e termos curtos. `usar_lema` e `minusculas` valem **só para `NOUN`**;
nomes próprios (`PROPN`) mantêm a grafia.

## Tabela e orquestração

### `consolidar(registros, arquivo) -> DataFrame`
Agrupa por `(termo, classe)`; calcula `frequencia` e `paginas` (ex.: `"1, 3, 5"`). Ordena por
frequência decrescente e depois alfabeticamente.

### `processar_pdf(caminho, nlp, motor, ocr, idioma_ocr, dpi_ocr, **opcoes) -> (DataFrame, paginas_ocr)`
Pipeline de um PDF. `**opcoes` vai para `extrair_substantivos`.
Levanta `PDFSemTextoError` se nada for obtido.

### `listar_pdfs(pasta) -> list[Path]`
PDFs da pasta (sem recursão, extensão não sensível a maiúsculas), em ordem alfabética.

### `processar_pasta(pasta_entrada, nlp, arquivo="todos", motor, **opcoes) -> (DataFrame, falhas, ocr_usado)`
Processa um PDF ou todos. Falhas **não interrompem** os demais:
`falhas = [(arquivo, motivo)]`; `ocr_usado = {arquivo: [páginas]}`.
Levanta `FileNotFoundError` se o `arquivo` pedido não existir.

## Saída

### `resumo_geral(df) -> DataFrame`
Soma a frequência por `(termo, classe)` entre arquivos e conta em quantos arquivos aparece.

### `salvar_resultados(df, pasta_saida, nome_base="substantivos", formato="csv") -> list[Path]`
`formato`: `csv`, `xlsx` ou `ambos`. CSV com `;` e UTF-8 BOM (+ `_resumo.csv`); XLSX com abas
`substantivos` e `resumo_geral`. Cria a pasta se não existir.

## Linha de comando

```bash
python src/extrator_substantivos.py data/entrada -o data/saida --formato ambos \
       --ocr auto --idioma-ocr por --dpi-ocr 300 --modelo pt_core_news_md --lema
```

## Notebook do Colab

Gerado por `tools/build_notebook.py` a partir deste módulo (a seção após `# --- CLI ---` não
vai para o notebook). **Não edite o `.ipynb` à mão**: altere `src/`, rode `pytest` e regenere.

| Campo do formulário | Parâmetro da função |
|---|---|
| `arquivo` | `processar_pasta(arquivo=...)` |
| `modelo` | `carregar_modelo(nome)` |
| `incluir_nomes_proprios` | `classes=("NOUN","PROPN")` ou `("NOUN",)` |
| `usar_forma_de_dicionario` | `usar_lema` |
| `min_caracteres` | `min_caracteres` |
| `motor_pdf` | `motor` |
| `usar_ocr` / `idioma_ocr` / `resolucao_ocr_dpi` | `ocr` / `idioma_ocr` / `dpi_ocr` |
| `formato_saida` | `salvar_resultados(formato=...)` |

Dependências extras do OCR no Colab (instaladas na 1ª célula): `pytesseract`, `pypdfium2` e os
pacotes do sistema `tesseract-ocr` e `tesseract-ocr-por`.

## Testes

`pytest` (31 testes). Os testes de OCR com Tesseract real são ignorados automaticamente quando
o Tesseract ou o idioma `por` não estão instalados; os testes com OCR simulado sempre rodam.
