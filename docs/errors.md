# Erros da Navegação Auxiliada

Cada falha traz **o que falhou**, **por quê** e **como corrigir**. Os códigos abaixo aparecem na validação da tarefa
(`browse_validate`, no editor) ou no fim de uma execução que falhou. Uma execução que **termina** sem cumprir o
objetivo não é erro: ela acaba com `outcome = incomplete` e o motivo em `reason`.

## EMPTY_GOAL

O objetivo da tarefa está vazio.

Como corrigir: escreva em **Objetivo** o que o agente deve fazer, por exemplo "Encontre o preço do plano mais barato
e diga se tem fidelidade".

## MISSING_START_URL

A tarefa não tem endereço inicial.

Como corrigir: informe em **Endereço Inicial** a página onde o agente começa (`https://...`).

## INVALID_DOMAIN

Um item de **Domínios Permitidos** não é um domínio.

Como corrigir: escreva só o domínio, como `exemplo.com.br` (os subdomínios entram juntos), ou `*` para qualquer site
público. Endereços completos são aceitos e viram o domínio deles.

## DOMAIN_NOT_ALLOWED

O endereço inicial (ou o destino para onde ele redireciona) está fora dos domínios permitidos.

Como corrigir: acrescente o domínio em **Domínios Permitidos**, use `*` para qualquer site público ou troque o
endereço inicial. Com a lista vazia, só vale o domínio do próprio endereço inicial.

## PRIVATE_ADDRESS

O endereço é interno, de rede privada, da própria máquina ou não é `http`/`https`.

Como corrigir: use um endereço público da internet. Endereços internos são sempre bloqueados por segurança, em
qualquer tarefa.

## SITE_UNREACHABLE

O domínio não foi encontrado ou a página não abriu.

Como corrigir: confira se o endereço está escrito certo e se o site está no ar, e rode de novo.

## DUPLICATE_VARIABLE

Duas variáveis têm o mesmo nome.

Como corrigir: dê um nome diferente a cada variável em **Variáveis**.

## UNKNOWN_VARIABLE

O objetivo, o endereço inicial ou as instruções usam `{{nome}}` de uma variável que não foi declarada.

Como corrigir: declare a variável em **Variáveis** ou tire o `{{nome}}` do texto.

## UNUSED_VARIABLE

Aviso: a variável não aparece no objetivo, no endereço nem nas instruções. O rascunho grava, mas o valor não chega ao
agente.

Como corrigir: use `{{nome}}` no texto ou remova a variável.

## MISSING_OUTPUT_FIELDS

A saída é **Campos**, mas nenhum campo foi listado.

Como corrigir: liste em **Campos** o que o agente deve devolver (nome, tipo e descrição) ou troque a **Saída** para
**Texto**.

## DUPLICATE_OUTPUT_FIELD

Dois campos de saída têm o mesmo nome.

Como corrigir: dê um nome diferente a cada campo.

## MISSING_VARIABLE

A execução chegou sem o valor de uma variável obrigatória.

Como corrigir: preencha as variáveis na entrada da execução (tela **Testar** ou pedido ao Coach), ou marque a
variável como não obrigatória.

## PLATFORM_MODEL_UNAVAILABLE

O assistente da extensão está na **IA do nexStudio**, mas o nexStudio não mandou o endereço e o token do modelo nesta
chamada. Acontece com um nexStudio anterior ao contrato 1.5 ou com a habilidade instalada antes da versão 0.4.0.

Como corrigir: peça a quem administra o nexStudio para atualizar a Navegação Auxiliada (Habilidades, Atualizar), ou
escolha outro fornecedor nas configurações da extensão e cadastre a sua chave em **Minha Chave**.

## PLATFORM_MODEL_REFUSED

O nexStudio recusou o pedido de modelo: token vencido (401), habilidade inativa ou sem `platform_model` (403), mais de
40 chamadas de modelo na mesma mensagem (429) ou conversa fora do formato (422).

Como corrigir: entre de novo pela extensão; se for o limite de chamadas, mande uma nova mensagem. Se for 403, peça a
quem administra o nexStudio para ativar ou atualizar a habilidade.

## MODEL_KEY_MISSING

A tarefa usa um fornecedor de IA (Gemini, OpenAI ou Claude) para o qual você não cadastrou a sua chave.

Como corrigir: cadastre a sua chave em **Minha Chave** da habilidade, no nexStudio, ou troque o **Fornecedor IA** da
tarefa por um de que você tem chave. Cada pessoa usa a própria chave, e o consumo fica na conta dela.

## MODEL_KEY_REJECTED

O fornecedor de IA recusou a sua chave (inválida, revogada ou sem acesso ao modelo).

Como corrigir: gere uma chave nova no site do fornecedor, cadastre-a de novo em **Minha Chave** e confira se a conta
tem acesso ao modelo escolhido.

## MODEL_FAILED

O modelo de IA recusou o pedido ou não respondeu depois de três tentativas (limite de uso, fornecedor fora do ar ou
nome de modelo errado).

Como corrigir: confira o nome em **Modelo** (vazio usa o padrão do fornecedor), o saldo e os limites da sua conta, e
rode de novo em alguns minutos.

## BROWSER_UNAVAILABLE

O navegador da plataforma não está configurado para esta habilidade ou não respondeu.

Como corrigir: tente de novo em alguns minutos. Se continuar, peça ao operador para conferir o servidor de navegador
do plugin (`BROWSER_WS_ENDPOINT`). A **Prévia** da tarefa funciona mesmo sem navegador.

## BAD_CONVERSATION

A conversa enviada pela extensão nex-navigator a `browse_assist_turn` não está no formato esperado (versão antiga da
extensão ou conversa longa demais).

Como corrigir: atualize a extensão para a versão mais nova e comece uma **Nova Conversa** no painel.

## UNKNOWN_PROVIDER

A extensão pediu um fornecedor de IA que o plugin não conhece.

Como corrigir: escolha Gemini, OpenAI ou Claude nas configurações da extensão.

## UNEXPECTED_ERROR

O plugin encontrou uma situação que não tratou.

Como corrigir: anote o id da execução e avise quem mantém o plugin; o log do plugin traz o detalhe.

## Recusas durante a execução (não encerram a execução)

Estas situações voltam ao agente, que tenta outro caminho ou termina como `incomplete`. Aparecem no histórico e em
**Bloqueios** do resultado:

- **Ação sensível bloqueada**: com **Ações Sensíveis = Bloquear**, clicar em botão de compromisso (comprar, pagar,
  enviar, excluir, confirmar...), enviar formulário que não é de busca ou escrever em campo de senha ou de cartão.
  Para permitir, troque para **Permitir** (só quando o objetivo exige).
- **Página fora dos domínios**: o agente ou a página tentou abrir um domínio fora da lista.
- **Elemento não existe mais**: a página mudou depois da última leitura; o agente lê de novo.
