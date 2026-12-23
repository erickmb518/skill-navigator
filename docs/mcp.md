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
