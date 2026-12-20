# Guia técnico — BBCF V007 Beta

Este documento serve para que outro programador consiga entender, testar e continuar o gerenciador. A V007 preserva a edição da V006 e acrescenta geração opcional de glifos PT-BR. Não foram incluídos arquivos, textos ou traduções do jogo.

## Ambiente e execução

- Python 3.10 ou posterior; Tkinter para a GUI; NumPy e Pillow opcionais para fontes.
- Execute `python gerenciador.py` ou `ABRIR_GERENCIADOR.bat` na pasta dos códigos.
- **Não execute Python com `-O`**: parte das verificações do leitor binário utiliza `assert`.
- A interface trabalha offline. A instalação gerada usa PowerShell no Windows.

## Mapa dos módulos

| Arquivo | Responsabilidade |
| --- | --- |
| [gerenciador.py](gerenciador.py) | GUI e fluxo de projeto, navegação, editor, importação/exportação, avisos e diagnóstico. |
| [unified.py](unified.py) | Implementação atual de projeto: leitura dinâmica de data, associação ENG/JPN, persistência, hashes e criação de mods. |
| [manager_core.py](manager_core.py) | Modelos Document/IdListDocument, CSV, classificação, validação de texto, métricas de fonte e operações-base. |
| [bbcf_text.py](bbcf_text.py) | Parser e escritor de PAC/ATF; operações binárias little-endian, compressão zlib e validação estrutural. |
| [navigation.py](navigation.py) | Categorias, filtros e busca sobre vários arquivos, independentemente da GUI. |
| [installer/instalador.ps1](installer/instalador.ps1) | Validação dos hashes, backup, instalação e restauração. |
| [test_manager.py](test_manager.py) | Regressões de leitura, CSV, edição, PAC/IDLIST, projeto e ZIP de mod. |
| [test_navigation.py](test_navigation.py) | Regressões de agrupamento, busca e controlador sem janela gráfica. |

### Fluxo de dados

```text
pasta data/ ou ZIP
   │
   ├─ source_entries → probe_pac → document_map
   │        └─ inventário de formatos desconhecidos
   ├─ ENG + JPN por ID → Document / IdListDocument
   │                         └─ base original somente leitura
   ├─ App + navigation → edição / importação CSV
   │                         └─ validate / update
   ├─ .bbcfproj (salvamento local)
   └─ mod_files → build → ZIP de arquivos modificados
                           └─ opcional: instalador e manifesto SHA-256
```

## Estrutura do projeto e dos registros

A UI usa `UnifiedProject`, derivado de `Project`. Há alguns comandos legados no código-base, mas eles não são o caminho principal da GUI. Cada documento tem `key` (identificador/caminho), `output` (destino relativo), `base` (bytes originais), `base_map` (ID → texto original), `rows` (registros editáveis), `byid` (índice dos registros), `glyphs` e `widths` (consulta de fonte).

Cada registro contém `id`, `eng`, `jpn`, `ptbr`, `status`, `classe`, `acao`, `tipo`, `prioridade`, `fonte` e `revisao`. A chave lógica é **(arquivo, ID)**, porque IDs podem repetir em arquivos distintos. A saída efetiva é `ptbr` se preenchido; senão, `eng`. O CSV UTF-8 com BOM usa esses campos. A importação confere ID e referências; um lote inválido é rejeitado antes de aplicar alterações. Células vazias não apagam traduções.

Um `.bbcfproj` é um ZIP (esquema 5) com `manifest.json`, `BASE/` (bytes de origem), `CSV/` (registros) e `FONTREF/` (referências ABC quando necessárias), `GLOBALFONT/` (par original de menu), `FONTBR_ABC/` e `FONTBR_HIP/` (cópias geradas). O gerenciador guarda o SHA-256 da base. Não distribua projetos que contenham os arquivos originais do jogo.

## Formatos binários suportados (observações empíricas)

### FPAC e DFASFPAC

- O FPAC começa com a assinatura `FPAC`. Cabeçalho de 32 bytes, seguido da tabela de membros, com offsets relativos ao fim do cabeçalho/tabela. A versão observada é 1.
- `unpack_pac` deduz o tamanho da entrada da tabela a partir do cabeçalho/contagem, valida os limites e extrai os bytes de cada membro.
- `DFASFPAC` envolve o FPAC com cabeçalho de 16 bytes, tamanhos comprimido/descomprimido e payload zlib.
- `pack_pac` recalcula offsets/tamanhos, aplica alinhamento de 16 bytes, mantém os membros não substituídos byte a byte e recompõe a compressão. Isso não garante equivalência de padding ou de todo o PAC.

