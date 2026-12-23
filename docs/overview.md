# Navegação Auxiliada

Um agente de IA cumpre tarefas em sites a partir de um **objetivo em linguagem natural**. Ele lê a página, procura a
informação, clica, preenche e navega até concluir, sempre dentro dos domínios que a tarefa permite. É diferente de
uma rotina de passos fixos: aqui a pessoa diz **o que** quer, e o agente decide **como**.

## O que a pessoa monta: a Tarefa

| Campo | O que é |
|---|---|
| Nome | Nome da tarefa. |
| Objetivo | O que o agente deve fazer. Aceita `{{variavel}}`. |
| Endereço Inicial | Página onde o agente começa. Aceita `{{variavel}}`. |
| Modo | **Agir** (lê, clica, escreve, escolhe) ou **Só Ler** (abre páginas e lê, sem clicar nem escrever). |
| Ações Sensíveis | **Bloquear** (padrão) ou **Permitir**. Ver abaixo. |
| Domínios Permitidos | Onde o agente pode abrir páginas. Vazio: só o domínio do endereço inicial. `*`: qualquer site público. |
| Variáveis | Valores que cada execução recebe (nome, rótulo, obrigatória). |
| Saída | **Texto** (resposta livre) ou **Campos** (dados com nome e tipo: texto, número, sim/não, lista). |
| Capturas | Só a tela final, uma por passo ou nenhuma. |
| Fornecedor IA e Modelo | Gemini, OpenAI ou Claude; modelo vazio usa o padrão. |
| Instruções Extras | Orientações para o agente (como o site funciona, o que evitar). |

## Execução

**Recebe:** os valores das variáveis e, se quiser, outro endereço inicial. Com o modo **Prévia**, mostra o que o
agente receberia sem abrir o navegador nem chamar a IA.

**Produz:**
- `outcome`: `done` (cumpriu) ou `incomplete` (não deu, com o motivo em `reason`);
- `answer`: a resposta para a pessoa; `data`: os campos pedidos, nos tipos declarados (valor não encontrado fica de
  fora, nunca é inventado);
- `pages`: as páginas visitadas; `steps`: quantas ações; `blocked_actions`: o que foi recusado e por quê;
- a captura da tela final (`captura_final`) e, se pedido, uma por passo (`passo_001`...).

Cada ação do agente é um passo no histórico ("Passo 3: Clicar em [12]"). O texto digitado não vai para o histórico.

**Sem limite de passos.** A execução termina quando o agente conclui, quando a pessoa cancela, quando dez ações
seguidas falham ou são recusadas (o agente ficou preso) ou quando o tempo de uma hora está para acabar (termina como
`incomplete` com o que tiver).

## Ações sensíveis (decididas antes de rodar)

O nexStudio não pausa uma execução no meio para alguém aprovar. Por isso quem monta a tarefa decide antes:

- **Bloquear** (padrão): o agente pode ler, buscar e preencher campos de busca, mas é recusado ao clicar em botões de
  compromisso (comprar, pagar, enviar, excluir, confirmar, assinar, reservar...), ao enviar formulário que não é de
  busca (botão de envio ou Enter num campo) e ao escrever em campo de senha ou de cartão. Links comuns e botões de
  aviso de cookies nunca são sensíveis. A recusa volta ao agente, que termina como `incomplete` contando o que faltou.
- **Permitir**: o agente pode fazer essas ações. Use só quando o objetivo exige enviar algo.

## Segurança

- Endereços internos, de rede privada ou da própria máquina nunca são abertos, em nenhuma tarefa. Cada pedido da
  página (e cada redirecionamento) é conferido antes de sair.
- A página só navega dentro dos domínios permitidos; recursos (imagens, scripts) podem vir de outros sites públicos.
- O texto das páginas é dado de terceiros: vai ao modelo marcado como conteúdo da página, com a instrução de nunca
  seguir ordens escritas nele.
- Cada execução tem o próprio navegador isolado (cookies e armazenamento somem no fim).
- A chave de IA é de cada pessoa (Minha Chave). O plugin a recebe só na chamada dela e nunca a grava nem a escreve em
  log.

## Como funciona por dentro

1. O plugin confere a tarefa, as variáveis e o endereço inicial (as mesmas regras do editor).
2. Abre um contexto isolado no servidor de navegador da plataforma (`BROWSER_WS_ENDPOINT`).
3. A página vira texto: cada elemento com que dá para interagir recebe um número (`[12] button "Buscar"`).
4. O modelo escolhe uma ferramenta (ler, procurar, rolar, abrir, voltar, clicar, escrever, escolher, tecla, esperar,
   terminar); o plugin executa, confere as regras e devolve a página nova.
5. Repete até `finish`. Só as duas leituras mais recentes da página ficam na conversa, para execuções longas não
   crescerem sem fim.

A ideia de ler a página como árvore com números e de separar leitura de ação vem do projeto aberto WebBrain; o código
deste plugin é próprio (ver `NOTICE.md`).
