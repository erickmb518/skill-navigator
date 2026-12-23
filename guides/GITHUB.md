# Plugin hospedado do GitHub

Um plugin de habilidade pode rodar de dois jeitos:

- **Serviço próprio** (o padrão do `PLANO.md`): quem desenvolve publica o serviço, e o nexStudio fala com ele pelo
  endereço.
- **Hospedado pelo nexStudio**: basta o código estar num repositório **público** do GitHub de um dono liberado. O
  nexStudio baixa, prepara e roda o plugin por conta própria. É o caminho deste guia.

Nos dois casos o contrato é o mesmo (manifesto, MCP, laudo, execuções, telas). Um plugin que passa no laudo como
serviço também passa hospedado.

## Origem

- Só valem repositórios de donos que o operador lista em `SKILLS_GITHUB_OWNERS`, separados por vírgula. Hoje:
  `erickmb518,nexnation`. Sem a variável, nenhum repositório é aceito.
- O repositório precisa ser público. Repositório privado, renomeado ou movido é recusado com o motivo.
- O endereço gravado na instalação é `github://<dono>/<repositório>@<commit>`, sempre com o commit completo. A tela
  mostra "GitHub · dono/repositório @ abc1234", com link para o código daquela versão.

## Versão

- Na instalação você informa uma tag, uma branch ou um commit. Se deixar vazio, vale a branch principal. O nexStudio
  troca essa versão pelo commit dela uma vez só, na hora de instalar.
- Um push novo no GitHub não muda nada em produção. Para pegar a versão nova, use **Atualizar** na habilidade e
  informe a nova tag ou branch. O commit novo só fica gravado se o laudo inteiro passar. Se falhar, a versão atual
  continua valendo.

## Instalar

Em **Habilidades > Instalar**, escolha **GitHub** e informe `dono/repositório` (ou o link do GitHub) e a versão. O
nexStudio prepara e sobe o plugin antes do laudo. Assim, um erro de preparo chega à tela com a causa real, e não
como "manifesto não encontrado". Daí em diante é igual ao serviço próprio: laudo, Ativar e publicação na Comunidade.
Quem instala pela Comunidade um plugin hospedado recebe o mesmo `github://…@commit`.

Rota: `POST /api/skills/installations/github` com `{"repository": "dono/repo", "ref": "v1.2.0"}` (permissão
`habilidades.instalar`).

## O que o repositório precisa ter

- **`requirements.txt`** na raiz, com tudo o que o plugin usa. O servidor web vem do `fastmcp`, ou de `uvicorn`
  declarado no arquivo. As dependências são instaladas **só de pacotes prontos (wheels)**, nunca compiladas na
  instalação. Um pacote sem wheel para Linux e Python 3.12 é recusado.
- **`app.py`** com o objeto `skill = Skill(...)` do SDK, que é o padrão do Kit Dev.
- **`nexstudio-hosting.json`**, opcional, só quando o padrão não serve:

```json
{
  "app": "app:skill",
  "secrets": ["GOOGLE_API_KEY"]
}
```

  - `app`: `módulo:objeto` com a `Skill` do SDK ou uma aplicação ASGI.
  - `secrets`: variáveis de ambiente de que o plugin precisa, até 10, em `LETRAS_MAIUSCULAS`.

- Painéis próprios: a página chama as rotas do painel em `api_base` (mensagem `nexstudio:init`, `TELAS.md`). O plugin
  hospedado não fica na raiz do endereço.

## Preparo

- Cada commit é preparado uma vez e serve a todas as empresas. O código fica em
  `<SKILLS_HOSTED_DIR>/<dono>/<repo>/<commit>/src` e o ambiente Python próprio em `venv` ao lado.
- O ambiente é separado do nexStudio, porque as dependências do plugin podem conflitar com as dele (o `fastmcp`, por
  exemplo).
- O pacote do GitHub é recusado se tiver link, arquivo especial ou caminho saindo da pasta, ou se passar dos limites:
  50 MB compactado, 200 MB extraído e 20 mil arquivos.