### ATF

- Assinatura `ATF\\0`, cabeçalho interpretado como 20 inteiros de 32 bits, tabela de registros de 48 bytes, descritores de 16 bytes, IDs ASCII e pool de texto UTF-16LE.
- `atf_entries` valida limites e índices. Descritores compartilhados não são suportados.
- `edit_atf` acrescenta as novas strings ao final do pool, ajusta offsets/comprimentos (unidades UTF-16), e verifica o mapa completo por releitura. Não altera a lista de IDs.
- `Document.build` valida que os membros não textuais permanecem intactos.

### IDLIST (menus)

- `eng_idlist.txt` e referências JPN: BOM UTF-16LE, pares ID/valor, comentários/linhas vazias.
- `IdListDocument.build` troca só o valor dos IDs modificados, preservando a estrutura e terminadores de linha. Não insere quebras físicas dentro de valores.
- `^n;` representa quebra lógica; outros comandos `^...;` têm que ser preservados.

### Fontes

O módulo font_ptbr.py interpreta ABC/HIP e cria exclusivamente glifos ausentes do alfabeto PT-BR em regiões vazias, rasterizados a partir de Arial, Segoe UI ou DejaVu Sans instalada localmente. Confere índices e pixels originais, releitura RLE e preservação de métricas existentes. Fontes PAC são inseridas no próprio PAC; fontes de menus ABC/HIP são arquivos separados com hashes de origem. A geração é explícita pela GUI; nenhum original é escrito. Atlas sem espaço e formatos incompatíveis são recusados. Não é editor de texturas geral.

## Proteções e exportação

- Os textos puramente japoneses no ENG são preservados em novos projetos; mistos são isolados pelo filtro, e o japonês associado é referência somente leitura.
- DCC e receitas de desafios têm proteção de escrita histórica. Não remova essas proteções sem investigação e testes no jogo.
- Guardas de caminho impedem sobrescrever fontes originais ou exportar para fora da hierarquia esperada. A edição não escreve diretamente na instalação.
- `mod_files()` só inclui arquivos cujo SHA-256 mudou. O ZIP manual inclui `data/...`, instruções e manifesto; não é ModLoad. O instalador usa o manifesto para verificar a origem e o mod, efetua backup antes da cópia e tenta restaurar em caso de falha.

## Testes e manutenção

Os testes históricos exigem dois ZIPs locais: um com a tradução V132 e outro com as amostras originais usadas no desenvolvimento. Eles **não são distribuídos** neste repositório. Forneça amostras próprias compatíveis ou adapte os testes e contagens para sua versão.

```bash
python -m compileall .
python test_manager.py caminho/patch_v132.zip caminho/originais.zip
python test_navigation.py caminho/patch_v132.zip caminho/originais.zip
python test_font_ptbr.py caminho/originais.zip
```

Os relatórios JSON incluídos registram os resultados offline. Para investigar incompatibilidades, salve o diagnóstico pela GUI. Não confunda testes estruturais com testes de renderização ou execução.

## Prioridades para contribuições

1. Teste visual no Windows, em uma instalação limpa, inclusive em 1360×768; validar importação, exportação e restauração.
2. Melhorar mensagens do leitor e substituir `assert` por erros explícitos, sem relaxar as verificações de integridade.
3. Investigar variantes de PAC e os formatos LMD/CSV internos ainda não suportados. Confirmar o formato antes de habilitar gravação.
4. Melhorar mapeamento dos comandos, estimativas de caixa, filtro de nomes/códigos e acessibilidade da interface.
5. Adicionar fixtures sintéticas e testes independentes de arquivos proprietários, além de testes automatizados de interface/PowerShell.
6. Avaliar migração segura de traduções quando IDs/referências mudam, sem forçar importação incompatível.
7. Separar rotinas legadas de CLI e modelo-base após garantir regressões.

Não considere o gerenciador concluído. O objetivo é facilitar colaboração e tornar a edição de textos mais segura, sem adicionar edição geral de texturas.
