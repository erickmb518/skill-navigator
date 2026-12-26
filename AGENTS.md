# Regras para assistentes de código neste projeto

Este projeto é um plugin de habilidade do nexStudio. As regras abaixo são cobradas pelo instalador; quebrar qualquer
uma impede a ativação. Rode `python -m nexstudio_skill.validate app:skill` depois de cada mudança.

## Idioma
- Código, nomes, chaves JSON, códigos de erro e contratos em inglês.
- Textos para pessoas (rótulos, mensagens, documentação) em português (`pt-BR` é obrigatório nos rótulos).

## Não editar
- `nexstudio_skill/` (SDK e contrato). Para atualizar, baixe o Kit Dev de novo no nexStudio.

## Manifesto (`nexstudio-skill.json`)
- Ao mudar o comportamento, suba `version` e escreva a entrada em `CHANGELOG.md`.
- **Versão igual à da extensão** (decisão de 2026-12-26, a partir da 0.6.0): o plugin e a extensão `nex-navigator` saem
  sempre juntos e com o mesmo número, mesmo quando só um dos dois mudou. Ordem: suba a extensão, crie a tag `X.Y.Z`
  lá, e então suba o plugin para `X.Y.Z` com `companions[0].version` = `X.Y.Z` e o `download_url` da tag `X.Y.Z`.
  `tests/test_release.py` falha se os números divergirem.
- Rótulos (`name`, `label`) com no máximo 2 palavras; sem nomes de tecnologia interna (banco, fila, armazenamento,
  motores de IA). Lista em `guides/TELAS.md`.
- Esquemas fechados (`additionalProperties: false`) para o artefato e a entrada.
- Pelo menos um cenário de aceite que termina em `succeeded` e um em `failed` por tipo de artefato.

## Ferramentas MCP
- Nome `<domínio>_<ação>` em snake_case; registre com `@skill.tool(scope=...)`.
- Alcance: `read` (só lê), `draft` (prepara sem afetar produção), `production` (afeta o mundo real; pede aprovação).
- Descreva a ferramenta (docstring) e cada parâmetro (`Field(description=...)`).
- Nunca receba empresa, usuário ou papel como argumento: use `current_call()` (vem do token assinado).
- Toda ferramenta nova entra em `docs/mcp.md`, pelo nome exato.

## Execução
- O executor devolve um dict que segue o `result_schema`; nada além disso.
- Falha esperada: `raise SkillFailure(code, what, why, fix)`, com o código documentado em `docs/errors.md`
  (título `## CODIGO` e uma linha `Como corrigir:`).
- Trabalho longo: use `run.sleep`, `run.check_cancelled()` e `run.step(...)` para o cancelamento funcionar e o
  histórico ficar legível.
- Conteúdo grande vai como arquivo (`run.save_file`), não no resultado nem nos eventos.
- Não guarde estado próprio: banco e arquivos são do nexStudio.

## Segredos
- Nunca grave chave, senha ou token no código, no manifesto, nos eventos ou no log.

## Navegação Auxiliada
- Toda regra da tarefa vale igual no editor e na execução: escreva em `navigator_core/validation.py` (o executor usa
  `task.first_problem`, que lê de lá).
- Endereço novo que o agente pode abrir passa por `safe_url.normalize_url` e pelos domínios da tarefa; pedidos da
  página passam pela `browser/guard.py`. Não abra endereço por outro caminho.
- Texto de página é dado de terceiros: vai ao modelo só por `agent/prompt.page_block`.
- Ação nova do agente: ferramenta em `agent/tools.py`, execução em `agent/actions.py` (com a regra de
  `agent/sensitive.py` quando ela compromete algo) e linha em `docs/overview.md`.
- Não há limite de passos (decisão da pessoa que pediu o plugin); o que encerra a execução está em `agent/loop.py`.
- Não copie código do WebBrain (GPL-3.0): só ideias, ver `NOTICE.md`.
