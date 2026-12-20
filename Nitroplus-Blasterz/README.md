# Nitroplus Blasterz: Heroines Infinite Duel — Gerenciador V1.18

Ferramenta comunitária para edição de textos e exploração de texturas do jogo para PC (Steam). **Experimental:** os formatos são parcialmente conhecidos.

[Baixar V1.18](downloads/Nitroplus_Blasterz_Gerenciador_V1_18.zip) · [SHA-256](downloads/SHA256.txt) · [Código-fonte](codigos/) · [Guia técnico](codigos/GUIA_TECNICO.md)

## Novidade V1.18
- Exportação **Drag and Drop (ZIP)** com arquivos completos efetivamente modificados, em `data/`, preservando os caminhos relativos. Pode reunir textos/fontes e texturas compatíveis, ou exportar somente texturas. Não instala nada nem exige modloader.
- Extraia na pasta principal do jogo, mescle `data/` e faça backup antes de substituir. O instalador diferencial permanece disponível.

## Funcionalidades
- Editor JP/EN/PT-BR, com 4.192 registros nas três seções conhecidas, filtros, prévia estimada e exportação CSV.
- Importação de projetos, tradução instalada, TDF e instalador diferencial PT-BR 1.0; salvamento em .ntproj.
- Geração de TDF/fontes modificados em pasta separada ou instalador diferencial ZIP/HTML; instalação local com backup.
- Catálogo de texturas, prévia e exportação de imagens/quadros reconhecidos, substituição nos formatos suportados.
- Explorador de contêineres internos; atlas indexados e recortes coloridos associados a paletas (somente leitura).

## Como executar (Windows)
1. Extraia o ZIP em uma pasta separada do jogo.
2. Instale Python 3 com Tkinter. Execute `INSTALAR_DEPENDENCIAS.bat` para instalar Pillow.
3. Execute `INICIAR_EDITOR.bat`.
4. Para textos, selecione uma cópia dos arquivos originais compatíveis, preservando backup. Para texturas, selecione a pasta data do jogo.
5. Consulte os arquivos LEIA_PRIMEIRO e LEIA_NOVIDADES incluídos. Gere alterações em outra pasta e teste antes de instalar.

Não inclui EXE pronto; há um script opcional de compilação com PyInstaller. 
Não inclui o jogo, seus arquivos originais nem o patch da tradução 1.0. O modelo HTML está vazio até gerar um instalador próprio.

## Limitações
- Os originais de texto/fontes são verificados por SHA-256; outras versões podem ser recusadas.
- Atlas, regiões e novos contêineres são somente leitura; sprites de combate ainda não confirmados.
- A associação automática de paletas é heurística. Não há suporte universal a texturas ou aumento de resolução.
- Testes sintéticos de texturas/exploração, ZIP Drag and Drop e compilação Python passaram nesta publicação. A exportação TDF/BMF foi verificada por contrato simulado no novo teste, sem arquivos proprietários reais. O funcionamento em Windows e no jogo não foi revalidado.

## Créditos
GK / Gkariel Mods. Código sob a licença MIT incluída. O jogo e seus recursos pertencem aos respectivos titulares. Projeto independente, sem afiliação oficial.

## English
Experimental PC text and texture manager for Nitroplus Blasterz: Heroines Infinite Duel. Supports JP/EN reference, CSV/project workflows, validated text rebuilds, differential installers, supported image editing and read-only atlas/container exploration. Requires compatible original Steam files and Python with Tkinter/Pillow. No game files or translation patch included. MIT license applies to tool code only.
