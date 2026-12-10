# Registro de atividades

Diário do que foi feito, para alimentar os **relatórios de atividades** do projeto.
Uma entrada por atividade, a mais recente no topo. Registra **no mesmo dia** em que a atividade
acontece, incluindo o que não deu certo.

## Modelo de entrada

```markdown
### AAAA-MM-DD — Título curto da atividade
- **Responsável(is):** nome(s)
- **Demanda:** D-XX
- **O que foi feito:** ...
- **Resultado / evidência:** link do commit, PR, arquivo ou print
- **Problemas e decisões:** ...
- **Próximos passos:** ...
```

---

## Entradas
### 2026-11-26 — Modos de busca de termos e de classes gramaticais; novos parâmetros
- **Responsável(is):** Silas Santos
- **Demanda:** D-08, D-09, D-10
- **O que foi feito:** (1) **modo `termos`**: contagem de um ou mais termos por arquivo e por página, com totais e termos de zero ocorrência; (2) **modo `classes`**: extração de qualquer classe gramatical (aceita nomes em português e códigos) com uma lista de termos por classe (abas no XLSX e um CSV por classe); (3) **parâmetros**: novos campos no notebook (`modo`, `classes_gramaticais`, `termos_busca`, `min_frequencia`, `exibir_top_por_classe`, `ocr_min_caracteres` etc.) e linha de comando ampliada (`--modo`, `--classes`, `--termos`, `--termos-arquivo`, `--min-frequencia`, `--top`, `--ocr-min-caracteres`, `--listar-classes` etc.).
- **Resultado / evidência:** 62 testes automatizados passando; notebook executado nos dois modos com PDF nativo e escaneado.
- **Problemas e decisões:** o limite que aciona o OCR (20 caracteres por página) estava fixo no código e fez páginas curtas de texto nativo passarem por OCR; virou parâmetro (`ocr_min_caracteres`). A contagem é por palavra inteira e por página (termo dividido entre páginas não conta); variações como plural precisam ser informadas como termos separados. Os campos `incluir_nomes_proprios` (notebook) e `--sem-proprios` (CLI) foram substituídos por `classes_gramaticais`/`--classes`. O filtro de palavras muito comuns não se aplica a preposições, artigos, pronomes etc., senão a lista dessas classes sairia vazia. O modo `termos` não carrega o spaCy.
- **Próximos passos:** validar no Colab com o spaCy real (listas de verbos/adjetivos) e com PDF real; avaliar contagem por forma de dicionário (casa/casas).

### 2026-11-21 — Finalização do OCR, testes e documentação
- **Responsável(is):** Silas Santos
- **Demanda:** D-06, D-07
- **O que foi feito:** ligação do OCR a `processar_pdf`/`processar_pasta`/CLI; testes do OCR (simulado e com Tesseract real); atualização do notebook (instalação do Tesseract, campos `usar_ocr`, `idioma_ocr`, `resolucao_ocr_dpi`, relatório de páginas com OCR); criação de `DEMANDAS.md`, `RELATORIO_ATIVIDADES.md`, `DOCUMENTACAO_CODIGO.md`, `CHANGELOG.md` e do modelo de Pull Request.
- **Resultado / evidência:** 31 testes automatizados passando; notebook executado ponta a ponta com um PDF nativo e um escaneado na mesma pasta.
- **Problemas e decisões:** OCR com `pypdfium2` (renderização) + `pytesseract` em vez de `pdf2image`, porque o primeiro não exige pacote do sistema (poppler). Padrão `auto`: só as páginas sem texto passam por OCR, para não perder tempo. `processar_pasta` passou a devolver 3 valores (inclui as páginas com OCR). Telefones de remetentes das mensagens foram omitidos da documentação por privacidade.
- **Próximos passos:** validar no Colab com PDF escaneado real e modelo spaCy real; medir tempo do OCR por página; revisar a qualidade dos termos.

### 2026-11-20 — Construção da primeira versão do extrator
- **Responsável(is):** Silas Santos
- **Demanda:** D-01 a D-05
- **O que foi feito:** módulo `src/extrator_substantivos.py` (leitura de PDF, limpeza, POS tagging, consolidação, exportação CSV/XLSX, CLI); gerador do notebook do Colab (`tools/build_notebook.py`) com instalação no topo, Drive e formulários `#@param`; 22 testes iniciais; `README.md`, `docs/GUIA_COLAB.md`, `docs/ARQUITETURA.md`, `.gitignore`, `requirements*.txt`.
- **Resultado / evidência:** pacote `extrator-substantivos-pdf.zip`; testes passando.
- **Problemas e decisões:** spaCy não estava disponível no ambiente de desenvolvimento, então os testes usam um modelo simulado; a integração real fica para validação no Colab. Notebook gerado a partir de `src/` para não duplicar código.
- **Próximos passos:** prever PDFs escaneados (OCR); documentar demandas e atividades.

