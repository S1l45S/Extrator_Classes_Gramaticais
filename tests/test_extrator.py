"""Testes da lógica de extração.

O spaCy é substituído por um "modelo falso" (dicionário palavra -> classe),
o que mantém os testes rápidos e sem download de modelo. A integração real
com ``pt_core_news_*`` é validada no próprio Colab.
"""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

import extrator_substantivos as ex

# ---------------------------------------------------------------- modelo falso
POS = {
    "casa": "NOUN", "casas": "NOUN", "gato": "NOUN", "informação": "NOUN",
    "saúde": "NOUN", "Brasil": "PROPN", "Aracaju": "PROPN", "a": "DET",
    "de": "ADP", "é": "AUX", "bonita": "ADJ", "x": "NOUN", "123": "NUM",
    "da": "ADP",
}
LEMAS = {"casas": "casa"}
STOP = {"a", "de", "é", "da"}


@dataclass
class FakeToken:
    text: str

    @property
    def pos_(self):
        return POS.get(self.text, "X")

    @property
    def lemma_(self):
        return LEMAS.get(self.text, self.text)

    @property
    def is_alpha(self):
        return self.text.isalpha()

    @property
    def is_stop(self):
        return self.text in STOP


class FakeNLP:
    def pipe(self, textos, batch_size=8):
        for t in textos:
            yield [FakeToken(w) for w in t.split()]


@pytest.fixture
def nlp():
    return FakeNLP()


def criar_pdf(caminho: Path, paginas: list[str]) -> Path:
    c = canvas.Canvas(str(caminho), pagesize=A4)
    for texto in paginas:
        y = 800
        for linha in texto.split("\n"):
            c.drawString(60, y, linha)
            y -= 18
        c.showPage()
    c.save()
    return caminho


# ---------------------------------------------------------------- limpar_texto
def test_limpar_texto_junta_hifenizacao_e_espacos():
    assert ex.limpar_texto("informa-\nção   da\n saúde") == "informação da saúde"


def test_limpar_texto_troca_ligaduras_e_remove_nulos():
    assert ex.limpar_texto("ﬁnal\x00 ﬂuxo") == "final fluxo"


# ------------------------------------------------------- extrair_substantivos
def test_filtra_apenas_substantivos(nlp):
    regs = ex.extrair_substantivos(["a casa de Aracaju é bonita"], nlp)
    assert [(r["termo"], r["classe"]) for r in regs] == [
        ("casa", "NOUN"),
        ("Aracaju", "PROPN"),
    ]


def test_ignora_numeros_e_termos_curtos(nlp):
    regs = ex.extrair_substantivos(["x 123 casa"], nlp, min_caracteres=2)
    assert [r["termo"] for r in regs] == ["casa"]


def test_somente_noun_quando_proprios_desligados(nlp):
    regs = ex.extrair_substantivos(["gato Brasil"], nlp, classes=("NOUN",))
    assert [r["termo"] for r in regs] == ["gato"]


def test_lema_aplica_so_em_substantivo_comum(nlp):
    regs = ex.extrair_substantivos(["casas Brasil"], nlp, usar_lema=True)
    assert [r["termo"] for r in regs] == ["casa", "Brasil"]


def test_minusculas_preserva_nome_proprio(nlp):
    regs = ex.extrair_substantivos(["Brasil"], nlp, minusculas=True)
    assert regs[0]["termo"] == "Brasil"


def test_registra_numero_da_pagina(nlp):
    regs = ex.extrair_substantivos(["gato", "casa"], nlp)
    assert [(r["termo"], r["pagina"]) for r in regs] == [("gato", 1), ("casa", 2)]


# ----------------------------------------------------------------- consolidar
def test_consolidar_conta_frequencia_e_paginas():
    regs = [
        {"pagina": 1, "termo": "casa", "classe": "NOUN"},
        {"pagina": 3, "termo": "casa", "classe": "NOUN"},
        {"pagina": 3, "termo": "casa", "classe": "NOUN"},
        {"pagina": 2, "termo": "gato", "classe": "NOUN"},
    ]
    df = ex.consolidar(regs, "a.pdf")
    assert list(df.columns) == ex.COLUNAS
    assert df.iloc[0].to_dict() == {
        "arquivo": "a.pdf", "termo": "casa", "classe": "NOUN",
        "frequencia": 3, "paginas": "1, 3",
    }
    assert df.iloc[1]["termo"] == "gato"


def test_consolidar_vazio_mantem_colunas():
    df = ex.consolidar([], "a.pdf")
    assert df.empty and list(df.columns) == ex.COLUNAS


