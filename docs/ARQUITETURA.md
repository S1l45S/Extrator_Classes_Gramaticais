# Arquitetura e decisões técnicas

## Visão geral

```
PDF(s) no Drive
   │  extrair_texto_pdf()        pypdf | pdfplumber → lista de textos por página
   │  extrair_paginas()          páginas sem texto → ocr_pdf() (pypdfium2 + Tesseract)
   ▼
limpar_texto()                   ligaduras, hifenização, espaços
   │
   ├──────────── modo CLASSES ────────────┐      ┌──────────── modo TERMOS ─────────────┐
   ▼                                      │      ▼                                      │
extrair_termos()   spaCy (POS tagging):   │   contar_termos()   busca por palavra       │
 token.pos_ ∈ classes pedidas             │    inteira, por página (sem spaCy)          │
   ▼                                      │      ▼                                      │
consolidar()  frequência e páginas        │   tabela_contagem()  ocorrências e páginas  │
 por (termo, classe)                      │      ▼                                      │
   ▼                                      │   salvar_contagem()   CSV / XLSX            │
salvar_resultados()  CSV / XLSX           │      │                                      │
 (+ uma lista por classe)                 │      │                                      │
   └──────────────────┬───────────────────┘      └───────────────────┬──────────────────┘
                      ▼                                              ▼
                 Drive/saida                                    Drive/saida
```

Orquestração: `processar_pdf`/`processar_pasta` (modo `classes`) e `contar_termos_pdf`/`contar_termos_pasta` (modo `termos`); ambos os modos de pasta isolam falhas por arquivo.

## Decisões

| Decisão | Motivo |
|---|---|
| **Um único módulo (`src/`) e notebook gerado** | Evita duplicar código entre notebook e testes; o que é testado é exatamente o que roda no Colab. |
| **Dois modos sobre o mesmo leitor de PDF** | `classes` (spaCy) e `termos` (busca) compartilham leitura, OCR, tratamento de falhas e saída; só a etapa do meio muda. |
| **Modo `termos` sem spaCy** | Contar termos informados é uma busca de texto; dispensar o modelo deixa a execução rápida e sem download. |
| **Busca por palavra inteira, por página** | Evita falsos positivos (`casa` em `brasa`) e permite informar as páginas; o custo é não contar termo dividido entre páginas. |
| **Acentos e caixa ignorados por padrão na busca** | Quem digita `saude` espera achar `Saúde`; ambos configuráveis. |
| **Classes por nome em português** | A equipe pensa em "substantivo/verbo", não em `NOUN/VERB`; `normalizar_classes` aceita os dois e dá erro claro. |
| **Stopwords não filtram classes funcionais** | Preposições, artigos etc. são quase só stopwords; filtrá-las deixaria a lista vazia. |
| **Mesmos parâmetros no notebook e na CLI** | Quem usa o Python local tem as mesmas opções do formulário (tabela em `README.md`). |
| **OCR por página, no modo `auto`** | PDFs mistos (parte texto, parte imagem) só pagam o custo do OCR onde é preciso. `sempre` e `nao` existem para os casos extremos. |
| **`pypdfium2` + `pytesseract`** | `pypdfium2` renderiza páginas sem pacote do sistema (no Colab só o Tesseract precisa de `apt`). |
| **OCR indisponível não derruba o lote** | O erro (`OCRIndisponivelError`) vira aviso daquele PDF, com o comando de instalação. |
| **`pypdf` como padrão, `pdfplumber` opcional** | `pypdf` é leve e rápido; `pdfplumber` lida melhor com colunas/tabelas. O usuário escolhe pelo formulário. |
| **Texto processado por página** | Permite registrar em quais páginas cada termo aparece e evita estourar o limite de tamanho de texto do spaCy. |
| **Parser e NER desligados** | Só é preciso POS tagging e lema; fica mais rápido e usa menos memória. |
| **Lema e minúsculas só para `NOUN`** | Nomes próprios perdem informação se forem minusculizados; mantêm a grafia original. |
| **`is_alpha` + `min_caracteres` + stopwords** | Remove números, pontuação, siglas de uma letra e ruído comum do *tagger*. |
| **CSV com `;` e UTF-8 BOM** | Abre corretamente (acentos e colunas) no Excel configurado em português. |
| **Falha de um PDF não interrompe os demais** | PDFs escaneados, corrompidos ou protegidos são listados como aviso ao final. |
| **Modelo carregado com auto-download** | O usuário só escolhe o nome no formulário; `carregar_modelo` baixa se faltar. |
| **Modelo simulado nos testes** | Testes rápidos e determinísticos, sem baixar centenas de MB. |

