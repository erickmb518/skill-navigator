# -*- coding: utf-8 -*-
"""
navigator_core/assist_more.py - Tools of the browsing assistant across tabs and rows (0.10): read the other open
tabs (compare them, copy a record from one into the form of another), look at the screen (charts, images, PDFs) and
repeat a task for each row of a spreadsheet (batch). The plugin only declares them and writes the guidance; the
extension runs them, asks the person and keeps the screenshot only for the latest turn.
"""
from typing import List

from navigator_core.agent.tools import _obj
from navigator_core.providers.base import ToolSpec

MAX_BATCH_ROWS = 500

TABS_LIST = ToolSpec(
    "tabs_list",
    "Lista as abas abertas na janela da pessoa (número, título e endereço). Use antes de 'tab_read' para comparar "
    "páginas ou para trazer dados de outra aba.",
    _obj({"filter": {"type": "string", "description": "Texto para filtrar por título ou endereço (vazio = todas)."}},
         []))

TAB_READ = ToolSpec(
    "tab_read",
    "Lê outra aba aberta, sem mudar de aba e sem agir nela. Os números entre colchetes dessa leitura NÃO servem para "
    "clicar ou escrever: as ações valem só na aba da pessoa (a da conversa).",
    _obj({"tab": {"type": "integer", "description": "Número da aba que 'tabs_list' mostrou."},
          "part": {"type": "integer", "description": "Parte da leitura, quando ela vier dividida (padrão 1)."}},
         ["tab"]))

SEE_SCREEN = ToolSpec(
    "see_screen",
    "Tira uma foto do que aparece agora na aba da pessoa e olha a imagem. Use quando ler o texto não basta: gráfico, "
    "imagem, mapa, PDF aberto no navegador, página desenhada ou texto que não veio na leitura. Gasta mais que ler: "
    "leia a página primeiro.",
    _obj({"why": {"type": "string", "description": "O que você procura na imagem (curto)."}}, ["why"]))

BATCH_START = ToolSpec(
    "batch_start",
    "Repete uma tarefa para cada linha de uma planilha, nesta aba (ex.: cadastrar 50 leads num portal). A pessoa "
    "aprova o lote; a primeira linha roda com ela olhando (as ações sensíveis pedem aprovação) e, se ela confirmar, "
    "as outras seguem sozinhas. No fim sai um relatório com as linhas feitas e as com erro, que volta para você.",
    _obj({"task": {"type": "string", "description": "Instrução para UMA linha, completa e sem depender desta "
                   "conversa: onde começar, o que preencher com quais colunas ({Nome}, {Telefone}) e como saber que "
                   "deu certo (ex.: 'Clique em Novo Lead, preencha Nome com {Nome} e Telefone com {Telefone}, salve "
                   "e confira a mensagem Lead criado')."},
          "summary": {"type": "string", "description": "Resumo curto para a pessoa aprovar (até 120 caracteres)."},
          "source": {"type": "string", "enum": ["attached", "table", "text"],
                     "description": "attached: a planilha que a pessoa anexou no painel; table: a tabela que você "
                     "montou com 'table_add' nesta conversa; text: as linhas em 'csv'."},
          "csv": {"type": "string", "description": "Só com source=text: as linhas que a pessoa colou, com a primeira "
                  "linha de títulos, separadas por ponto e vírgula, vírgula ou tabulação."},
          "start_url": {"type": "string", "description": "Endereço aberto antes de cada linha (vazio = cada linha "
                        "começa na página em que a anterior terminou)."}},
         ["task", "summary", "source"]))

ROW_RESULT = ToolSpec(
    "row_result",
    "Encerra esta linha do lote: diz se deu certo e o que aconteceu.",
    _obj({"ok": {"type": "boolean", "description": "true só se a tarefa da linha foi feita e conferida na página."},
          "note": {"type": "string", "description": "Curto (até 200 caracteres): o que confirmou o sucesso ou o que "
                   "impediu (ex.: 'Telefone recusado: formato inválido')."}},
         ["ok", "note"]))


def more_tools(mode: str, scheduled: bool) -> List[ToolSpec]:
    """Tabs and screen only with a person (a scheduled run works in a background tab, which cannot be photographed);
    the batch only in Agir."""
    if scheduled:
        return []
    return [TABS_LIST, TAB_READ, SEE_SCREEN] + ([BATCH_START] if mode == "act" else [])


def more_prompt(mode: str, scheduled: bool) -> List[str]:
    """Guidance lines for the tools of this module (a person in the panel)."""
    if scheduled:
        return []
    lines = [
        "Outras abas: 'tabs_list' e 'tab_read' leem as abas abertas sem sair desta. Para comparar ('compare os preços "
        "destas abas'), leia cada uma e responda com uma tabela em Markdown (ou use 'table_add' se a pessoa quiser a "
        "planilha), dizendo de qual aba veio cada linha e o que não foi encontrado. Para passar um cadastro de uma aba "
        "para o formulário desta, leia a outra aba e escreva aqui, campo por campo, só com os valores lidos.",
        "Se ler o texto não bastar (gráfico, imagem, mapa, PDF aberto no navegador), use 'see_screen'.",
    ]
    if mode == "act":
        lines.append("Planilha ('cadastre estes leads', 'faça isto para cada linha'): use 'batch_start' com a tarefa "
                     "de uma linha; não faça linha por linha você mesmo. Teste na página antes, se não souber os "
                     "passos. A planilha vem do anexo da pessoa, da tabela da conversa ou do texto colado.")
    else:
        lines.append("Para repetir algo em cada linha de uma planilha, a pessoa precisa trocar para o modo Agir.")
    return lines


def batch_row_prompt() -> str:
    """The rules of one row of a batch (the person approved the batch; nobody may be looking)."""
    return ("ESTA É UMA LINHA DE UM LOTE que a pessoa aprovou: a mensagem traz a linha e a tarefa. Faça só a tarefa, "
            "com os valores desta linha, sem perguntar nada. Se algo impedir (campo recusado, página diferente, valor "
            "faltando, ação recusada), não improvise nem invente valor: termine com 'row_result' ok=false dizendo o "
            "quê. Ao terminar, confira na página e termine com 'row_result'.")


def keep_watch_prompt() -> str:
    """The rule of a watch that keeps going after notifying (several conversations, a queue)."""
    return ("Esta vigia continua depois de avisar: met=true só se houver algo NOVO desde a conferência anterior (o "
            "que ela já viu já foi avisado). Em 'observation', liste o estado de agora para a próxima comparar (ex.: "
            "cada conversa com mensagem nova: nome, última mensagem e hora). Em 'message', diga só o que é novo.")