# ------------------------------------------------------------------ PDF real
@pytest.mark.parametrize("motor", ex.MOTORES_PDF)
def test_extrair_texto_pdf_por_pagina(tmp_path, motor):
    pdf = criar_pdf(tmp_path / "t.pdf", ["gato casa", "Brasil"])
    paginas = ex.extrair_texto_pdf(pdf, motor=motor)
    assert len(paginas) == 2
    assert "gato" in paginas[0] and "Brasil" in paginas[1]


def test_motor_invalido(tmp_path):
    with pytest.raises(ValueError):
        ex.extrair_texto_pdf(tmp_path / "x.pdf", motor="foo")


def test_processar_pdf_ponta_a_ponta(tmp_path, nlp):
    pdf = criar_pdf(tmp_path / "doc.pdf", ["a casa de Aracaju", "casa gato"])
    df, paginas_ocr = ex.processar_pdf(pdf, nlp, ocr="nao")
    assert paginas_ocr == []
    freq = dict(zip(df["termo"], df["frequencia"]))
    assert freq == {"casa": 2, "Aracaju": 1, "gato": 1}
    assert set(df["arquivo"]) == {"doc.pdf"}


def test_pdf_sem_texto_levanta_erro(tmp_path, nlp):
    pdf = criar_pdf(tmp_path / "vazio.pdf", [""])
    with pytest.raises(ex.PDFSemTextoError):
        ex.processar_pdf(pdf, nlp, ocr="nao")


# --------------------------------------------------------------------- pasta
def test_processar_pasta_isola_falhas(tmp_path, nlp):
    criar_pdf(tmp_path / "a.pdf", ["casa"])
    criar_pdf(tmp_path / "vazio.pdf", [""])
    (tmp_path / "quebrado.pdf").write_bytes(b"isto nao e um pdf")
    (tmp_path / "ignorar.txt").write_text("casa")

    df, falhas, ocr_usado = ex.processar_pasta(tmp_path, nlp, ocr="nao")
    assert ocr_usado == {}
    assert set(df["arquivo"]) == {"a.pdf"}
    assert {nome for nome, _ in falhas} == {"vazio.pdf", "quebrado.pdf"}


def test_processar_pasta_arquivo_unico_e_inexistente(tmp_path, nlp):
    criar_pdf(tmp_path / "a.pdf", ["casa"])
    criar_pdf(tmp_path / "b.pdf", ["gato"])
    df, _, _ = ex.processar_pasta(tmp_path, nlp, arquivo="b.pdf", ocr="nao")
    assert set(df["termo"]) == {"gato"}
    with pytest.raises(FileNotFoundError):
        ex.processar_pasta(tmp_path, nlp, arquivo="nao_existe.pdf", ocr="nao")


def test_listar_pdfs_aceita_extensao_maiuscula(tmp_path):
    (tmp_path / "A.PDF").write_bytes(b"")
    (tmp_path / "b.txt").write_bytes(b"")
    assert [p.name for p in ex.listar_pdfs(tmp_path)] == ["A.PDF"]


# --------------------------------------------------------------------- saída
def df_exemplo():
    return pd.DataFrame(
        [
            ["a.pdf", "casa", "NOUN", 3, "1, 2"],
            ["b.pdf", "casa", "NOUN", 2, "1"],
            ["b.pdf", "saúde", "NOUN", 1, "4"],
        ],
        columns=ex.COLUNAS,
    )


def test_resumo_geral_soma_entre_arquivos():
    r = ex.resumo_geral(df_exemplo())
    assert r.iloc[0].to_dict() == {
        "termo": "casa", "classe": "NOUN", "frequencia": 5, "arquivos": 2,
    }


def test_salvar_csv_abre_com_acentos(tmp_path):
    criados = ex.salvar_resultados(df_exemplo(), tmp_path, "saida", "csv")
    assert {p.name for p in criados} == {"saida.csv", "saida_resumo.csv"}
    lido = pd.read_csv(tmp_path / "saida.csv", sep=";", encoding="utf-8-sig")
    assert "saúde" in set(lido["termo"])


def test_salvar_xlsx_tem_duas_abas(tmp_path):
    ex.salvar_resultados(df_exemplo(), tmp_path, "saida", "xlsx")
    abas = pd.read_excel(tmp_path / "saida.xlsx", sheet_name=None)
    assert set(abas) == {"substantivos", "resumo_geral"}


def test_salvar_formato_invalido(tmp_path):
    with pytest.raises(ValueError):
        ex.salvar_resultados(df_exemplo(), tmp_path, formato="pdf")


