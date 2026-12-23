# Origem das ideias

O desenho do agente foi inspirado no **WebBrain** (<https://github.com/webbrain-one/webbrain>, de Emre Sokullu), uma
extensão de navegador de código aberto licenciada sob GPL-3.0-or-later:

- ler a página como uma lista de elementos com números (refs) e agir por esses números;
- separar o modo só de leitura do modo que age;
- tratar ações que comprometem algo (comprar, enviar, excluir) de forma separada;
- marcar o texto das páginas como conteúdo não confiável para o modelo.

**Nenhum código do WebBrain foi copiado.** Este plugin é uma implementação própria em Python (e um script de leitura
da página em JavaScript escrito do zero), que roda no servidor e não no navegador da pessoa. Ao evoluir o plugin,
mantenha essa separação: ideias, sim; código do WebBrain, não.
