# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Versionamento semântico: `MAIOR.MENOR.CORREÇÃO`.

## [Não lançado]

## [0.1.1] - 2026-11-29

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