### 2026-11-17 — Recebimento e definição da abordagem técnica
- **Responsável(is):** Equipe
- **Demanda:** D-01 a D-04
- **O que foi feito:** definição da abordagem (`pypdf`/`pdfplumber` + `spaCy` + filtro `NOUN`/`PROPN`), formato de saída (Excel/CSV) e estrutura do notebook (instalação no topo, Drive, `#@param`).
- **Resultado / evidência:** mensagens do grupo, transcritas em `docs/DEMANDAS.md`.
- **Próximos passos:** construir e documentar o projeto.

---

## Modelo de relatório semanal

```markdown
## Relatório — semana de DD/MM a DD/MM/AAAA
**Objetivo da semana:**
**Atividades concluídas:**
**Em andamento:**
**Dificuldades / riscos:**
**Decisões tomadas:**
**Plano da próxima semana:**
```


## Relatório — semana de 17/11 a 24/11/2026

**Objetivo da semana:** Definir a arquitetura técnica, construir a primeira versão funcional do extrator de substantivos em PDF (incluindo suporte a OCR para documentos escaneados), implementar os testes automatizados e estruturar a documentação e o notebook do Google Colab (demandas D-01 a D-07).

**Atividades concluídas:**
- Definição da abordagem técnica (`pypdf`/`pdfplumber` + `spaCy` com filtro `NOUN`/`PROPN`), formatos de saída (CSV/XLSX) e estrutura do notebook no Colab (D-01 a D-04).
- Desenvolvimento do módulo principal `src/extrator_substantivos.py` (leitura de PDF, limpeza, POS tagging, consolidação, exportação CSV/XLSX e CLI) e do gerador automático do notebook (`tools/build_notebook.py`) (D-01 a D-05).
- Integração do suporte a OCR nas funções `processar_pdf`, `processar_pasta` e na CLI, além da atualização do notebook com instalação do Tesseract, novos parâmetros (`usar_ocr`, `idioma_ocr`, `resolucao_ocr_dpi`) e relatório de páginas processadas com OCR (D-06, D-07).
- Criação e execução da suíte de 31 testes automatizados (incluindo OCR simulado e com Tesseract real) e execução ponta a ponta do notebook com PDFs nativo e escaneado.
- Estruturação da documentação completa do projeto (`README.md`, `docs/GUIA_COLAB.md`, `docs/ARQUITETURA.md`, `DEMANDAS.md`, `RELATORIO_ATIVIDADES.md`, `DOCUMENTACAO_CODIGO.md`, `CHANGELOG.md` e modelo de Pull Request).

**Em andamento:**
- Validação em ambiente real no Google Colab utilizando PDF escaneado real e o modelo real do `spaCy`.
- Medição do tempo de processamento do OCR por página e revisão qualitativa dos termos extraídos.

**Dificuldades / riscos:**
- Indisponibilidade do `spaCy` no ambiente local de desenvolvimento, exigindo o uso de modelos simulados nos testes iniciais e deixando a integração real pendente de validação no Colab.
- Risco de lentidão no processamento em lote caso o OCR seja executado desnecessariamente em páginas que já possuem texto nativo.

**Decisões tomadas:**
- Adoção de `pypdfium2` + `pytesseract` em vez de `pdf2image` para evitar a dependência de pacotes externos do sistema (poppler).
- Implementação do modo padrão `auto` para o OCR, aplicando reconhecimento apenas em páginas sem texto extraível para otimizar o tempo de execução.
- Geração automática do notebook a partir do código-fonte em `src/` (`tools/build_notebook.py`) para evitar duplicação de código.
- Atualização do retorno de `processar_pasta` para 3 valores, passando a contabilizar as páginas processadas via OCR.
- Omissão dos números de telefone dos remetentes das mensagens na documentação por questões de privacidade.

**Plano da próxima semana:**
- Executar e validar o notebook no Google Colab com PDFs escaneados reais e o modelo real do `spaCy`.
- Medir o tempo médio de execução do OCR por página.
- Revisar e avaliar a qualidade dos substantivos extraídos.
- Implementar nova demanda de aumento das classes gramaticais extraidas