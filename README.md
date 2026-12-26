# Gkariel Mods — Traduções PT-BR e Gerenciadores

Projetos comunitários independentes para tradução e modificação de jogos de PC e PlayStation 2. Aqui você encontra **traduções prontas para instalar** e **gerenciadores para criar suas próprias modificações**.

[Releases e downloads](https://github.com/saladacommorango-boop/my-game-managers/releases) · [Reportar um problema](https://github.com/saladacommorango-boop/my-game-managers/issues)

## Gerenciadores disponíveis

| Jogo | Versão | Funcionalidades | Download e documentação |
| --- | --- | --- | --- |
| **BlazBlue: Centralfiction** | V007 Beta | Textos, CSV, fontes PT-BR opcionais, exportação Drag and Drop e instalador | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/blazblue-v007) · [Documentação e código](BlazBlue-Centralfiction/) |
| **Nitroplus Blasterz: Heroines Infinite Duel** | V1.18 Experimental | Textos, fontes, texturas compatíveis, atlas somente leitura, Drag and Drop e instalador diferencial | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/nitroplus-v1.18) · [Documentação e código](Nitroplus-Blasterz/) |
| **Onechanbara Z2: Chaos** | V1.7 Experimental | Edição de textos, CSV, indicador de bytes e exportação de CAT; opção de exceder bytes com risco de corrupção | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/onechanbara-v1.7) · [Avisos e documentação](onechanbara/) |
| **Way of the Samurai 4** | V1.5.4 Experimental | Textos, CSV, ZIP de tradução, texturas compatíveis, exportação dos arquivos modificados e instalador com backup/restauração | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/wots4-manager-v1.5.4) |
| **Tokyo Necro (PC)** | V1.0 Beta 2 | Editor de textos, importação/exportação CSV e ferramentas para gerar mods e instaladores | [Gerenciador e código-fonte](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/tokyo-necro-manager-v1.0-beta2) |

## Requisitos dos gerenciadores

Para os gerenciadores baseados em Python, instale o [Python para Windows](https://www.python.org/downloads/windows/) com Tcl/Tk (Tkinter). Confira os requisitos específicos de cada ferramenta; os pacotes prontos de tradução não exigem Python.

| Gerenciador | Requisitos | Instalação das dependências |
| --- | --- | --- |
| **BlazBlue V007** | Python 3.10+ e Tkinter. Para gerar fontes PT-BR: [NumPy](https://pypi.org/project/numpy/) ≥ 1.24 e [Pillow](https://pypi.org/project/Pillow/) ≥ 10.0 | Execute `INSTALAR_DEPENDENCIAS_FONTES.bat` para fontes. [Script](BlazBlue-Centralfiction/codigos/INSTALAR_DEPENDENCIAS_FONTES.bat) · [requirements-fontes.txt](BlazBlue-Centralfiction/codigos/requirements-fontes.txt) |
| **Nitroplus V1.18** | Python 3 e Tkinter; [Pillow](https://pypi.org/project/Pillow/) ≥ 10.3 para texturas | Execute `INSTALAR_DEPENDENCIAS.bat`. [Script](Nitroplus-Blasterz/codigos/INSTALAR_DEPENDENCIAS.bat) · [requirements-texturas.txt](Nitroplus-Blasterz/codigos/requirements-texturas.txt) |
| **Onechanbara V1.7** | Python 3 com Tkinter; arquivos originais compatíveis do jogo | Execute `INICIAR_EDITOR.bat` após extrair o ZIP. Modo de excesso de bytes é experimental e desativado por padrão. |
| **Way of the Samurai 4 V1.5.4** | Python 3 com Tkinter; instalação PC compatível e arquivos originais do jogo | Extraia o ZIP e siga `LEIA_PRIMEIRO.txt` para iniciar, importar traduções e exportar mods. |
| **Tokyo Necro V1.0 Beta 2** | Arquivos compatíveis da edição JAST; requisitos específicos descritos no ZIP do gerenciador | Extraia o ZIP, leia as instruções incluídas e use uma cópia de segurança dos arquivos originais. A compatibilidade com a versão JAST adquirida oficialmente ainda não foi confirmada. |

### Como começar

1. Baixe o gerenciador na Release correspondente e extraia o ZIP fora da pasta do jogo.
2. Instale Python e outras dependências **somente se** forem exigidas pelo gerenciador escolhido.
3. Execute `ABRIR_GERENCIADOR.bat` (BlazBlue) ou `INICIAR_EDITOR.bat` (Nitroplus e Onechanbara). Para WOTS4 e Tokyo Necro, siga as instruções do pacote correspondente.
4. Leia as instruções do projeto para importar os originais, editar e exportar com segurança.

Os gerenciadores são experimentais. Consulte os formatos suportados e as limitações de cada projeto antes de exportar.

## Traduções PT-BR independentes

Não precisam de gerenciador, Python ou ModLoad.

| Jogo | Versão | Instalação | Download |
| --- | --- | --- | --- |
| **Onechanbara Z2: Chaos** | V1.0 Experimental | Drag and Drop; somente textos, sem texturas | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/onechanbara-ptbr-v1.0) |
| **Playboy: The Mansion (PS2)** | V1.0 (V126) Experimental | Reinseridor CSV de ISO; Windows 10/11, PowerShell 5.1; USA / NTSC-U, SLUS-20988 | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/playboy-ps2-ptbr-v1.0) |
| **Dead or Alive 5 Last Round** | V5.2 Experimental | Drag and Drop; substituição de `message.lnk`; selecionar idioma espanhol | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/doa5-ptbr-v5.2) |
| **Tokyo Necro (PC) — SFW** | V1.0 Beta 2 | Instalador da tradução PT-BR, incluindo textos não explícitos e recursos de interface; cenas com texto explícito permanecem no idioma original | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/tokyo-necro-ptbr-v1.0-beta2) |
| **Demonbane (PS2)** | V1.0 (V032) | Instalador direto na ISO japonesa DX Pack (SLPM-65490); diálogos, escolhas e cinco vídeos legendados | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-ps2-ptbr-v1.0) · [Documentação](Demonbane-PS2/) |
| **Mitsurugi Kamui Hikae (PC)** | V1.0 (V003) — Pré-release | Instalador diferencial por BAT, com backup automático; textos, menus, acentos e configurador em PT-BR; tradução com auxílio de IA | [Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/mitsurugi-kamui-hikae-ptbr-v1.0) |