# ------------------------------------------------------------------------ OCR
def criar_pdf_imagem(caminho: Path, texto: str) -> Path:
    """PDF 'escaneado': contém só uma imagem, sem texto selecionável."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1654, 500), "white")
    ImageDraw.Draw(img).text((60, 60), texto, fill="black", font=ImageFont.load_default(size=64))
    img.save(caminho, "PDF", resolution=200)
    return caminho


def ocr_real_disponivel() -> bool:
    try:
        ex.verificar_ocr("por")
        return True
    except ex.OCRIndisponivelError:
        return False


@pytest.fixture
def ocr_simulado(monkeypatch):
    """Troca o OCR real por um falso e registra as páginas pedidas."""
    chamadas = []

    def falso(caminho, paginas=None, idioma="por", dpi=300):
        chamadas.append(list(paginas))
        return {i: f"gato casa OCR{i}" for i in paginas}

    monkeypatch.setattr(ex, "verificar_ocr", lambda idioma="por": None)
    monkeypatch.setattr(ex, "ocr_pdf", falso)
    return chamadas


def test_modo_invalido_de_ocr(tmp_path):
    pdf = criar_pdf(tmp_path / "a.pdf", ["casa"])
    with pytest.raises(ValueError):
        ex.extrair_paginas(pdf, ocr="talvez")


def test_ocr_nao_nunca_chama_ocr(tmp_path, ocr_simulado):
    pdf = criar_pdf(tmp_path / "a.pdf", ["", "casa gato casa gato casa gato"])
    paginas, usadas = ex.extrair_paginas(pdf, ocr="nao")
    assert usadas == [] and ocr_simulado == []
    assert paginas[0].strip() == ""


def test_ocr_auto_so_nas_paginas_sem_texto(tmp_path, ocr_simulado):
    pdf = criar_pdf(tmp_path / "a.pdf", ["casa gato casa gato casa gato", ""])
    paginas, usadas = ex.extrair_paginas(pdf, ocr="auto")
    assert ocr_simulado == [[1]]          # índice base 0
    assert usadas == [2]                  # numeração base 1
    assert "casa gato casa" in paginas[0] and paginas[1] == "gato casa OCR1"


def test_ocr_auto_nao_roda_quando_todas_as_paginas_tem_texto(tmp_path, ocr_simulado):
    pdf = criar_pdf(tmp_path / "a.pdf", ["casa gato casa gato casa gato"])
    assert ex.extrair_paginas(pdf, ocr="auto")[1] == [] and ocr_simulado == []


def test_ocr_sempre_processa_todas_as_paginas(tmp_path, ocr_simulado):
    pdf = criar_pdf(tmp_path / "a.pdf", ["casa gato casa gato casa gato", "gato gato gato gato gato"])
    _, usadas = ex.extrair_paginas(pdf, ocr="sempre")
    assert ocr_simulado == [[0, 1]] and usadas == [1, 2]


def test_pasta_registra_paginas_com_ocr(tmp_path, nlp, ocr_simulado):
    criar_pdf(tmp_path / "escaneado.pdf", [""])
    df, falhas, ocr_usado = ex.processar_pasta(tmp_path, nlp)
    assert ocr_usado == {"escaneado.pdf": [1]}
    assert falhas == [] and {"gato", "casa"} <= set(df["termo"])


def test_ocr_indisponivel_vira_aviso_sem_derrubar_a_pasta(tmp_path, nlp, monkeypatch):
    def indisponivel(idioma="por"):
        raise ex.OCRIndisponivelError("Tesseract não está instalado.")

    monkeypatch.setattr(ex, "verificar_ocr", indisponivel)
    criar_pdf(tmp_path / "ok.pdf", ["casa gato casa gato casa gato"])
    criar_pdf(tmp_path / "escaneado.pdf", [""])
    df, falhas, _ = ex.processar_pasta(tmp_path, nlp)
    assert set(df["arquivo"]) == {"ok.pdf"}
    assert falhas == [("escaneado.pdf", "Tesseract não está instalado.")]


@pytest.mark.skipif(not ocr_real_disponivel(), reason="Tesseract (por) não instalado")
def test_ocr_real_em_pdf_so_de_imagem(tmp_path, nlp):
    pdf = criar_pdf_imagem(tmp_path / "scan.pdf", "casa gato Aracaju saude")
    assert ex.extrair_texto_pdf(pdf)[0].strip() == ""   # sem texto selecionável
    df, usadas = ex.processar_pdf(pdf, nlp, ocr="auto")
    assert usadas == [1]
    assert {"casa", "gato", "Aracaju"} <= set(df["termo"])


@pytest.mark.skipif(not ocr_real_disponivel(), reason="Tesseract (por) não instalado")
def test_verificar_ocr_idioma_inexistente():
    with pytest.raises(ex.OCRIndisponivelError):
        ex.verificar_ocr("xyz")
