"""Decisión de pertinencia de imágenes y vídeos (sin Apple Vision: solo la lógica)."""
from susurro.multimedia import _decidir, indicios


def test_indicios_en_texto_ocr():
    ind = indicios("LANA DEL REY · Did you know that there's a tunnel under Ocean Blvd · vinilo 25€")
    assert "Lana del Rey" in ind["entidades"]
    assert indicios("hola qué tal")["entidades"] == []


def test_selfie_sin_indicios_se_excluye():
    estado, motivo = _decidir({"entidades": [], "palabras": []}, caras=1, tipo="imagen")
    assert estado == "excluida_personal" and "cara" in motivo


def test_foto_con_persona_y_producto_solo_usa_texto():
    estado, motivo = _decidir({"entidades": ["Lana del Rey"], "palabras": []}, caras=2, tipo="imagen")
    assert estado == "pertinente" and "solo se usa el texto" in motivo


def test_captura_sin_nada_relevante():
    assert _decidir({"entidades": [], "palabras": []}, caras=0, tipo="video")[0] == "excluida_sin_indicios"
