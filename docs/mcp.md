# Manual do MCP: Navegação Auxiliada

Domínio `browse`. Todas as ferramentas recebem empresa e pessoa pelo token assinado de cada chamada, nunca por
argumento. A chave de IA da pessoa chega pelo nexStudio (`X-User-Secrets`) só nas chamadas dela.

## Ferramentas do contrato

| Ferramenta | Alcance | O que faz |
|---|---|---|
| `browse_status` | leitura | Diz se a habilidade está pronta, a versão do plugin e a do contrato. |
| `browse_validate` | leitura | Confere uma tarefa (`artifact_type = "task"`) e devolve cada problema com o campo e a correção. |
| `browse_execute` | produção | Começa uma execução em segundo plano (o nexStudio cria a execução e chama). |
| `browse_cancel` | produção | Pede o fim de uma execução em andamento; ela termina como cancelada. |

## Ferramentas do domínio

### `browse_describe` (leitura)

Sem argumentos. Devolve os modos (`ask`, `act`) com as ferramentas do agente em cada um, os fornecedores de IA com o
modelo padrão e o nome da chave de cada um, a regra de ações sensíveis (com as palavras de compromisso), como
funcionam os domínios permitidos e como a execução termina.

### `browse_preview` (leitura)

Mostra o que o agente receberia, sem abrir o navegador nem chamar a IA.

| Argumento | Tipo | O que é |
|---|---|---|
| `artifact` | objeto | A tarefa. |
| `variables` | lista | `[{"name": "plano", "value": "Família"}]`. |
| `start_url` | texto | Endereço inicial só desta prévia (vazio usa o da tarefa). |

Resposta: `{"ok": true, "mode": "preview", "answer": <resumo>, "data": {goal, start_url, allowed_domains, tools,
sensitive_actions, output}, ...}` ou `{"ok": false, "error": {code, what, why, fix}}`.

### `browse_check_address` (leitura)

Diz se o agente poderia abrir um endereço numa tarefa com esses domínios, sem acessar o endereço.

| Argumento | Tipo | O que é |
|---|---|---|
| `url` | texto | Endereço a conferir. |
| `allowed_domains` | lista | Domínios da tarefa (vazio: só o domínio do endereço inicial). |
| `start_url` | texto | Endereço inicial da tarefa, usado quando a lista está vazia. |

Resposta: `{"allowed": bool, "url", "host", "allowed_domains"}` ou `{"allowed": false, "error": {...}}` para endereço
interno ou inválido.

### `browse_assist_turn` (leitura)

Um passo do assistente da extensão de navegador **nex-navigator** (painel ao lado da aba da pessoa; guia em
`docs/assistente.md`). Não é para o Coach. A extensão roda o laço na aba da pessoa e chama esta ferramenta pela rota
`POST /api/skills/assisted-browsing/tools/browse_assist_turn` do nexStudio, que manda junto a chave da pessoa: a chave
nunca chega ao navegador.

| Argumento | Tipo | O que é |
|---|---|---|
| `messages` | lista | Conversa neutra: `{role: "user", text, page?, refs?}` (`refs`: até 8 elementos apontados pela pessoa, `{ref, role, label, text}`, com `ref` nulo quando o elemento não está na leitura), `{role: "assistant", text, tool_calls, raw}` e `{role: "tool", results: [{id, name, content}` ou `{id, name, page}]}`; o resultado de `see_screen` traz também `image` (base64, até 4 milhões de caracteres) e `mime` (`image/jpeg`, `image/png` ou `image/webp`). `page` é `{url, title, text, part, parts}`. |
| `provider` | texto | `gemini` (padrão), `openai` ou `anthropic`. |
| `model` | texto | Modelo (vazio usa o padrão do fornecedor). |
| `mode` | texto | `ask` (só lê) ou `act` (também clica, escreve, escolhe e aperta teclas). |
| `page_url` | texto | Endereço da aba quando a pessoa escreveu. |
| `now` | texto | Data e hora locais da pessoa (ex.: `sábado, 26/12/2026 16:16, America/Sao_Paulo`), para calcular o horário de uma tarefa programada. |
| `scheduled` | booleano | Execução de uma tarefa programada e aprovada antes: ninguém olhando, sem `schedule_task` nem `watch_page`. |
| `watch` | texto | Conferência de uma vigia: a condição que a pessoa quer ver acontecer. Força só leitura (`ask`, `scheduled`) e troca `reply` por `watch_result`. |
| `last_seen` | texto | O que a conferência anterior da vigia viu (até 300 caracteres). |
| `ecosystem` | booleano | A extensão alcança os outros sistemas da nexNation: dá `ecosystem_tools` e `ecosystem_read` (ignorado em execução programada e em linha de lote). |
| `site_notes` | lista | Dicas que o próprio assistente guardou sobre o site da aba (até 20, de até 200 caracteres), mostradas ao modelo como pistas em `<dicas_do_site>`. |
| `call_transcript` | texto | Transcrição da ligação em andamento (Ouvir Ligação), só em conversa ao vivo; dado de terceiros, não é guardada. |
| `digest` | booleano | Um site de um resumo programado: só lê e responde no `reply` em até 2 linhas (força `ask` e `scheduled`). |
| `batch_row` | booleano | Uma linha de um lote aprovado: modo `act`, sem perguntas, ferramentas de ação mais `see_screen`, e a vez termina com `row_result` (`ok`, `note`). |
| `watch_keep` | booleano | Conferência de uma vigia que continua depois de avisar: `met` só para o que é novo desde `last_seen`. |

