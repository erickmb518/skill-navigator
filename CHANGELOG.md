# Histórico de versões

## 0.1.1 (2026-12-23)

- Chave Gemini inválida (o Gemini responde 400, não 401) agora termina em `MODEL_KEY_REJECTED`, com a orientação de
  cadastrar a chave de novo, em vez de `MODEL_FAILED`.
- Console de teste local (`dev/console.py`, `dev/rodar_local.sh`): monta, valida e executa tarefas no computador,
  fazendo o papel do nexStudio.

## 0.1.0 (2026-12-23)

Primeira versão da Navegação Auxiliada (contrato 1.4).

- Tipo de artefato `task` (Tarefa): objetivo em linguagem natural com variáveis, endereço inicial, modo `ask`/`act`,
  domínios permitidos, regra de ações sensíveis decidida antes de rodar, saída em texto ou campos tipados, capturas
  de tela e instruções extras.
- Agente com leitura da página por números de elemento, ferramentas de leitura e de ação, sem limite de passos
  (termina ao concluir, ao cancelar, quando fica preso ou quando o tempo acaba).
- Fornecedores de IA Gemini, OpenAI e Claude, com a chave de cada pessoa (`user_secrets`).
- Navegador da plataforma (`BROWSER_WS_ENDPOINT`) com guarda de endereço público e de domínios em cada pedido.
- Ferramentas do Coach: `browse_describe`, `browse_preview`, `browse_check_address`.
