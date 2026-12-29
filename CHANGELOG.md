# Histórico de versões

## 0.11.0 (2026-12-29)

- **Novo:** `ecosystem_write_tools` e `ecosystem_write` (`tool`, `summary`, `arguments_json`). Só aparecem no modo
  `act`, com uma pessoa olhando: nunca em tarefa programada, lote, vigia ou resumo. Quem mostra o cartão e grava é a
  extensão, pelo nexStudio (`/api/ecossistema/escrita/*`, com `confirmado`). No modo `ask`, a instrução manda trocar
  para Agir.
- **Novo:** parâmetro `call_transcript` de `browse_assist_turn` (até 60 mil caracteres, usados os últimos 12 mil). É a
  transcrição da ligação em andamento, marcada como dado de terceiros (`<transcricao_da_ligacao>`), só em conversa ao
  vivo. Respostas curtas, terminando em "Próximo passo:". O plugin não guarda a transcrição.

## 0.10.6 (2026-12-29)

- Acompanha a extensão 0.10.6 (espera de 5 segundos depois da resposta). O plugin não mudou.

## 0.10.5 (2026-12-29)

- Acompanha a extensão 0.10.5, que junta o microfone e a conversa contínua num botão só. O plugin não mudou.

## 0.10.4 (2026-12-29)

- Acompanha a extensão 0.10.4, que espera 5 segundos de silêncio antes de enviar o que foi ditado. O plugin não
  mudou.

## 0.10.3 (2026-12-29)

- Corrigido: na conversa normal, o assistente também é instruído a procurar as mensagens mais novas no fim da página
  e a nunca dizer qual é a última olhando só o início. Acompanha a extensão 0.10.3, que manda início e fim em todo
  pedido.

## 0.10.2 (2026-12-29)

- Corrigido: a vigia concluía "nada novo" numa conversa longa, porque só via o começo. A página com `tail` (início e
  fim juntos, enviada pela extensão 0.10.2) é identificada no texto, e a conferência é instruída a procurar as
  mensagens novas no fim, lendo a última parte se preciso.

## 0.10.1 (2026-12-29)

- Corrigido: a foto da tela ou o PDF agora vai dentro do próprio `functionResponse` (`parts`). O Gemini 3 recusava a
  imagem solta depois da resposta da ferramenta ("Requests ending with a model turn are not supported"), e isso
  afetava a IA do nexStudio e o fornecedor Gemini.

## 0.10.0 (2026-12-28)

- **Novo:** `watch_page` aceita `then_do`, a ação aprovada junto com a vigia e feita sozinha quando a condição
  acontece. Só vale no modo Agir; quem confere é a extensão.
- **Novo:** `schedule_digest` (`summary`, `focus`, `sites` de 1 a 6, `at`, `repeat`) programa um resumo de vários
  sites. Cada site é um turno com `digest=true`, que só lê e responde em até 2 linhas.
- Acompanha a extensão 0.10.0, que traz também a conversa por voz contínua.

## 0.9.9 (2026-12-28)

- **Novo:** ferramentas para a extensão 0.9.9:
  - `shortcut_save` salva um pedido como atalho, com {Campo};
  - `site_note_save` guarda uma dica do site (`replace` troca uma dica errada);
  - `attachment_view` mostra a foto ou o PDF anexado.

  As três só valem com a pessoa no painel.
- **Novo:** `site_notes` (até 20 dicas de até 200 caracteres) volta ao modelo em todo turno daquele site, emoldurado
  em `<dicas_do_site>` como pista, não como ordem.
- **Novo:** PDF no resultado de ferramenta: vai em `inlineData` para o Gemini e a IA do nexStudio, como bloco
  `document` para o Claude e como `file` para a OpenAI.

## 0.9.8 (2026-12-28)

- **Correção:** "ligue de novo a cada minuto e meio até ela atender" recebia "não é possível". O modelo agora tem
  `repeat_task` no modo Agir, com estes campos: `task`, `stop_when`, `summary`, `every_seconds` (de 30 a 3600) e
  `max_times` (até 30). Cada tentativa é um turno `batch_row`, e cada conferência é um turno de vigia. Quem repete é a
  extensão 0.9.8.

## 0.9.7 (2026-12-28)

