# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Versionamento semântico: `MAIOR.MENOR.CORREÇÃO`.

## [Não lançado]
# [0.2.0] - 2026-11-26

### Adicionado
- **Modo `termos`**: conta um ou mais termos por arquivo e por página, com totais; termos sem
  ocorrência aparecem com `0` (D-08). Busca por palavra inteira, sem diferenciar maiúsculas e
  acentos por padrão. Não carrega o spaCy.
- **Modo `classes`** com qualquer classe gramatical (substantivo, verbo, adjetivo, advérbio,
  pronome, preposição...), aceitando nomes em português ou códigos (D-09).
- Lista de termos **por classe**: uma aba por classe no XLSX e um `<nome>_<CLASSE>.csv` por classe (D-09).
- Novos parâmetros (D-10), no notebook e na linha de comando: `modo`, `classes`, `termos`,
  `termos-arquivo`, `min_frequencia`, `top`, `lema`, `minusculas`, `stopwords`,
  `diferenciar_maiusculas`, `considerar_acentos`, `ocr_min_caracteres`, `nome-saida`,
  `listar-classes`.
- Funções: `normalizar_classes`, `extrair_termos`, `separar_termos`, `contar_termos`,
  `contar_termos_pdf`, `contar_termos_pasta`, `tabela_contagem`, `resumo_contagem`,
  `resumo_por_classe`, `filtrar_frequencia`, `salvar_contagem`.
- 62 testes automatizados.

### Alterado
- `extrair_substantivos` passou a se chamar `extrair_termos` (o nome antigo continua como alias).
- Lema e minúsculas agora valem para todas as classes, exceto nomes próprios (antes: só substantivos).
- O filtro de stopwords não se aplica às classes funcionais (preposição, artigo, pronome,
  conjunção, auxiliar, partícula).
- A aba detalhada do XLSX do modo `classes` chama-se `termos`; o arquivo padrão é `termos_por_classe`.
- O limite de caracteres que aciona o OCR no modo `auto` virou parâmetro (`min_caracteres_pagina`).

### Removido
- Campo `incluir_nomes_proprios` do notebook e flag `--sem-proprios` da CLI: use
  `classes_gramaticais` / `--classes` (ex.: `substantivo`, sem `nome próprio`).

## [0.1.0] - 2026-11-29

Primeira versão funcional.

### Adicionado
- Leitura de PDF por página com `pypdf` ou `pdfplumber` (D-01, D-02).
- Limpeza de texto: ligaduras, hifenização e espaços (D-02).
- Identificação de substantivos comuns e próprios com spaCy (D-02).
- Tabela consolidada com frequência e páginas; exportação para CSV e XLSX (D-03).
- Notebook do Colab com instalação no topo, Google Drive e formulários `#@param` (D-04).
- Execução local por linha de comando (D-05).
- **OCR para PDFs escaneados** (Tesseract + `pypdfium2`), com modos `nao`, `auto` e `sempre`,
  idioma e resolução configuráveis e relatório das páginas processadas por OCR (D-06).
- Erros específicos `PDFSemTextoError` e `OCRIndisponivelError`, com instruções de instalação (D-06).
- Documentação: README, guia do Colab, arquitetura, documentação do código, registro de
  demandas e de atividades, guia de commits e modelo de Pull Request (D-05, D-07).
- 31 testes automatizados.

### Observações
- `processar_pdf` devolve `(tabela, paginas_ocr)` e `processar_pasta` devolve
  `(tabela, falhas, ocr_usado)`.
- A integração com os modelos reais do spaCy ainda precisa ser validada no Colab.
