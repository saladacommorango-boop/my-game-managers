# Demonbane PC — Tradução PT-BR e Translation Manager

Projeto de fã para a edição inglesa de **Deus Machina Demonbane para PC (2011)**, desenvolvido por GK / Gkariel Mods com auxílio de inteligência artificial, revisão manual e testes técnicos.

## Downloads

Na seção **Releases** do repositório, procure:

| Release | Tag | Conteúdo |
| --- | --- | --- |
| [Demonbane PC — Tradução PT-BR v1.0 (SFW)](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-pc-ptbr-v1.0) | `demonbane-pc-ptbr-v1.0` | Tradução pública V515 Hotfix 1, instalador unificado, menus/HUD e vídeos |
| [Demonbane PC — Translation Manager 1.0 RC8](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-manager-v1.0-rc8) | `demonbane-manager-v1.0-rc8` | Gerenciador e código-fonte |

## Tradução PT-BR

- Diálogos e narrativa classificados como SFW.
- 158 texturas de menus e HUD traduzidas.
- 50 escolhas SFW e rótulos de interface.
- Três cenas animadas legendadas para PC.
- Revisão técnica de quebras de linha, sobreposições e comandos de texto.
- CSV e aplicador compatível com a edição indicada.

### Instalação unificada — V515 Hotfix 1

1. Baixe o [instalador unificado SFW — Hotfix 1](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-pc-ptbr-v1.0).
2. Requer a edição inglesa de PC de 2011 e Python 3.9+ com Tkinter no Windows.
3. Feche o jogo e extraia o ZIP fora da pasta do jogo.
4. Execute `INSTALAR_TUDO.bat` e selecione a pasta com `nss.npa`, `db_usa.exe`, `cg.npa` e `DX`.
5. Clique em **INSTALAR TUDO** para instalar textos, 158 texturas e três vídeos. Também é possível selecionar componentes separadamente.
6. Para desfazer, execute o mesmo programa e use **RESTAURAR TUDO** ou restaure os componentes selecionados.

O backup fica em `BACKUP_DEMONBANE_PC_PTBR_V515_UNIFICADO`. Não apague essa pasta. Restaure os originais antes de utilizar o instalador em uma base anteriormente modificada. Reserve espaço para a geração temporária do CG e os backups.

**Hotfix 1:** corrige a validação de 4.430 variações de pontuação da tradução. A geração foi validada com o NSS original exato, 34.603 registros SFW e 31.880 comandos `<k>` preservados. O teste conjunto usou CG sintético e vídeos originais simulados; a reprodução e compatibilidade integral no jogo ainda requerem confirmação local.

