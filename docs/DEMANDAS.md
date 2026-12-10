# Registro de demandas

Histórico de tudo o que foi pedido ao projeto, com origem, status e onde está implementado
(rastreabilidade **demanda → implementação → teste → commit**). Toda demanda nova deve ser
registrada aqui **antes** de ser implementada.

**Status:** `Pendente` · `Em andamento` · `Concluída` · `Concluída (validar no Colab)` · `Cancelada`

## Como registrar uma nova demanda

Copie uma linha da tabela e preencha: próximo ID (`D-XX`), data/hora, quem pediu, descrição
fiel ao que foi pedido (cole o texto original no apêndice se for longo), critérios de aceite e
status. Ao concluir, preencha *Implementação*, *Testes* e o *commit*.

## Demandas

| ID | Data | Origem | Demanda | Critério de aceite | Status |
|---|---|---|---|---|---|
| D-01 | 17/11/202 | Professor Alex | Usar o Google Colab para ler PDFs, localizar e extrair classes gramaticais específicas (substantivos), combinando extração de texto com PLN em Python. | Notebook lê PDFs e devolve substantivos. | Concluída |
| D-02 | 17/11/2026  | Professor Alex | Abordagem definida: (1) `pypdf`/`pdfplumber` para texto; (2) `spaCy` com modelo em português para *POS tagging*; (3) filtrar `NOUN` e `PROPN`. | As três etapas existem e são configuráveis. | Concluída |
| D-03 | 17/11/2026| Professor Alex | Salvar os termos extraídos em planilha (Excel/CSV). | Saída em `.csv` e `.xlsx`. | Concluída |
| D-04 | 17/11/2026 | Professor Alex | Estruturar o notebook para reuso sem trabalho manual: instalação na 1ª célula + *Executar tudo* (`Ctrl+F9`); leitura/gravação direto no Google Drive (conta Google do projeto); formulários `#@param` para nome do arquivo e opções. | Rodar "Executar tudo" gera a saída no Drive sem editar código. | Concluída |
| D-05 | 20/11/2026 | Professor Alex | Entregar a construção, a documentação e os códigos para subir no GitHub, com ideias de mensagens de commit durante o processo. | Repositório pronto. | Concluída |
| D-06 | 20/11/2026 | Professor Alex | Prever PDFs não selecionáveis: usar OCR em textos apresentados como imagem. | PDF escaneado gera substantivos sem passos manuais. | Concluída (validar no Colab) |
| D-07 | 20/11/2026 | Professor Alex | Documentar as demandas passadas e registrar as atividades realizadas, tanto para os **relatórios de atividades** quanto para a **documentação dos códigos** (implementações). | `DEMANDAS.md`, `RELATORIO_ATIVIDADES.md` e `DOCUMENTACAO_CODIGO.md` existem e são mantidos a cada mudança. | Concluída (manutenção contínua) |
| D-08 | 26/11/2026| Professor Alex | Modo de **busca de termos**: entrar com um ou mais termos e retornar a quantidade encontrada no arquivo. | Informar termos e receber a contagem por arquivo (e total), incluindo termos com zero ocorrências. | Concluída |
| D-09 | 26/11/2026| Professor Alex | Modo de **classes gramaticais**: entrar com uma ou mais classes gramaticais e retornar a lista dos termos associados a cada classe pedida. | Informar classes (ex.: substantivo, verbo) e receber uma lista de termos por classe. | Concluída (validar no Colab) |
| D-10 | 26/11/2026| Professor Alex | Incrementar a parte dos **parâmetros**, inclusive no Python local. | Todos os parâmetros disponíveis no notebook (formulário) e na linha de comando. | Concluída |

## Rastreabilidade

| Demanda | Implementação (`src/extrator_classes_gramaticais.py`) | Testes (`tests/test_extrator.py`) 
|---|---|---|---|
| D-01, D-02 | `extrair_texto_pdf`, `limpar_texto`, `carregar_modelo`, `extrair_substantivos` | leitura de PDF, filtros de classe, lematização |
| D-03 | `consolidar`, `resumo_geral`, `salvar_resultados` | consolidação, CSV, XLSX |
| D-04 | `tools/build_notebook.py` → `notebooks/extrator_classes_gramaticais.ipynb`; `processar_pasta` | execução do notebook ponta a ponta (manual) | 
| D-05 | repositório completo, `README.md`, `docs/` | — |
| D-06 | `verificar_ocr`, `ocr_pdf`, `extrair_paginas`, `OCRIndisponivelError`; parâmetros `ocr`, `idioma_ocr`, `dpi_ocr` | `test_ocr_*` (simulado e com Tesseract real) |
| D-07 | `docs/DEMANDAS.md`, `docs/RELATORIO_ATIVIDADES.md`, `docs/DOCUMENTACAO_CODIGO.md`, `CHANGELOG.md`| — |
| D-08 | `separar_termos`, `contar_termos`, `tabela_contagem`, `contar_termos_pdf`, `contar_termos_pasta`, `resumo_contagem`, `salvar_contagem` | `test_contar_*`, `test_tabela_contagem_*`, `test_cli_modo_termos_*` | `feat(termos)` |
| D-09 | `normalizar_classes`, `extrair_termos`, `resumo_por_classe`, `filtrar_frequencia`, `salvar_resultados(por_classe=True)` | `test_normalizar_classes_*`, `test_extrair_*`, `test_salvar_por_classe_*`, `test_cli_modo_classes_*` | `feat(classes)` |
| D-10 | campos `#@param` do notebook (`tools/build_notebook.py`), `_criar_parser`/`main` (CLI), `min_caracteres_pagina` | `test_cli_*`, `test_limite_de_caracteres_*`; execução do notebook nos dois modos | `feat(colab)`, `feat(cli)` |

## Pendências de validação

- [ ] D-06: rodar o notebook no Colab com um PDF escaneado real (em português) e conferir a qualidade do OCR e do *tagger* do spaCy.
- [ ] D-01 a D-04: rodar uma vez no Colab com o modelo `pt_core_news_sm` real (a validação automatizada usou um modelo simulado).
