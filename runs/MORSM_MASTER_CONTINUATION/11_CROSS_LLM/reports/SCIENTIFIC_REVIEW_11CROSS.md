# 11-CROSS-LLM — Revisão científica
- **Achado:** P11 e P11G não são inferiores ao M0 (δ = 0,05, LCB99) nos dois modelos testados, com economia física acima de 0,20.
- **Interpretação:** a compressão estrutural com recovery que a P11 escolhe preserva a informação de que um segundo modelo, de outra família de tokenizador, precisa para responder igual ao M0 dele.
- **Comparação:** a interação da P11 entre modelos é 0 (IC95 ±0,033). As misturas têm interações positivas para o llama (0,04–0,06), sem significância.
- **Limitação:** ver `LIMITATIONS_11CROSS.md`.
- **Método:** freeze, emenda pré-dados, gate PASS, unidade família, α = 0,01. Falta o baseline ingênuo de mesma economia.
