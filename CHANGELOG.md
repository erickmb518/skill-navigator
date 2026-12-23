# Histórico de versões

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
