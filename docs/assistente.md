# Assistente na aba (extensão nex-navigator)

A extensão de navegador **nex-navigator** (repositório `erickmb518/nex-navigator`, Chrome e Edge) é um painel lateral
que conversa sobre a página aberta e age nela, na aba da própria pessoa e com os logins dela. A extensão roda o laço
do agente no navegador; o plugin só guarda a chamada ao modelo de IA, pela ferramenta `browse_assist_turn`.

## Por que a IA fica no plugin

A pessoa entra na extensão com a conta nexNation (nexID). A cada passo a extensão chama
`POST /api/skills/assisted-browsing/tools/browse_assist_turn` no nexStudio com o token do nexID. O nexStudio confere a
permissão, junta a chave de IA da pessoa (**Minha Chave** da habilidade) e chama o plugin. A chave nunca chega ao
navegador.

## O que a extensão manda e recebe

- `messages`: a conversa inteira, em formato neutro (ver `docs/mcp.md`). A página vai em `page` (`url`, `title`,
  `text`, `part`, `parts`) e o plugin a emoldura como conteúdo de terceiros, qualquer que seja o texto. Só as duas
  leituras mais recentes vão inteiras ao modelo.
- `mode`: `ask` só oferece ferramentas de leitura; `act` oferece também clicar, escrever, escolher e apertar teclas.
- Resposta: a próxima ação do modelo (`tool_calls`), o `raw` que volta na próxima chamada e o uso de tokens (`usage`).
  A vez termina quando o modelo chama `reply`.

## Regras que ficam na extensão

- Sem limite de passos: a vez termina com `reply`, com **Parar** ou depois de dez ações seguidas sem sucesso.
- Ações sensíveis (a mesma regra de `navigator_core/agent/sensitive.py`) mostram o cartão **Aprovar / Recusar** antes de
  acontecer. A recusa volta ao modelo como resultado da ferramenta.
- Endereços só `http` e `https`. Páginas internas do navegador e a loja de extensões não podem ser lidas.

## Custo

O plugin devolve `usage` em cada resposta. Registrar esse custo no nexStudio depende de uma mudança na plataforma
(pedido em `docs/PEDIDO_PLATAFORMA.md` da extensão): hoje a rota de ferramentas não grava o uso de IA.

## Testar sem o nexStudio

O console local (`bash dev/rodar_local.sh`) responde a mesma rota. Na extensão, em **Configurações**, escolha
**Console Local** e cole uma chave de teste (fica só na memória do navegador).
