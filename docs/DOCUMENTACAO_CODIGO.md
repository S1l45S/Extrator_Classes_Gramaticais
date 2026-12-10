# Documentação do código (implementações)

Referência de tudo o que está implementado em `src/extrator_classes_gramaticais.py`. A
visão geral e as decisões de projeto estão em [`ARQUITETURA.md`](ARQUITETURA.md).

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
| `MODOS` | `("classes", "termos")`: os dois modos de uso |
| `CLASSES_VALIDAS` | códigos UPOS aceitos: `ADJ, ADP, ADV, AUX, CCONJ, DET, INTJ, NOUN, NUM, PART, PRON, PROPN, SCONJ, VERB` |
| `CLASSES_FUNCIONAIS` | `ADP, AUX, CCONJ, DET, PART, PRON, SCONJ`: o filtro de stopwords não se aplica a elas |
| `APELIDOS_CLASSE` | nomes em português → códigos (`substantivo`, `verbo`, `nome próprio`, `conjunção`...) |
| `COLUNAS_CONTAGEM` | colunas da tabela do modo `termos`: `arquivo, termo, ocorrencias, paginas` |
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

### `normalizar_classes(entrada) -> tuple[str, ...]`
Converte classes em códigos UPOS. Aceita códigos (`NOUN`, `verb`) ou nomes em português, com ou
sem acento, singular ou plural; uma string pode listar várias separadas por `,` ou `;`.
`conjunção` vale para `CCONJ` e `SCONJ`. Levanta `ValueError` para classe desconhecida (a
mensagem lista as válidas) ou lista vazia.

```python
normalizar_classes("substantivo, verbos, nome próprio")   # ('NOUN', 'VERB', 'PROPN')
```

### `extrair_termos(paginas, nlp, classes, usar_lema, minusculas, min_caracteres, ignorar_stopwords) -> list[dict]`
Um registro `{pagina, termo, classe}` por ocorrência das **classes pedidas** (qualquer uma de
`CLASSES_VALIDAS`). Ignora tokens não alfabéticos, termos curtos e stopwords (opcional; não vale
para `CLASSES_FUNCIONAIS`). `usar_lema` e `minusculas` valem para todas as classes **exceto
`PROPN`**, que mantém a grafia. `extrair_substantivos` é o nome antigo (alias).

## Tabela e orquestração

### `consolidar(registros, arquivo) -> DataFrame`
Agrupa por `(termo, classe)`; calcula `frequencia` e `paginas` (ex.: `"1, 3, 5"`). Ordena por
frequência decrescente e depois alfabeticamente.

### `processar_pdf(caminho, nlp, motor, ocr, idioma_ocr, dpi_ocr, min_caracteres_pagina, **opcoes) -> (DataFrame, paginas_ocr)`
Pipeline do modo `classes` para um PDF. `**opcoes` vai para `extrair_termos` (`classes`, `usar_lema`...).
Levanta `PDFSemTextoError` se nada for obtido.

### `listar_pdfs(pasta) -> list[Path]`
PDFs da pasta (sem recursão, extensão não sensível a maiúsculas), em ordem alfabética.

### `processar_pasta(pasta_entrada, nlp, arquivo="todos", motor, **opcoes) -> (DataFrame, falhas, ocr_usado)`
Processa um PDF ou todos. Falhas **não interrompem** os demais:
`falhas = [(arquivo, motivo)]`; `ocr_usado = {arquivo: [páginas]}`.
Levanta `FileNotFoundError` se o `arquivo` pedido não existir.

## Contagem de termos (modo `termos`)

### `separar_termos(texto) -> list[str]`
Transforma a entrada em termos únicos, mantendo a ordem. String: separada por `;`, vírgula ou
quebra de linha. Lista: cada item é um termo (pode ter espaços e vírgulas). Duplicados
(ignorando maiúsculas) são removidos.

### `contar_termos(paginas, termos, diferenciar_maiusculas=False, ignorar_acentos=True) -> dict`
Conta cada termo em cada página e devolve `{termo: {pagina: ocorrencias}}` (só páginas com
ocorrência). Regras:

- busca por **palavra inteira**: `casa` não conta em `casas` nem em `brasa`;
- termos de várias palavras (`vigilância sanitária`) ignoram quebras de linha e espaços extras;
- palavras hifenizadas no fim da linha são reunidas antes (`limpar_texto`);
- **por página**: termo dividido entre duas páginas não é contado;
- variações (plural, conjugação) devem ser informadas como termos separados.

Levanta `ValueError` se nenhum termo for informado.

### `tabela_contagem(resultado, arquivo) -> DataFrame`
Uma linha por termo: `arquivo, termo, ocorrencias, paginas` (ex.: `"1 (2x), 3 (1x)"`).
Termos sem ocorrência aparecem com `0`.

### `contar_termos_pdf(caminho, termos, motor, ocr, idioma_ocr, dpi_ocr, diferenciar_maiusculas, ignorar_acentos, min_caracteres_pagina) -> (DataFrame, paginas_ocr)`
Contagem em um PDF, com OCR conforme o modo. Não usa spaCy.

### `contar_termos_pasta(pasta, termos, arquivo="todos", motor, **opcoes) -> (DataFrame, falhas, ocr_usado)`
Um PDF ou todos da pasta; mesmo tratamento de falhas de `processar_pasta`. Os termos são
validados **antes** de processar qualquer arquivo.

