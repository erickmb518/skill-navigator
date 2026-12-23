# -*- coding: utf-8 -*-
"""
navigator_core/agent/tools.py - The browser tools the model sees, by mode.

``ask`` only reads (it may open pages inside the allowed domains, but never clicks, types or chooses); ``act`` adds the
actions. Every run ends with ``finish``; with a ``fields`` output its ``data`` argument follows the task's fields.
"""
from typing import Any, Dict, List

from navigator_core.providers.base import ToolSpec
from navigator_core.task import Task

READ_TOOLS = ("read_page", "find_text", "scroll", "navigate", "go_back", "finish")
ACT_TOOLS = READ_TOOLS + ("click", "type_text", "select_option", "press_key", "wait")

_TYPES = {"string": {"type": "string"}, "number": {"type": "number"}, "boolean": {"type": "boolean"},
          "list": {"type": "array", "items": {"type": "string"}}}


def _obj(properties: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


_REF = {"type": "integer", "description": "Número do elemento entre colchetes na última leitura da página."}

_SPECS: Dict[str, ToolSpec] = {
    "read_page": ToolSpec("read_page", "Lê a página atual de novo (os números dos elementos mudam a cada leitura). "
                          "Páginas longas vêm em partes; peça a parte seguinte com 'part'.",
                          _obj({"part": {"type": "integer", "description": "Parte da página, a partir de 1."}}, [])),
    "find_text": ToolSpec("find_text", "Procura um texto na última leitura da página e devolve as linhas que o têm.",
                          _obj({"query": {"type": "string", "description": "Texto a procurar."}}, ["query"])),
    "scroll": ToolSpec("scroll", "Rola a página para carregar ou mostrar mais conteúdo; depois leia a página.",
                       _obj({"direction": {"type": "string", "enum": ["down", "up"]}}, ["direction"])),
    "navigate": ToolSpec("navigate", "Abre um endereço (só dentro dos domínios permitidos da tarefa).",
                         _obj({"url": {"type": "string", "description": "Endereço completo https://..."}}, ["url"])),
    "go_back": ToolSpec("go_back", "Volta para a página anterior.", _obj({}, [])),
    "click": ToolSpec("click", "Clica num elemento da página pelo número.", _obj({"ref": _REF}, ["ref"])),
    "type_text": ToolSpec("type_text", "Escreve num campo (substitui o que havia). 'submit' aperta Enter depois.",
                          _obj({"ref": _REF, "text": {"type": "string", "description": "Texto a escrever."},
                                "submit": {"type": "boolean", "description": "Apertar Enter ao final."}},
                               ["ref", "text"])),
    "select_option": ToolSpec("select_option", "Escolhe uma opção de uma lista (combobox) pelo texto da opção.",
                              _obj({"ref": _REF, "option": {"type": "string", "description": "Texto da opção."}},
                                   ["ref", "option"])),
    "press_key": ToolSpec("press_key", "Aperta uma tecla na página (Enter, Escape, Tab, ArrowDown...).",
                          _obj({"key": {"type": "string", "description": "Nome da tecla."}}, ["key"])),
    "wait": ToolSpec("wait", "Espera a página terminar de carregar algo (até 10 segundos).",
                     _obj({"seconds": {"type": "integer", "description": "De 1 a 10."}}, ["seconds"])),
}


def finish_spec(task: Task) -> ToolSpec:
    """The ``finish`` tool; with a ``fields`` output, ``data`` has one property per field of the task."""
    properties: Dict[str, Any] = {
        "outcome": {"type": "string", "enum": ["done", "incomplete"],
                    "description": "'done' quando o objetivo foi cumprido; 'incomplete' quando não deu."},
        "answer": {"type": "string", "description": "Resposta para a pessoa, em português, em Markdown simples."},
        "reason": {"type": "string", "description": "Quando 'incomplete': o que impediu de terminar."},
    }
    required = ["outcome", "answer"]
    if task.output == "fields":
        fields = {f.name: {**_TYPES.get(f.type, _TYPES["string"]), "description": f.description or f.name}
                  for f in task.output_fields}
        properties["data"] = {"type": "object", "properties": fields,
                              "description": "Os campos pedidos pela tarefa. Campo não encontrado fica de fora."}
        required.append("data")
    description = ("Termina a tarefa e entrega o resultado. Chame só quando tiver a resposta ou quando não houver "
                   "como continuar.")
    return ToolSpec("finish", description, _obj(properties, required))


def tools_for(task: Task) -> List[ToolSpec]:
    """The tools of the task's mode, ``finish`` last."""
    names = ACT_TOOLS if task.mode == "act" else READ_TOOLS
    return [_SPECS[n] for n in names if n != "finish"] + [finish_spec(task)]
