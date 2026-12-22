"""L2 — compressão SEMÂNTICA/LOSSY (resumo, paráfrase). DESATIVADA no 08A.

Pelo resultado do fator A no 07-ECO (uma reescrita compacta específica perdeu 7,4 p.p.), L2 não é mecanismo primário.
Não há verificador automático de preservação factual validado; por isso o braço M5 não é executado no 08A e esta
função recusa ser usada fora de um estudo prospectivo específico.
"""
from __future__ import annotations

L2_VERSION = "morsm_ai.context.semantic-0.0.0-disabled"


def compress(text: str, **kw) -> tuple[str, dict]:
    raise NotImplementedError("L2 desativado no 08A: exige estudo prospectivo próprio e verificador de preservação factual validado")