### `resumo_contagem(df) -> DataFrame`
Totais por termo na ordem informada: `ocorrencias_total`, `arquivos_com_ocorrencia`,
`arquivos_analisados`.

## Saída

### `resumo_geral(df) -> DataFrame`
Soma a frequência por `(termo, classe)` entre arquivos e conta em quantos arquivos aparece.

### `resumo_por_classe(df) -> dict[str, DataFrame]`
Lista de termos de **cada classe**: `{classe: tabela(termo, frequencia, arquivos)}`, do mais para o
menos frequente.

### `filtrar_frequencia(df, minimo=1) -> DataFrame`
Mantém só termos com `frequencia >= minimo` (valor **por arquivo**).

### `salvar_resultados(df, pasta_saida, nome_base="substantivos", formato="csv", por_classe=False, nome_aba="substantivos") -> list[Path]`
Grava o resultado do modo `classes`. `formato`: `csv`, `xlsx` ou `ambos`. CSV com `;` e UTF-8 BOM
(+ `_resumo.csv`); XLSX com as abas `<nome_aba>` e `resumo_geral`. Com `por_classe=True`, grava
também uma lista por classe: uma aba por classe no XLSX e `<nome_base>_<CLASSE>.csv` no CSV.

### `salvar_contagem(df, pasta_saida, nome_base="contagem_termos", formato="csv") -> list[Path]`
Grava o resultado do modo `termos`: `<nome>.csv` + `<nome>_resumo.csv`; XLSX com abas
`contagem` e `resumo`.

## Linha de comando

```bash
python src/extrator_classes_gramaticais.py --help
python src/extrator_classes_gramaticais.py --listar-classes

# modo classes (padrão): termos de cada classe
python src/extrator_classes_gramaticais.py data/entrada --classes substantivo verbo adjetivo --lema --min-frequencia 3

# modo termos: contagem
python src/extrator_classes_gramaticais.py data/entrada --modo termos --termos saúde "vigilância sanitária"
```

| Grupo | Flags |
|---|---|
| Geral | `entrada`, `-o/--saida`, `--nome-saida`, `--formato`, `--modo`, `--listar-classes` |
| Modo `classes` | `--classes`, `--modelo`, `--lema`, `--sem-minusculas`, `--incluir-stopwords`, `--min-caracteres`, `--min-frequencia`, `--top` |
| Modo `termos` | `--termos`, `--termos-arquivo`, `--diferenciar-maiusculas`, `--considerar-acentos` |
| Leitura e OCR | `--motor`, `--ocr`, `--idioma-ocr`, `--dpi-ocr`, `--ocr-min-caracteres` |

O modo `termos` exige `--termos` e/ou `--termos-arquivo` (erro claro se faltar). Classes inválidas
geram erro com a lista das aceitas. Códigos de saída: `0` sucesso, `1` nada encontrado.
Nomes de saída padrão: `termos_por_classe` / `<pdf>` (modo `classes`) e `contagem_termos` /
`<pdf>_contagem` (modo `termos`).

## Notebook do Colab

Gerado por `tools/build_notebook.py` a partir deste módulo (a seção após `# --- CLI ---` não
vai para o notebook). **Não edite o `.ipynb` à mão**: altere `src/`, rode `pytest` e regenere.

| Campo do formulário | Parâmetro da função / flag da CLI |
|---|---|
| `arquivo` | `arquivo=` de `processar_pasta` / `contar_termos_pasta` |
| `modo` | escolhe entre `processar_pasta` (`classes`) e `contar_termos_pasta` (`termos`) · `--modo` |
| `classes_gramaticais` | `classes=` (via `normalizar_classes`) · `--classes` |
| `modelo` | `carregar_modelo(nome)` · `--modelo` |
| `usar_forma_de_dicionario` | `usar_lema` · `--lema` |
| `converter_para_minusculas` | `minusculas` · `--sem-minusculas` |
| `incluir_palavras_muito_comuns` | `ignorar_stopwords` (invertido) · `--incluir-stopwords` |
| `min_caracteres` | `min_caracteres` · `--min-caracteres` |
| `min_frequencia` | `filtrar_frequencia(df, minimo)` · `--min-frequencia` |
| `exibir_top_por_classe` | `tabela.head(n)` na prévia · `--top` |
| `termos_busca` | `separar_termos(texto)` → `termos=` · `--termos`, `--termos-arquivo` |
| `diferenciar_maiusculas` / `considerar_acentos` | `diferenciar_maiusculas` / `ignorar_acentos` (invertido) |
| `motor_pdf` | `motor` · `--motor` |
| `usar_ocr` / `idioma_ocr` / `resolucao_ocr_dpi` / `ocr_min_caracteres` | `ocr` / `idioma_ocr` / `dpi_ocr` / `min_caracteres_pagina` |
| `formato_saida` | `salvar_resultados` / `salvar_contagem(formato=...)` · `--formato` |

Dependências extras do OCR no Colab (instaladas na 1ª célula): `pytesseract`, `pypdfium2` e os
pacotes do sistema `tesseract-ocr` e `tesseract-ocr-por`.

## Testes

`pytest` (62 testes). Os testes de OCR com Tesseract real são ignorados automaticamente quando
o Tesseract ou o idioma `por` não estão instalados; os testes com OCR simulado sempre rodam.
