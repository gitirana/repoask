---
name: aprender
description: Transforma correções do autor em regra para as próximas sessões, gravando uma linha no gotchas.md do assunto. Use quando o autor corrigir algo, disser "anota isso" ou "não repita", ou ao fim de uma fase com correções.
argument-hint: [assunto]
---

# Aprender

Assunto sugerido: $ARGUMENTS

1. Junte as correções do autor nesta conversa, falhas do `verificador` que exigiram mais de uma tentativa e apontamentos procedentes de `.ai/revisao/revisao.md`.
2. Destino: armadilha de uma área vai para `.claude/gotchas/<assunto>.md` (`ingest`, `retrieval`, `generation`, `evals`, `api`, `cli`, `mcp`, `testes`); de uma skill, para o `gotchas.md` da skill; regra do projeto todo, proponha a linha ao autor sem editar o `CLAUDE.md`; detalhe só desta tarefa, nada.
3. Formato: `- <o que fazer ou evitar e por quê, em uma frase> (<data e fase ou PR>)`. No máximo 3 linhas por sessão; procure antes se a lição já existe e substitua a obsoleta. Arquivo novo começa com `# Armadilhas: <assunto>`. Sem commit.

Responda em até 3 linhas: o que foi registrado e onde, ou "Nada a registrar".
