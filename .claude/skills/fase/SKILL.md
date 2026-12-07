---
name: fase
description: Conduz uma fase do roadmap do repoask de ponta a ponta numa sessão, do estado no CONTEXT.md ao PR com números de eval. Use quando o autor pedir para começar ou retomar uma fase ("fase 3", "reranker", "próxima fase").
argument-hint: <número ou tema da fase>
---

# Fase

Fase: $ARGUMENTS

1. **Estado.** Leia `CONTEXT.md` (estado e último log) e, se existir, só a seção da fase em `docs/vision.md`. Não releia o README nem os ADRs inteiros.
2. **Plano.** Escreva em até 8 linhas: objetivo, métrica que deve mexer, arquivos prováveis, se precisa de ADR. Pergunte só se houver decisão que mude o objetivo; senão siga.
3. **Branch.** `git switch -c feat/<tema>` a partir da `main` atualizada (ou retome a existente).
4. **Antes.** Se a fase toca chunking, busca, prompt ou evals: `bash scripts/ia/eval.sh antes [dataset] [opções]`.
5. **Implementação.** Testes primeiro, sem rede. Chame o `verificador` a cada bloco e corrija só o que ele listar.
6. **Depois.** `bash scripts/ia/eval.sh depois` com as mesmas opções. Se piorou, investigue antes de seguir.
7. **ADR.** Decisão estrutural: `docs/adr/NNNN-<tema>.md` no formato dos existentes (contexto, decisão, consequências, alternativas).
8. **Revisão.** `python scripts/ia/fluxo.py revisar`; corrija só o procedente.
9. **Entrega.** Commits Conventional; `python scripts/ia/fluxo.py pr main` gera `.ai/texto/pr.md` com o antes e depois. Abra o PR só quando o autor pedir.
10. **Log.** Acrescente ao `CONTEXT.md`, em até 5 linhas: data, fase, números, decisões e próximo passo. Se houve correções do autor, rode a skill `aprender`.

Responda ao fim com: números antes → depois, link do PR (se aberto) e próximo passo.