O [gerenciador RC8 com código-fonte](https://github.com/saladacommorango-boop/my-game-managers/releases/tag/demonbane-manager-v1.0-rc8) é opcional e tem release separada.

### Aviso sobre a versão NSFW

A versão integral da tradução, incluindo os textos adultos, **existe e também possui instalador unificado**, mas não está disponível no GitHub porque o autor ainda não encontrou um local adequado para publicá-la.

A edição SFW não inclui traduções classificadas como +18 ou de classificação incerta; ela **não censura nem remove o conteúdo adulto da cópia original do jogo**.

## Translation Manager 1.0 RC8

Editor offline para criar e revisar traduções, sem necessidade de conexão à internet, inteligência artificial ou bibliotecas instaladas via pip.

### Funcionalidades

- Leitura de `nss.npa` original ou modificado compatível.
- Importação e exportação de CSV UTF-8; projetos locais em JSON.
- Filtros de tradução e pendências técnicas, busca global, substituição com prévia e edição individual.
- Identificação dos tipos de caixas NSS quando há correspondência com o mapa estrutural.
- Preservação de quebras de linha e marcadores de segmentos durante a geração.
- Validação de IDs, hashes, comandos e codificação.
- Criação de novo NPA a partir de base original ou modificada.
- Criação de instalador ZIP, com opção de geração do executável compatível com acentos PT-BR.
- Importação de um mesmo CSV com hashes originais em bases modificadas estruturalmente compatíveis (RC8).

### Executar

No Windows, instale [Python](https://www.python.org/) 3.9+ com Tkinter. Extraia todos os arquivos do gerenciador na mesma pasta e execute:

- `START_MANAGER.bat`, ou
- `python demonbane_manager.py`

Não é necessário compilar o programa.

Abra o `nss.npa`, importe o CSV, selecione a coluna de tradução e confira os registros e as pendências. Na criação de NPA ou instalador, escolha se deseja incluir a adaptação do executável. A seleção de EXE é opcional; sem essa adaptação, seu jogo precisa já estar preparado para exibir acentos PT-BR.

### CSV

Formato mínimo:

```csv
id;hash_en;pt
```

Use os identificadores e hashes exportados pelo gerenciador; não invente nem renumere IDs. `text_id` é opcional. São aceitos ponto e vírgula, vírgula ou tabulação e campos multilinha entre aspas. Use UTF-8. Preserve os marcadores `<<TRECHO_002>>` e seguintes, os comandos `<k>`, tags de voz e outros comandos do motor. O RC8 não faz refluxo automático na reinserção.

O modo de geração com pendências requer confirmação e não ignora verificações obrigatórias de identidade, segmentos e codificação. Verifique as pendências antes de publicar uma tradução. O mapa de caixas é informativo; caixas desconhecidas exigem conferência em jogo.

### Compatibilidade

Somente a edição inglesa de PC (2011), com bases originais ou modificadas estruturalmente compatíveis. Não é compatível com as versões japonesas ou com a edição PS2.

Hashes SHA-256 da base suportada:

- `nss.npa` original: `cc3363b96a7f23951bab2f097ec36c2e724a75d47e6bd5b20b7c5ea8bb64978d`
- `db_usa.exe` original: `262d3cba2c08e2339ccd7f12967a173b427b82b4dd7bf8dce0dd453a5d4d8ae6`
- `db_usa.exe` após patch V3.1: `b534be7a41e5d45a79132bf02291b823609a19c7ff843401899fda95dd4a190c`

Não force a instalação se a verificação falhar. Faça backup dos arquivos e dos projetos.

### Código-fonte e arquivos de suporte

O fonte Python é distribuído junto do gerenciador:

| Arquivo | Finalidade |
| --- | --- |
| `demonbane_manager.py` | Interface Tkinter |
| `manager_core.py` | Projetos, CSV, busca e geração |
| `demonbane_npa.py` | Leitura e reinserção no NPA |
| `demonbane_patchlib.py` | Validação e aplicação de patches |
| `demonbane_instalador.py`, `modified_installer.py` | Instaladores |
| `engine_v19_core.py`, `engine_v31_patch.py` | Adaptação de fonte e executável |
| `hook_ansi_unicode_x86.bin` | Pequeno hook binário auxiliar da adaptação de acentos |
| `portable_index.json.gz` | Índice de IDs, hashes e metadados estruturais, sem falas |
| `MAPA_CAIXAS_POR_ID.csv` | Metadados de caixas |
| `CSV_TEMPLATE.csv` | Modelo vazio de CSV |
| `test_manager.py`, `test_rc7.py`, `test_rc8.py` | Testes automatizados |

**Não remova** os arquivos auxiliares de compatibilidade. O hook binário é mantido do RC8; seu fonte Assembly separado não está incluído.

Para executar os testes a partir da pasta do gerenciador:

```sh
python -m unittest discover -p "test_*.py"
```

Os testes sintéticos não requerem o jogo. Os casos que verificam o EXE real são pulados quando as cópias locais de teste não estão disponíveis. A compatibilidade do RC8 foi verificada offline com 38.332 registros em bases fornecidas pelo usuário. O gerenciador continua sendo um release candidate; testes locais no Windows e no jogo são recomendados.

## Problemas e sugestões

Abra uma Issue informando a versão, o erro apresentado e se o seu NPA é original ou modificado. Não publique cópias de arquivos do jogo, roteiros extraídos, conteúdo privado ou traduções adultas nas Issues.

## Créditos

GK / Gkariel Mods — projeto de fã não oficial, desenvolvido com auxílio de IA.
Demonbane e seus respectivos materiais pertencem aos titulares dos direitos. O gerenciador não inclui o jogo, os executáveis originais, NPA integral, falas extraídas nem a tradução.