- **Novo:** ferramentas do assistente da extensão 0.9.7:
  - `tabs_list` e `tab_read` leem outras abas, só para ler: comparar páginas ou trazer um cadastro;
  - `see_screen` manda a foto da tela à IA. A imagem vai em `inlineData` para o Gemini e para a IA do nexStudio, em
    bloco de imagem para o Claude e em mensagem com `image_url` para a OpenAI. Só a foto mais recente fica no
    histórico;
  - `batch_start` repete uma tarefa por linha de planilha, só no modo Agir. Cada linha é um turno com
    `batch_row=true`, que age sem perguntar e termina com `row_result`.
- **Novo:** a vigia aceita `keep`: continua depois de avisar. A conferência com `watch_keep=true` avisa só o que é
  novo desde a anterior.

## 0.9.6 (2026-12-28)

- **Correção:** a vigia "me avise quando o Truco responder" não contava a resposta que chegou no mesmo minuto da
  mensagem da pessoa (a conversa mostra só hora e minuto). Agora vale a ordem da conversa: mensagem do outro lado
  abaixo da mensagem da pessoa é resposta, mesmo no mesmo minuto. A condição criada já diz isso.

## 0.9.5 (2026-12-28)

- Acompanha a extensão 0.9.5: a vigia de página que se atualiza sozinha (WhatsApp Web) confere pela primeira vez
  20 s depois da aprovação. Sem mudança no plugin.

## 0.9.4 (2026-12-27)

- **Correção:** a vigia "me avise quando o Truco responder" não avisava. A resposta chegou no mesmo minuto da
  mensagem enviada, e a IA, que via só o texto das duas, tomou a resposta pela mensagem da própria pessoa. A extensão
  0.9.4 passa a ler quem mandou cada mensagem ("Mensagem de [hora, data] Nome:"). A condição de uma vigia de resposta
  diz quem precisa responder e a última mensagem de cada lado; antes de vigiar, a IA confere se a resposta já chegou;
  e a conferência nunca conta mensagem da própria pessoa como resposta.
- A tela da habilidade oferece a extensão nex-navigator 0.9.4.

## 0.9.3 (2026-12-26)

- **Correção:** com a IA do nexStudio, a conversa ainda falhava com "Request contains an invalid argument": o Gemini
  recusa lista de listas (`rows` do `table_add`) e responde assim a limites de tamanho. Agora cada linha vai como
  texto JSON e `gemini_schema` tira `maxItems`, `minItems`, `maxLength`, `minLength` e `pattern` (os outros
  fornecedores seguem com os limites). O teste das ferramentas confere também isso.
- A tela da habilidade oferece a extensão nex-navigator 0.9.3.

## 0.9.2 (2026-12-26)

