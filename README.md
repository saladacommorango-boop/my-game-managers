# Gkariel Mods — Traduções PT-BR e Gerenciadores

Projetos comunitários independentes para tradução e modificação de jogos de PC. Aqui você encontra **traduções prontas para instalar** e **gerenciadores para criar suas próprias modificações**.

[Releases e downloads](https://github.com/saladacommorango-boop/my-game-managers/releases) · [Reportar um problema](https://github.com/saladacommorango-boop/my-game-managers/issues)

## Gerenciadores disponíveis

| Jogo | Versão | Funcionalidades | Download e documentação |
| --- | --- | --- | --- |
| **BlazBlue: Centralfiction** | V007 Beta | Textos, CSV, fontes PT-BR opcionais, exportação Drag and Drop e instalador | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/blazblue-v007) · [Documentação e código](BlazBlue-Centralfiction/) |
| **Nitroplus Blasterz: Heroines Infinite Duel** | V1.18 Experimental | Textos, fontes, texturas compatíveis, atlas somente leitura, Drag and Drop e instalador diferencial | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/nitroplus-v1.18) · [Documentação e código](Nitroplus-Blasterz/) |
| **Onechanbara Z2: Chaos** | V1.7 Experimental | Edição de textos, CSV, indicador de bytes e exportação de CAT; opção de exceder bytes com risco de corrupção | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/onechanbara-v1.7) · [Avisos e documentação](onechanbara/) |

## Requisitos dos gerenciadores

Instale o [Python para Windows](https://www.python.org/downloads/windows/) com Tcl/Tk (Tkinter) e use uma cópia compatível dos arquivos originais do seu jogo. Não é necessário instalar dependências para usar as traduções prontas abaixo.

| Gerenciador | Requisitos | Instalação das dependências |
| --- | --- | --- |
| **BlazBlue V007** | Python 3.10+ e Tkinter. Para gerar fontes PT-BR: [NumPy](https://pypi.org/project/numpy/) ≥ 1.24 e [Pillow](https://pypi.org/project/Pillow/) ≥ 10.0 | Execute `INSTALAR_DEPENDENCIAS_FONTES.bat` para fontes. [Script](BlazBlue-Centralfiction/codigos/INSTALAR_DEPENDENCIAS_FONTES.bat) · [requirements-fontes.txt](BlazBlue-Centralfiction/codigos/requirements-fontes.txt) |
| **Nitroplus V1.18** | Python 3 e Tkinter; [Pillow](https://pypi.org/project/Pillow/) ≥ 10.3 para texturas | Execute `INSTALAR_DEPENDENCIAS.bat`. [Script](Nitroplus-Blasterz/codigos/INSTALAR_DEPENDENCIAS.bat) · [requirements-texturas.txt](Nitroplus-Blasterz/codigos/requirements-texturas.txt) |
| **Onechanbara V1.7** | Python 3 com Tkinter; arquivos originais compatíveis do jogo | Execute `INICIAR_EDITOR.bat` após extrair o ZIP. Modo de excesso de bytes é experimental e desativado por padrão. |

### Como começar

1. Baixe o gerenciador na Release correspondente e extraia o ZIP fora da pasta do jogo.
2. Instale o Python e as dependências necessárias à ferramenta.
3. Execute `ABRIR_GERENCIADOR.bat` (BlazBlue) ou `INICIAR_EDITOR.bat` (Nitroplus e Onechanbara).
4. Leia as instruções do projeto para importar os originais, editar e exportar com segurança.

Os gerenciadores são experimentais. Consulte os formatos suportados e as limitações de cada projeto antes de exportar.

## Traduções PT-BR independentes

Não precisam de gerenciador, Python ou ModLoad.

| Jogo | Versão | Instalação | Download |
| --- | --- | --- | --- |
| **Onechanbara Z2: Chaos** | V1.0 Experimental | Drag and Drop; somente textos, sem texturas | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/onechanbara-ptbr-v1.0) |
| **Dead or Alive 5 Last Round** | V5.2 Experimental | Drag and Drop; substituição de `message.lnk`; selecionar idioma espanhol | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/doa5-ptbr-v5.2) |

As traduções são projetos pessoais de **GK / Gkariel Mods**. A versão V5.2 de DOA5 não foi novamente validada em jogo após a reorganização do pacote.

## Projetos planejados

| Jogo | Conteúdo |
| --- | --- |
| Tokyo Necro | Gerenciador de textos da visual novel |
| Demonbane | Gerenciador de textos da visual novel |

A presença de um projeto nesta lista não significa que já exista uma versão pública disponível.

## Segurança e compatibilidade

- Faça backup dos arquivos originais antes de instalar qualquer tradução ou mod.
- Leia as instruções e avisos de compatibilidade da Release correspondente.
- Versões experimentais podem conter falhas e não têm funcionamento garantido em todas as versões do jogo.
- É necessário possuir uma instalação compatível do jogo. Os gerenciadores não incluem cópias completas dos jogos.
- Para contribuir, consulte os guias técnicos e o código-fonte de cada gerenciador. Não anexe arquivos proprietários do jogo em issues públicas.

## Créditos

**GK / Gkariel Mods** — traduções e ferramentas comunitárias independentes. Os jogos e seus recursos pertencem aos respectivos titulares. Sem vínculo oficial com desenvolvedoras e distribuidoras.

---

## English

Gkariel Mods provides unofficial Brazilian Portuguese (PT-BR) fan translations and PC game modding tools.

**Available managers:** [BlazBlue Centralfiction V007 Beta](BlazBlue-Centralfiction/) (text editor and optional Brazilian Portuguese glyph generation), [Nitroplus Blasterz V1.18 Experimental](Nitroplus-Blasterz/) (text and supported texture editor), and [Onechanbara Z2: Chaos V1.7 Experimental](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/onechanbara-v1.7) (text/CSV editor and CAT export). The Onechanbara option to exceed original byte limits is unsafe and may corrupt game files. [Python](https://www.python.org/downloads/windows/) with Tkinter is required; see the requirements table above for NumPy/Pillow dependencies.

**Standalone translations:** Onechanbara Z2: Chaos V1.0 and Dead or Alive 5 Last Round V5.2 Experimental. No manager, Python or modloader required.

See [Releases](https://github.com/saladacommorango-boop/my-game-managers/releases) for downloads and compatibility notes. Always back up the original game files. These are unofficial community projects.
