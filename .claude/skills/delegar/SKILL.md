---
name: delegar
description: Delega uma tarefa simples do repoask a um executor mais barato (Antigravity, Codex, Haiku, Sonnet) pelo motor do Orquestra (atalho scripts/ia/fluxo.py), com fallback por cota. Use para commit, PR, README, revisão do diff, ajuste pequeno e totalmente especificado, ou quando o autor disser "delega isso".
argument-hint: <ação> [argumentos]
allowed-tools: Bash(python scripts/ia/fluxo.py*), Bash(git diff*), Bash(git status*)
---

# Delegar

Pedido: $ARGUMENTS

## 1. Decidir

Delegue só se a tarefa couber numa instrução fechada, com critério de pronto verificável. Na dúvida, ou se o autor disse "faz você", faça você.

| Pedido | Ação | Executores |
| --- | --- | --- |
| Mensagem de commit (stage montado) | `commit` | agy → redator |
| Título e descrição de PR | `pr main` | agy → redator |
| README, ADR de decisão tomada, notas | `texto "<pedido>"` | agy → redator |
| Revisão das mudanças não commitadas | `revisar` | codex-leitura → sonnet-leitura |
| Ajuste pequeno e especificado | `pequena "<descrição>"` | codex → sonnet |

Na `pequena`, diga arquivos, o que mudar e o critério de pronto em até 3 linhas; se não couber, não delegue.

## 2. Rodar

`python scripts/ia/fluxo.py <ação> [argumentos]` (`.\ia` no Windows). `--simular` mostra sem gastar cota; `--executor <nome>` força um executor; `rotas` lista as ações; `uso` resume o log. Rode em segundo plano o que pode passar de 2 minutos.

## 3. Conferir

- Texto: leia a saída em `.ai/texto/` e corte o que o diff não comprova.
- `pequena`: `git diff` só com o pedido, depois o `verificador`.
- `revisar`: filtre `.ai/revisao/revisao.md`; corrija só o procedente.
- `git status`: o Antigravity roda sem pedir permissão. Desfaça qualquer arquivo que ele tenha mexido.

Responda com uma linha dizendo a quem delegou (e se houve fallback), seguida do resultado conferido. Veja `gotchas.md` antes de delegar.