- **Correção:** com a IA do nexStudio (Gemini), a conversa falhava em toda mensagem ("A IA do nexStudio não
  respondeu", ClientError): o Gemini recusa `enum` em campo que não é texto (`every_minutes` da vigia) e objeto sem
  campos (`arguments` da consulta ao ecossistema). Agora `every_minutes` é texto (`"5"`, `"15"`, ...),
  a consulta recebe `arguments_json` e o esquema enviado à plataforma passa pelo mesmo filtro do Gemini
  (`gemini_schema`). Um teste confere que toda ferramenta fica dentro do que o Gemini aceita.
- A tela da habilidade oferece a extensão nex-navigator 0.9.2.

## 0.9.1 (2026-12-26)

- A tela da habilidade oferece a extensão nex-navigator 0.9.1: a tarefa programada passa a rodar na página programada,
  não em outra aba do mesmo site. O plugin não mudou além do número (versões sincronizadas).

## 0.9.0 (2026-12-26)

- **Planilhas:** ferramentas `table_add` (linhas página a página, mesmas colunas) e `table_save` (a extensão baixa o
  CSV e guarda a tabela na execução), nos dois modos, fora das conferências de vigia (`navigator_core/assist_extras.py`).
- **Ecossistema:** com o novo parâmetro `ecosystem` de `browse_assist_turn`, o modelo ganha `ecosystem_tools` e
  `ecosystem_read`, consultas só de leitura aos outros sistemas da nexNation, feitas pela extensão no nexStudio. Execução
  programada não recebe essas ferramentas.
- A tela da habilidade oferece a extensão nex-navigator 0.9.0 (execuções no nexStudio e voz).

## 0.8.0 (2026-12-26)

- **Vigias ("me avise quando..."):** nova ferramenta `watch_page` nos dois modos (`condition`, `summary`,
  `every_minutes`, `until`, `url`, `reload`), aprovada pela pessoa no painel. `browse_assist_turn` ganha `watch` (a
  condição, numa conferência) e `last_seen` (o que a conferência anterior viu): a conferência só lê e termina com
  `watch_result` (`met`, `observation`, `message`). Execução programada não cria vigias.
- A tela da habilidade oferece a extensão nex-navigator 0.8.0, que confere as vigias e notifica quando acontece.

## 0.7.0 (2026-12-26)

- A tela da habilidade oferece a extensão nex-navigator 0.7.0: **Rotinas** grava um caminho feito na página e o salva
  como Rotina do Web Pilot em rascunho no nexStudio (Onde Roda = Navegador da Pessoa); as rotinas publicadas rodam na
  aba da pessoa, com os logins dela, e a execução fica registrada no nexStudio. Precisa do Web Pilot 0.9.6. Sem
  mudança nas ferramentas deste plugin.

## 0.6.1 (2026-12-26)

- A tela da habilidade oferece a extensão nex-navigator 0.6.1: cada tarefa programada roda com a autorização própria
  dela no nexStudio (vale depois de a entrada da extensão vencer e de o navegador reiniciar), e a aba vem para a
  frente quando o site recusa a escrita em segundo plano. Sem mudança nas ferramentas.

## 0.6.0 (2026-12-26)

- **Tarefas programadas** (extensão nex-navigator 0.6.0, oferecida na tela da habilidade): no modo Agir o assistente
  tem a ferramenta `schedule_task` (`task`, `summary`, `at`, `repeat`, `url`) para programar algo para depois; a
  pessoa aprova no painel e a extensão roda a tarefa sozinha na hora.
- `browse_assist_turn` aceita `now` (data e hora locais da pessoa, para calcular o horário) e `scheduled` (execução
  programada: sem `schedule_task` e com as regras de quem não está olhando no prompt).
- Plugin e extensão saem com o mesmo número de versão a partir desta (`tests/test_release.py`).

## 0.5.2 (2026-12-26)

- A tela da habilidade oferece a extensão nex-navigator 0.5.1 (escrita em editores ricos, como o WhatsApp Web).

## 0.5.1 (2026-12-26)

- A extensão oferecida na tela da habilidade passa para a nex-navigator 0.5.0 (painel com a identidade do nexStudio e o
  tema comum da nexNation).

## 0.5.0 (2026-12-24)

- **Programa junto** (contrato 1.6, `companions`): o manifesto declara a extensão nex-navigator 0.4.2 (Chrome e Edge).
  A tela da habilidade no nexStudio mostra o botão Baixar Extensão e os passos de instalação, no lugar da lista vazia.
- Cópia do SDK e do contrato atualizada para a 1.6 (inclui o `PanelContext` com a IA da plataforma).

## 0.4.0 (2026-12-23)

- **IA do nexStudio** (contrato 1.5, `platform_model: true`): `browse_assist_turn` aceita `provider: "nexstudio"`, agora
  o padrão. O plugin pede o modelo ao próprio nexStudio (`X-Model-Url` com o `X-Model-Token` da chamada), que roda com as
  credenciais da plataforma; ninguém cadastra chave e o custo fica na empresa. Gemini, OpenAI e Claude com a chave da
  pessoa continuam valendo.
- Erros novos: `PLATFORM_MODEL_UNAVAILABLE` e `PLATFORM_MODEL_REFUSED`.
- Cópia do SDK e do contrato atualizada para a 1.5.

## 0.3.1 (2026-12-23)

- `playwright` fixado na 1.65, a mesma versão do servidor de navegador da plataforma
  (`playwright-server` 1.65.1): o cliente e o servidor do Playwright precisam ser da mesma versão.

## 0.3.0 (2026-12-23)

- `browse_assist_turn`: as ferramentas de visualização do Coach para a extensão nex-navigator 0.2.0. O modelo ganha
  `point_at` (mostra um elemento à pessoa, também no modo `ask`) e `reply` aceita `refs` (elementos citados na
  resposta). A mensagem da pessoa aceita `refs` com os elementos que ela apontou, emoldurados como dado em
  `<elementos_apontados>`.

## 0.2.0 (2026-12-23)

- Ferramenta `browse_assist_turn` (leitura) para a extensão de navegador nex-navigator: um passo do assistente na aba
  da pessoa, com a IA chamada no plugin e a chave da pessoa vinda do nexStudio (guia em `docs/assistente.md`).
- Erros `BAD_CONVERSATION` e `UNKNOWN_PROVIDER`.
- `MODEL_KEY_MISSING` com texto que vale para tarefa e assistente.
- Console local: a rota `POST /api/skills/assisted-browsing/tools/{tool}`, igual à do nexStudio, para testar a
  extensão sem login.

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
