# Arquitetura do projeto: skill-navigator (Navegação Auxiliada)

## 1. Responsabilidade
Plugin de habilidade do nexStudio (contrato 1.4, SDK `nexstudio_skill`): um agente de IA cumpre tarefas em sites a
partir de um objetivo em linguagem natural. **Não** tem banco nem armazenamento próprio: a tarefa chega em cada
chamada, o resultado e os arquivos vão ao nexStudio.

## 2. Invariantes
- Toda chamada MCP exige o token Ed25519 do nexStudio (`NEXSTUDIO_JWKS_URL`).
- Nenhum endereço interno, privado ou da própria máquina é aberto: `safe_url` (tarefa, entrada e modelo) e
  `browser/guard.py` (cada pedido, redirecionamento e WebSocket da página). O servidor de navegador precisa também de
  regra de rede contra destinos internos (DNS rebinding), pedida ao operador.
- A página só navega dentro dos domínios permitidos da tarefa (vazio: o domínio do endereço inicial da tarefa; a
  entrada da execução nunca amplia).
- Ações sensíveis decididas antes de rodar (`sensitive_actions`), porque o contrato não pausa execução para aprovação.
- Texto de página é dado de terceiros, emoldurado em `<conteudo_da_pagina>`.
- A chave de IA é de cada pessoa (`user_secrets`), lida de `run.call.secret`; nunca gravada nem escrita em log ou
  evento. Variáveis de ambiente com o mesmo nome valem só no desenvolvimento local.
- Sem limite de passos: a execução termina por `finish`, cancelamento, dez falhas seguidas ou fim do tempo (3600 s,
  com margem de 45 s para entregar o que tiver).
- Limite de 500 linhas por arquivo.

## 3. Módulos
| Módulo | Papel |
|---|---|
| `app.py` | `Skill`, validador, executor e ferramentas `browse_*` |
| `navigator_core/task.py`, `validation.py` | Tarefa tipada, variáveis, domínios e regras (editor = execução) |
| `navigator_core/safe_url.py` | Endereço público e domínios permitidos |
| `navigator_core/browser/` | Conexão compartilhada (`shared.py`), guarda (`guard.py`), sessão (`session.py`) e leitura da página (`snapshot.js`) |
| `navigator_core/agent/` | Ferramentas por modo, regra sensível, instruções, execução das ações e laço |
| `navigator_core/providers/` | Gemini, OpenAI e Claude por HTTP, formato neutro de conversa |
| `navigator_core/executor.py`, `result.py` | Ordem da execução, prévia e resultado |

## 4. Padrões
- **Adapter:** fornecedores de IA (`providers/*`).
- **Guard / Interceptor:** `safe_url`, `browser/guard.py`, `agent/sensitive.py`.
- **Command:** `agent/actions.Toolbox`.
- **Agent loop:** `agent/loop.Agent`.

## 5. Dependências
- **Acima:** nexStudio (instalador, telas declaradas, Coach por `/mcp`, API de hospedagem).
- **Abaixo:** servidor de navegador da plataforma (`BROWSER_WS_ENDPOINT`, segredo do plugin), APIs de IA com a chave
  da pessoa e os sites que a tarefa visita.
