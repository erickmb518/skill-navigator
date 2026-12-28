# Assistente na aba (extensão nex-navigator)

A extensão de navegador **nex-navigator** (repositório `erickmb518/nex-navigator`, Chrome e Edge) é um painel lateral
que conversa sobre a página aberta e age nela, na aba da própria pessoa e com os logins dela. A extensão roda o laço
do agente no navegador; o plugin só guarda a chamada ao modelo de IA, pela ferramenta `browse_assist_turn`.

## Por que a IA fica no plugin

A pessoa entra na extensão pelo nexStudio (página de entrada com **Permitir**; o nexID não fala com a extensão) e
recebe uma credencial do nexStudio que só vale para o assistente (contrato em `docs/CONTRATO_ENTRADA.md` da extensão).
A cada passo a extensão chama `POST /api/skills/assisted-browsing/tools/browse_assist_turn` com essa credencial. O
nexStudio confere a permissão e chama o plugin. Com o fornecedor padrão, **IA do nexStudio** (`provider: "nexstudio"`,
contrato 1.5, `platform_model`), o plugin pede o modelo ao próprio nexStudio com o token curto da chamada
(`X-Model-Token`): ninguém cadastra chave e o custo fica na empresa. Com Gemini, OpenAI ou Claude, o nexStudio junta a
chave da pessoa (**Minha Chave** da habilidade). Nenhuma chave chega ao navegador nem ao plugin no caso do nexStudio.

## O que a extensão manda e recebe

- `messages`: a conversa inteira, em formato neutro (ver `docs/mcp.md`). A página vai em `page` (`url`, `title`,
  `text`, `part`, `parts`) e o plugin a emoldura como conteúdo de terceiros, qualquer que seja o texto. Só as duas
  leituras mais recentes vão inteiras ao modelo.
- `mode`: `ask` só oferece ferramentas de leitura; `act` oferece também clicar, escrever, escolher e apertar teclas.
- Resposta: a próxima ação do modelo (`tool_calls`), o `raw` que volta na próxima chamada e o uso de tokens (`usage`).
  A vez termina quando o modelo chama `reply`.

## Ver e apontar (como o Coach)

- **Apontar Elemento** (modo mira): a pessoa clica em elementos da página (o site não recebe o clique) e eles vão na
  mensagem em `refs`, com o número de cada um na leitura atual. O plugin os entrega ao modelo dentro de
  `<elementos_apontados>`, como dado.
- **`point_at {ref, label}`**: o modelo mostra um elemento; a extensão rola até ele e o destaca com o rótulo.
- **`reply.refs`**: os elementos citados na resposta viram selos; passar o mouse destaca o elemento na página.

## Tarefas programadas

No modo Agir o modelo pode chamar `schedule_task` quando a pessoa pede algo para depois; a extensão manda a hora local
em `now` a cada passo para ele calcular `at`. A extensão confere os argumentos, mostra o cartão **Programar Tarefa?** e
só guarda com o sim da pessoa. Na hora, o service worker da extensão roda o mesmo laço com `scheduled: true`: o prompt
diz que ninguém está olhando e que ele deve parar e explicar quando algo impedir, e `schedule_task` some. A regra de
ação sensível sem ninguém olhando fica na extensão (`src/lib/schedule.js`): só o tipo de ação que a tarefa pede, nunca
senha ou cartão.

## Vigias

Para "me avise quando..." o modelo chama `watch_page` (nos dois modos), depois de ler a página e com o valor de agora
na condição quando ela compara (preço, última mensagem). A extensão mostra o cartão **Vigiar Página?**, guarda com o sim
da pessoa e confere de `every_minutes` em `every_minutes` até `until`. Cada conferência chama o laço com `watch` e
`last_seen`: o prompt diz que ninguém está olhando e que é só para ler; as ferramentas são só de leitura e a vez acaba
em `watch_result`. A extensão notifica só quando `met` é verdadeiro (e a vigia termina), quando o prazo acaba e na
primeira falha seguida. `reload` diz se a conferência abre a página numa aba escondida (preço, portal) ou lê a aba
que a pessoa já tem aberta (WhatsApp Web).

## Abas, tela e lote

`tabs_list` e `tab_read` leem as abas da janela sem sair da aba da conversa (comparar preços, trazer um cadastro); os
números dessa leitura não servem para agir. `see_screen` fotografa a aba da conversa quando ler não basta (gráfico,
imagem, PDF). A foto vai à IA no formato de cada fornecedor, e só a mais recente fica no histórico. Em execução programada
não há foto, porque a aba fica escondida. `batch_start` (só `act`) entrega à extensão a tarefa de uma linha com
`{Coluna}`. A extensão mostra **Aprovar Lote?** e roda a linha 1 com as aprovações normais. Depois pergunta
**Seguir Sozinho?**. Cada linha é uma vez com `batch_row`, que termina em `row_result`. No fim, o relatório volta ao
modelo como resultado de `batch_start`.

## Planilhas e ecossistema

`table_add` e `table_save` existem em toda vez fora da conferência de vigia: o modelo junta linhas página a página e
termina com `table_save`; a extensão monta o CSV e guarda a tabela na execução do nexStudio. Com `ecosystem`, o modelo
consulta outros sistemas por `ecosystem_tools` e `ecosystem_read`; quem chama o nexStudio (só leitura) é a extensão.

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