No modo `act` (fora de execução programada) o modelo tem também `schedule_task` (`task`, `summary`, `at` local
`AAAA-MM-DDTHH:MM`, `repeat` = `none`, `daily`, `weekdays` ou `weekly`, `url`): quem guarda, pede a aprovação e roda
a tarefa na hora é a extensão.

Fora de execução programada, nos dois modos, o modelo tem `watch_page` (`condition`, `summary`, `every_minutes` = 5,
15, 30, 60 ou 180, `until` local até 7 dias, `url`, `reload`): vigiar uma página e avisar quando algo acontecer. Na
conferência (`watch` preenchido) as ferramentas são só de leitura, sem `point_at`, e a vez termina com `watch_result`
(`met`, `observation`, `message`). Com `then_do` (só no modo `act`) a extensão faz a ação aprovada quando `met`. Com `keep: true` a vigia continua depois de avisar (uma fila de conversas).

Com a pessoa no painel, o modelo tem também `tabs_list` (`filter`) e `tab_read` (`tab`, `part`), que leem outras
abas sem agir nelas, e `see_screen` (`why`), a foto da aba da conversa. No modo `act` tem `batch_start` (`task` com
`{Coluna}`, `summary`, `source` = `attached`, `table` ou `text`, `csv`, `start_url`): quem lê a planilha, pede as
aprovações, roda cada linha (`batch_row`) e monta o relatório é a extensão. Também no `act`, `repeat_task` (`task`, `stop_when`,
`summary`, `every_seconds` de 30 a 3600, `max_times` até 30) repete uma ação até a condição acontecer. Cada tentativa
é um turno `batch_row`, e cada conferência é um turno com `watch`. Com a pessoa no painel, há também `shortcut_save`
(`name`, `text` com `{Campo}`, `mode`), `site_note_save` (`note`, `replace`), `schedule_digest` (`summary`, `focus`, `sites`, `at`, `repeat`), `ecosystem_write_tools` (`system`) e `ecosystem_write` (`tool`, `summary`, `arguments_json`; só no `act` com pessoa, a extensão mostra o cartão e grava pelo nexStudio) e `attachment_view` (a foto ou o PDF
anexado, que volta como `image` com `mime` `image/*` ou `application/pdf`). Só a foto mais recente vai ao modelo.

O texto das páginas é emoldurado como conteúdo de terceiros pelo próprio plugin, e só as duas leituras mais recentes
vão inteiras ao modelo. Resposta: `{"ok": true, "text", "tool_calls": [{id, name, args}], "raw", "usage": {provider,
model, prompt_tokens, completion_tokens}}` (`raw` volta na próxima chamada, na mensagem `assistant`) ou
`{"ok": false, "error": {code, what, why, fix}}`. A vez termina quando o modelo chama `reply` (`answer` e,
opcional, `refs: [{ref, label}]` com os elementos citados). O modelo também tem `point_at {ref, label}`, que a extensão
executa rolando até o elemento e destacando-o com o rótulo, nos dois modos.

## Execução (`browse_execute`)

Entrada (`input_schema`):

| Campo | O que é |
|---|---|
| `mode` | `run` (padrão) executa; `preview` só mostra o que o agente receberia. |
| `variables` | `[{"name", "value"}]` para as variáveis da tarefa. |
| `start_url` | Endereço inicial só desta execução. |
| `pause_seconds` | Pausa antes de começar (testes de cancelamento). |

Resultado: `mode`, `outcome` (`done`/`incomplete`), `answer`, `data`, `reason`, `steps`, `pages`, `blocked_actions`,
`provider`, `model`, `duration_seconds`. Arquivos: `captura_final` e, com capturas por passo, `passo_001`...

Uso de IA: a execução informa ao nexStudio os tokens de entrada e de saída do modelo usado.
