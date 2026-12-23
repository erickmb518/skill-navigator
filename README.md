# Navegação Auxiliada: plugin de habilidade do nexStudio

Um agente de IA cumpre **tarefas em sites** a partir de um objetivo em linguagem natural: lê páginas, procura
informações, preenche buscas e navega, sempre dentro dos domínios que a tarefa permite. Ações que comprometem algo
(comprar, enviar formulário, excluir) seguem a regra que a pessoa escolheu antes de rodar. Detalhes em
[docs/overview.md](docs/overview.md).

Contrato do nexStudio **1.4**. O plugin roda hospedado pelo nexStudio a partir deste repositório público
([guides/GITHUB.md](guides/GITHUB.md)).

## Rodar e validar

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m nexstudio_skill.validate app:skill
```

Para subir localmente: `NEXSTUDIO_JWKS_URL=<nexStudio>/.well-known/nexstudio-skills-jwks.json python app.py`.

### Console de teste

Uma tela local que faz o papel do nexStudio (tokens, execuções, arquivos) para montar, validar e executar tarefas,
com exemplos prontos em `dev/exemplos.json`:

```bash
bash dev/rodar_local.sh      # instala na primeira vez, sobe o navegador e abre http://127.0.0.1:8792
```

Digite a sua chave de IA em **Minhas Chaves** (fica só na memória da página). As tarefas salvas ficam em
`dev/.tarefas.json`, fora do Git.

### Extensão nex-navigator

O plugin também atende a extensão de navegador **nex-navigator** (assistente no painel lateral, na aba da pessoa) pela
ferramenta `browse_assist_turn`. Guia: `docs/assistente.md`. O console local responde a mesma rota do nexStudio, então a
extensão pode ser testada contra ele (Configurações > Console Local).

### Navegador

O plugin não carrega navegador: conecta no servidor indicado em `BROWSER_WS_ENDPOINT` (`ws://...`), declarado em
`nexstudio-hosting.json`. Na hospedagem, o operador cadastra
`SKILLS_PLUGIN_SECRET__ERICKMB518__SKILL_NAVIGATOR__BROWSER_WS_ENDPOINT` (sem ele o plugin não sobe). A versão do
pacote `playwright` do plugin precisa ser a mesma do servidor (hoje 1.65, a do `playwright-server` da plataforma). O servidor de navegador precisa de uma regra
de rede que proíba destinos internos: o plugin confere cada endereço, mas o navegador resolve os nomes do lado dele.

Os testes ao vivo (`tests/test_agent_live.py`) sobem um servidor local sozinhos e são pulados quando o navegador não
está instalado (`.venv/bin/playwright install chromium-headless-shell`). Máquina sem as bibliotecas do sistema do
navegador: aponte `BROWSER_EXTRA_LIBS` para uma pasta com elas (e um `fonts.conf`).

### Chaves de IA

O assistente da extensão usa por padrão a **IA do nexStudio** (`platform_model`, contrato 1.5): o plugin pede o modelo
ao próprio nexStudio, sem chave por pessoa, e o custo fica na empresa. Para Gemini, OpenAI ou Claude com a chave
própria, cada pessoa cadastra a chave no nexStudio (Minha Chave): `GOOGLE_API_KEY` (Gemini), `OPENAI_API_KEY` ou
`ANTHROPIC_API_KEY` (Claude), conforme o fornecedor da tarefa. No desenvolvimento local, as mesmas variáveis de
ambiente servem (`.env.example`).

## Estrutura

| Caminho | O que é |
|---|---|
| `app.py` | `Skill`, validador, executor e as ferramentas `browse_*` |
| `navigator_core/task.py`, `validation.py` | A tarefa, variáveis, domínios e regras |
| `navigator_core/safe_url.py` | Conferência de endereço público e de domínios permitidos |
| `navigator_core/browser/` | Conexão com o servidor de navegador, guarda de endereços, sessão e leitura da página |
| `navigator_core/agent/` | Ferramentas do agente, ações sensíveis, instruções, ações e o laço |
| `navigator_core/providers/` | Gemini, OpenAI e Claude |
| `navigator_core/executor.py`, `result.py` | Execução, prévia e resultado |
| `nexstudio-skill.json` | Manifesto (tipo `task`, telas, cenários de aceite, chaves de cada pessoa) |
| `nexstudio_skill/` | SDK e contrato do nexStudio (não editar) |
| `docs/` | Visão geral, manual do MCP, guia do Coach e erros |
| `guides/` | Guias do Kit Dev |

Origem das ideias: [NOTICE.md](NOTICE.md).