**Tokyo Necro — aviso de compatibilidade:** desenvolvido com base nos arquivos da edição JAST 1.01; **ainda não foi validado numa instalação original adquirida diretamente da JAST**. A edição padrão da Steam não é suportada. O pacote SFW não inclui o jogo completo e não altera a classificação indicativa nem os demais conteúdos do jogo. Se você possui a versão original da JAST, informe os resultados dos testes pelas [Issues](https://github.com/saladacommorango-boop/my-game-managers/issues).

Para Playboy, extraia o ZIP e arraste a ISO original sobre `INSTALAR_ARRASTE_A_ISO_AQUI.bat`. O pacote não inclui a ISO nem arquivos completos do jogo. Alguns balões de ações permanecem em inglês; a validação final no PS2 está pendente.

**Demonbane (PS2) — dossiê técnico:** não será desenvolvido um gerenciador gráfico oficial para PS2. Em seu lugar, o arquivo `DEMONBANE_PS2_DOSSIE_TECNICO_V001.zip` foi preparado para distribuição junto à [release da tradução](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-ps2-ptbr-v1.0). Inclui documentação da ISO, formatos PCK/AFS/SFD, codificação, fontes, caixas de diálogo, escolhas, código de referência do instalador, ferramentas de laboratório, testes e um guia para continuar o projeto com auxílio de IA. É material técnico para quem deseja desenvolver suas próprias ferramentas, sem arquivos completos do jogo. Não é necessário para instalar a tradução.

Para Mitsurugi Kamui Hikae, extraia o ZIP e arraste a pasta do jogo sobre `INSTALAR_ARRASTE_PASTA_AQUI.bat`. Requer uma instalação compatível da versão PC e Windows com PowerShell 5.1. A tradução foi feita com auxílio de IA e pode apresentar erros de interpretação ou formatação.

As traduções são projetos pessoais de **GK / Gkariel Mods**. A versão V5.2 de DOA5 não foi novamente validada em jogo após a reorganização do pacote.

## Projetos planejados

| Jogo | Conteúdo |
| --- | --- |
| Demonbane (PC) | Gerenciador da visual novel |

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

Gkariel Mods provides unofficial Brazilian Portuguese (PT-BR) fan translations and PC and PlayStation 2 modding tools.

**Available managers:** [Tokyo Necro Manager V1.0 Beta 2](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/tokyo-necro-manager-v1.0-beta2) (CSV/text editor, mod tools, public source archive), [Way of the Samurai 4 V1.5.4 Experimental](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/wots4-manager-v1.5.4) (text/CSV/ZIP, modified-file export and installer), [BlazBlue Centralfiction V007 Beta](BlazBlue-Centralfiction/) (text editor and optional Brazilian Portuguese glyph generation), [Nitroplus Blasterz V1.18 Experimental](Nitroplus-Blasterz/) (text and supported texture editor), and [Onechanbara Z2: Chaos V1.7 Experimental](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/onechanbara-v1.7) (text/CSV editor and CAT export). The Onechanbara option to exceed original byte limits is unsafe and may corrupt game files. Python with Tkinter is required for Python-based managers; see the requirements table above for details.

**Standalone translations:** [Tokyo Necro PT-BR SFW V1.0 Beta 2](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/tokyo-necro-ptbr-v1.0-beta2), Onechanbara Z2: Chaos V1.0 and Dead or Alive 5 Last Round V5.2 Experimental. [Playboy: The Mansion (PS2) v1.0 Experimental](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/playboy-ps2-ptbr-v1.0) uses a standalone ISO patcher for the USA / NTSC-U release (SLUS-20988), Windows 10/11 and PowerShell 5.1. No manager, Python or modloader required.

**Tokyo Necro compatibility:** based on JAST edition v1.01 files; not yet confirmed on an officially purchased JAST installation. Standard Steam edition is unsupported. The SFW patch leaves sexually explicit text in its original language and does not remove adult game content.

**Demonbane (PS2):** [PT-BR v1.0 Release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-ps2-ptbr-v1.0) · [Documentation](Demonbane-PS2/) — standalone ISO installer for the Japanese DX Pack (SLPM-65490), with translated dialogue, choices and five subtitled videos. Full campaign testing remains pending.

**Mitsurugi Kamui Hikae (PC):** [PT-BR v1.0 (V003) pre-release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/mitsurugi-kamui-hikae-ptbr-v1.0) — AI-assisted translation of text, menus and the configuration tool. Standalone differential BAT installer with automatic backups; no Python required.

Planned: Demonbane PC manager. No official PS2 manager is planned; instead, the separate PS2 technical dossier (`DEMONBANE_PS2_DOSSIE_TECNICO_V001.zip`) is intended to accompany the [translation release](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-ps2-ptbr-v1.0). It includes format documentation, installer reference code, lab tools, tests and an AI-assisted development guide. It is not required to install the translation.

See [Releases](https://github.com/saladacommorango-boop/my-game-managers/releases) for downloads and compatibility notes. Always back up the original game files. These are unofficial community projects.