- Com o nexStudio rodando como root, a instalação das dependências roda como `nobody`, e o resultado volta para o
  root. O plugin lê o próprio código, mas não pode alterá-lo.
- O disco do pod não é permanente. Depois de reiniciar, o nexStudio prepara de novo, na subida, os plugins
  hospedados em uso por alguma empresa.

## Execução

- O plugin roda num processo filho (um por commit) que escuta só em `127.0.0.1`. O cliente das habilidades acha o
  endereço sozinho. Se o processo morrer, ele sobe de novo no próximo uso.
- **O processo filho recebe:**
  - um ambiente vazio, mais `NEXSTUDIO_JWKS_URL`, que aponta para a chave pública do próprio nexStudio;
  - uma pasta própria, gravável;
  - os segredos que ele declarou.
- **O processo filho não recebe** banco, Redis, arquivos nem nenhum outro segredo do nexStudio.
- **Limites:** roda como `nobody` quando o nexStudio é root, e o processo do nexStudio fica protegido contra leitura
  (não despejável). Memória limitada por `SKILLS_HOSTED_MEMORY_MB` (padrão 2048), arquivos gravados até 64 MB, até
  1024 arquivos abertos e até 256 processos.
- **Isolamento:** não é real. O plugin divide com o nexStudio a rede e o kernel do pod. Por isso só donos de
  confiança entram na lista. Plugin de terceiros continua como serviço próprio.

## Segredos

Chave que é de cada pessoa (como a chave de IA dela) não é segredo do plugin: declare em `user_secrets` no manifesto
([MANIFESTO.md](MANIFESTO.md#chave-de-cada-pessoa)). O nexStudio pede a chave a cada pessoa e manda nas chamadas dela,
inclusive nas rotas de painel que passam pela rota abaixo, e o plugin sobe sem nenhuma variável. `secrets` fica só para o
que é do plugin inteiro.

Cada segredo declarado em `secrets` é lido da variável `SKILLS_PLUGIN_SECRET__<DONO>__<REPO>__<NOME>` do nexStudio.
Dono e repositório vão em maiúsculas, com o que não for letra ou número trocado por `_`. Exemplo:
`SKILLS_PLUGIN_SECRET__ERICKMB518__SKILL_CREATIVE__GOOGLE_API_KEY`.

O valor vem do cofre do SRE, entregue ao nexStudio pelo operador. Um segredo que falta impede o plugin de subir, e o
erro diz o nome da variável. O plugin nunca sobe sem ele.

## Painéis

O navegador chega aos painéis pelo nexStudio, em `/api/skills/hosted/<dono>/<repo>/<commit>/<caminho>`. Essa rota:

- é de serviço, e o plugin confere o token do painel;
- só repassa para um plugin que já está rodando, porque quem sobe o plugin é a tela, com login;
- nunca repassa o caminho do MCP nem cookies;
- acrescenta `X-User-Secrets` com as chaves da pessoa só quando o token do painel é válido e é deste mesmo plugin;
- devolve tudo com `Content-Security-Policy: sandbox allow-scripts allow-forms`. Assim, mesmo aberta fora da moldura,
  a página nunca roda com a origem do nexStudio.

## O que o operador configura

| Variável | Para quê |
|---|---|
| `SKILLS_GITHUB_OWNERS` | donos liberados (`erickmb518,nexnation`) |
| `SKILLS_PLUGIN_SECRET__…` | segredos declarados pelos plugins (cofre) |
| `SKILLS_HOSTED_DIR` | onde preparar, opcional (padrão `<tmp>/nexstudio-skills`) |
| `SKILLS_HOSTED_MEMORY_MB` | memória máxima de cada plugin, opcional (padrão 2048) |
| `SKILLS_HOSTED_JWKS_URL` | chave pública para o plugin, opcional (padrão `http://127.0.0.1:$PORT/.well-known/nexstudio-skills-jwks.json`) |

O pod também precisa alcançar `api.github.com`, `codeload.github.com` e `pypi.org` / `files.pythonhosted.org` pela
internet.
