# Guia do Google Colab

Passo a passo para quem vai **rodar** o notebook, sem precisar mexer em código.

## 1. Preparação única

1. **Conta Google do projeto.** Crie (ou use) uma conta Google compartilhada pela equipe.
   Dica: compartilhe a pasta do Drive com os integrantes em vez de compartilhar a senha.
2. No Google Drive, crie esta estrutura:

   ```
   Meu Drive/
   └── ExtratorClasses/
       ├── entrada/   ← coloque os PDFs aqui
       └── saida/     ← os resultados são salvos aqui
   ```

   Se as pastas não existirem, o notebook as cria na primeira execução.
3. Abra o notebook: no GitHub, clique no botão **Open in Colab** do README, ou acesse
   <https://colab.research.google.com> → **GitHub** → cole a URL do repositório.

## 2. Rodando

1. Suba os PDFs na pasta `entrada`.
2. Na célula **3. Parâmetros**, ajuste os campos (são formulários, não precisa editar código):
   - `arquivo`: `todos` ou o nome exato de um PDF (`relatorio.pdf`).
   - `modelo`: `pt_core_news_sm` é rápido; `lg` é mais preciso e mais lento.
   - `modo`: escolha **`classes`** (lista os termos de cada classe gramatical) ou **`termos`**
     (conta quantas vezes cada termo aparece). Veja a seção 2b.
   - Forma de dicionário, minúsculas, tamanho mínimo e frequência mínima refinam a lista (modo `classes`).
   - `usar_ocr`: deixe `auto` (lê por OCR só as páginas que são imagem). Use `sempre` se o
     texto extraído de um PDF vier errado, e `nao` para desligar o OCR.
   - `idioma_ocr`: `por` (português); use `por+eng` para documentos com inglês misturado.
3. Menu **Ambiente de execução → Executar tudo** (atalho `Ctrl + F9`).
4. Na primeira execução o Colab pede **permissão de acesso ao Drive**: clique em
   *Conectar ao Google Drive* e autorize com a conta do projeto.
5. Ao final, abra `ExtratorSubstantivos/saida`:
   - modo `classes`: `termos_por_classe.csv`/`.xlsx` (uma aba por classe) e um CSV por classe;
   - modo `termos`: `contagem_termos.csv`/`.xlsx` e `contagem_termos_resumo.csv`.

   Os CSV usam separador `;` e abrem direto no Excel em português.

## 2b. Os dois modos

**Modo `classes`: listar termos por classe gramatical**

1. `modo = classes`.
2. Em `classes_gramaticais`, escreva as classes separadas por vírgula, em português:
   `substantivo, verbo, adjetivo`. Outros exemplos: `nome próprio`, `advérbio`, `pronome`,
   `preposição`. (Também vale usar os códigos: `NOUN, VERB, ADJ`.)
3. Opcional: `min_frequencia` (esconde termos raros) e `exibir_top_por_classe` (quantos mostrar na tela).
4. Resultado em `saida/`: `termos_por_classe.csv`/`.xlsx` (com **uma aba por classe**), um
   `termos_por_classe_<CLASSE>.csv` para cada classe e `termos_por_classe_resumo.csv`.

**Modo `termos`: contar termos**

1. `modo = termos`.
2. Em `termos_busca`, escreva os termos separados por `;`: `saúde; vigilância sanitária; SUS`.
3. Por padrão a busca ignora maiúsculas e acentos (`saude` acha `Saúde`); marque
   `diferenciar_maiusculas` ou `considerar_acentos` para ser estrito.
4. Resultado: a tela mostra o **total por termo** e o **detalhe por arquivo e página**. Em `saida/`:
   `contagem_termos.csv`/`.xlsx` e `contagem_termos_resumo.csv`. Termos que não aparecem saem com `0`.

Observações da contagem: é por **palavra inteira** (`casa` não conta `casas`; informe as
variações como termos separados) e **página a página** (termo dividido entre duas páginas não conta).

## 3. Rodando novamente em outro dia

O ambiente do Colab é descartado após algum tempo de inatividade, por isso a **primeira
célula reinstala as bibliotecas** a cada sessão. Basta repetir **Executar tudo**; leva
cerca de 1 a 2 minutos a mais na primeira vez do dia (instalação do Tesseract e das bibliotecas
+ download do modelo do spaCy).

## 4. Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| "Nenhum PDF encontrado em..." | PDFs na pasta errada | Mova para `ExtratorSubstantivos/entrada` |
| `[ocr] arquivo.pdf: páginas 1, 2` | Informativo: essas páginas eram imagem e foram lidas por OCR | Nada a fazer; confira a qualidade dos termos |
| `[aviso] ... nenhum texto reconhecido, nem por OCR` | Imagem ilegível, em branco ou de baixa resolução | Aumente `resolucao_ocr_dpi` ou use um escaneamento melhor |
| `[aviso] ... Tesseract não está instalado` | A 1ª célula não terminou ou falhou | Reexecute a célula 1 e depois **Executar tudo** |
| OCR muito lento | PDF grande ou resolução alta | Reduza `resolucao_ocr_dpi` para 200 ou processe um arquivo por vez |
| `Classe(s) desconhecida(s): ...` | Nome de classe digitado errado | Use as classes listadas na mensagem (ex.: `substantivo, verbo`) |
| `Modo 'termos': preencha o campo 'termos_busca'` | Campo de termos vazio | Digite os termos separados por `;` |
| Termo existe no PDF mas a contagem é 0 | Variação (plural/conjugação), termo dividido entre páginas ou PDF com texto ruim | Informe as variações; tente `usar_ocr = sempre` |
| Página curta de texto normal foi lida por OCR | Tem menos caracteres que `ocr_min_caracteres` | Reduza `ocr_min_caracteres` |
| `FileNotFoundError: Arquivo não encontrado` | Nome em `arquivo` errado | Conferir nome exato, incluindo `.pdf` |
| Erro ao montar o Drive | Permissão negada | Reexecutar a célula 2 e autorizar com a conta certa |
| Palavras coladas/embaralhadas | PDF com colunas ou tabelas | Trocar `motor_pdf` para `pdfplumber` |
| Muitos termos estranhos | Modelo `sm` é menos preciso | Usar `pt_core_news_lg` e aumentar `min_caracteres` |
| `OSError` ao carregar o modelo | Download interrompido | Rodar novamente a célula 5 |

## 5. Salvando o notebook no GitHub (para a equipe)

No Colab: **Arquivo → Salvar uma cópia no GitHub**. Atenção: o notebook oficial é gerado
por `tools/build_notebook.py`; alterações de lógica devem ser feitas em
`src/extrator_classes_gramaticais.py` (veja `README.md`). Salvar diretamente do Colab é adequado
apenas para ajustes de texto/parâmetros padrão.
