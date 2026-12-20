# Guia técnico — V1.18

## Organização
| Arquivo | Responsabilidade |
|---|---|
| Nitroplus_Editor.py | Entrada CLI e GUI Tkinter; coordena módulos de texto, projeto e textura. |
| nitro_core.py | Parser/serializador TDF, marcadores, CSV, fontes BMF, validação, backups e instalação. |
| nitro_sources.py | Localiza, importa e guarda fontes originais verificadas. |
| nitro_project.py | Projeto .ntproj, tradução editável, validação da estrutura e importação de TDF. |
| nitro_installed.py / nitro_patch10.py | Importação de tradução instalada e patch diferencial 1.0 fornecido pelo usuário. |
| nitro_drag_drop.py | Geração de ZIP completo local com data/, sem modloader ou instalação automática. |
| nitro_export_installer.py / MODELO_INSTALADOR.html | Deltas NTPD e instalador HTML independente. |
| nitro_textures.py / nitro_texture_ui.py | Catálogo, prévias, projeto .nttex, edição reconhecida e reconstrução separada. |
| nitro_texture_formats.py | Leitura de formatos de imagem, quadros, paletas e seções. |
| nitro_sprite_probe.py | Classificação de candidatos, sem afirmar decodificação. |
| nitro_atlas.py | Leitura de atlas e recortes coloridos, correspondência heurística de paletas. |
| nitro_container.py / nitro_container_ui.py | Árvore de contêineres, offsets, prévias e exportação sob demanda. |
| TESTAR_*.py | Testes reproduzíveis, sem arquivos do jogo; aceitam amostras locais opcionais. |

## Fluxo de texto
1. O usuário fornece os originais. `KNOWN_SHA` em nitro_core.py identifica a versão compatível. O japonês é referência opcional; EN é a base.
2. `parse_tdf` constrói três seções com 1.142, 1.059 e 1.991 entradas. O identificador lógico é a seção e o índice; ordem e marcadores devem permanecer estáveis.
3. A GUI ou CLI importa alterações CSV/projeto. Preservar a distinção entre texto vazio e exclusão explícita, além dos comandos internos.
4. `make_build` valida e reconstrói; as fontes BMF podem receber as adaptações conhecidas para acentos.
5. A saída é separada ou instalada somente pelo fluxo com backup. Não desabilite verificações de hash para aceitar uma versão desconhecida; adicione suporte após validar o layout e os hashes da nova versão.

## Exportação diferencial
O delta NTPD v1 usa cabeçalho com tamanhos original/destino e operações de cópia e literais. A reconstrução é verificada antes de compactar. O exportador grava manifesto, patches gzip e HTML, substituindo as constantes META e PATCHES. O modelo distribuído não contém patches pré-carregados. Não execute o HTML de modelo diretamente.

## Exportação Drag and Drop
Reutiliza create_outputs para textos/fontes e rebuild para texturas. Confere hashes, exclui arquivos binariamente idênticos e rejeita colisões, caminhos inválidos e saídas dentro da origem. O ZIP contém apenas data/ e arquivos alterados, sem manifesto ou instalador. Use TESTAR_DRAG_DROP.py (TDF/BMF simulados, PNG real sintético).

## Fluxo de textura
O catálogo identifica formatos pelos cabeçalhos. A prévia e a extração não implicam capacidade de gravação. Para formatos editáveis, o projeto .nttex associa alterações a chaves de recursos e hashes da origem. A reconstrução deve preservar os recursos não modificados e manter dimensões compatíveis. Atlas indexados, controles e exploração interna não implementam reinserção nesta versão. Associações de paletas são candidatas; conferir visualmente e permitir escolha manual. Não transformar formatos desconhecidos em imagens por suposição.

## Testes e desenvolvimento
```sh
python -m pip install -r requirements-texturas.txt
python -m compileall -q .
python TESTAR_TEXTURAS.py
python TESTAR_CONTEUDO_INTERNO.py
python TESTAR_ATLAS.py
python TESTAR_DRAG_DROP.py
python Nitroplus_Editor.py --help
```
Para validar amostras reais, forneça seus arquivos aos testes conforme o código, sem adicioná-los ao repositório. Confira os LEIA_NOVIDADES para limites estruturais e resultados históricos. Não publique caches privados, originais, projetos contendo textos do jogo ou arquivos gerados. Comentários de módulo/funções foram acrescentados sem mudar a AST Python; o modelo HTML teve seus patches antigos removidos e recebeu uma proteção contra execução sem dados.

## Licença
LICENCA_CODIGO_MIT.txt é a licença fornecida pelo autor para o código; não abrange o jogo ou seus recursos.
