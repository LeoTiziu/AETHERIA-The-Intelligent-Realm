# 12-STATIC — Revisão científica e adversarial (interna)
- **Equivalência:** o risco principal de um pacote "estático" é divergir do que foi validado. A verificação exaustiva (480/480 em 5 dimensões) elimina esse risco para o DEV do 10-ROBUST.
- **Integridade:** os hashes de 10 arquivos são conferidos na inicialização. Uma tentativa de alterar `__main__.py` durante o passo fez o `verify` acusar a mudança. A edição foi revertida e o `verify` voltou a ok. Isso evidencia que o mecanismo funciona.
- **Isolamento:** o stub `run_08b1r` evita importar o módulo de pesquisa com o guarda de socket. O servidor HTTP escuta só em loopback.
- **Pontos abertos:**
  - a escolha P11G contra P11 é frágil (10-ROBUST);
  - sem benchmark de latência;
  - não é um artefato de produção.
- **Revisão por subagente independente:** não foi feita neste passo, porque o passo é de engenharia sem inferência nova. Isso está declarado.
- **Veredito interno:** CONFIRMED.