## Contrato das funções principais

| Função | Entrada | Saída |
|---|---|---|
| `extrair_texto_pdf(caminho, motor)` | caminho do PDF | `list[str]`, um item por página |
| `normalizar_classes(entrada)` | nomes/códigos de classes | tupla de códigos UPOS |
| `extrair_termos(paginas, nlp, classes, ...)` | textos + `nlp` + classes | `list[dict]` com `pagina`, `termo`, `classe` |
| `contar_termos(paginas, termos, ...)` | textos + termos | `{termo: {pagina: n}}` |
| `contar_termos_pasta(pasta, termos, ...)` | pasta + termos | `(DataFrame, falhas, ocr_usado)` |
| `resumo_por_classe(df)` | tabela do modo `classes` | `{classe: DataFrame}` |
| `extrair_paginas(caminho, motor, ocr, ...)` | PDF | `(textos, paginas_com_ocr)` |
| `ocr_pdf(caminho, paginas, idioma, dpi)` | PDF + índices | `{indice: texto}` |
| `limpar_texto(texto)` | texto bruto | texto normalizado |
| `carregar_modelo(nome)` | nome do modelo spaCy | objeto `nlp` |
| `consolidar(registros, arquivo)` | registros | `DataFrame` (colunas em `COLUNAS`) |
| `processar_pdf(caminho, nlp, ...)` | PDF | `(DataFrame, paginas_ocr)`; levanta `PDFSemTextoError` |
| `processar_pasta(pasta, nlp, arquivo, ...)` | pasta | `(DataFrame, falhas, ocr_usado)` |
| `resumo_geral(df)` | tabela | soma por termo entre arquivos |
| `salvar_resultados(df, pasta, nome, formato)` | tabela | lista de caminhos criados |

## Limitações e evoluções possíveis

- **Contagem por forma de dicionário** (`casa` também conta `casas`) usando o lema do spaCy.
- **Contagem entre páginas** (termos que atravessam a quebra de página).
- **Pré-processamento de imagem** (binarização, correção de inclinação) para melhorar o OCR de digitalizações ruins.
- **Paralelizar o OCR** por página para PDFs grandes.
- **Lista de exclusão** personalizada (termos irrelevantes: "página", "figura", cabeçalhos repetidos).
- **Remoção de cabeçalho/rodapé** repetido em todas as páginas.
- **Nuvem de palavras / gráfico** dos termos mais frequentes na célula de prévia.
- **Extração de outras classes** (verbos, adjetivos): bastaria passar `classes=("VERB",)`;
  a função já aceita qualquer etiqueta POS do spaCy (Universal Dependencies).
- **Cache do modelo no Drive** para acelerar a primeira célula de cada sessão.

## Testes

`pytest` cobre: limpeza de texto, filtros de classe, lematização, consolidação, leitura de PDF
real com os dois motores (PDFs gerados com `reportlab`), os modos de OCR (simulado e com Tesseract
real sobre um PDF só de imagem), PDF sem texto/corrompido, processamento de pasta e exportação
CSV/XLSX. Referência detalhada das funções: [`DOCUMENTACAO_CODIGO.md`](DOCUMENTACAO_CODIGO.md). A integração com os modelos reais do spaCy é validada rodando o
notebook no Colab com um PDF de exemplo.
