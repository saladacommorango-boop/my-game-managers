# BlazBlue: Centralfiction — Gerenciador de textos V007 Beta

**Versão experimental, em desenvolvimento.** Ferramenta independente para editar textos da versão PC/Steam usando os arquivos da própria instalação. Não é a tradução PT-BR nem um ModLoad.

**[Baixar o gerenciador V007 Beta (ZIP)](downloads/BBCF_Gerenciador_V007_Beta.zip)** · **[Código-fonte comentado](codigos/)** · **[Guia para desenvolvedores](codigos/GUIA_TECNICO.md)**

## Como usar

1. Extraia o ZIP fora da instalação do jogo.
2. Instale Python 3.10+ com Tcl/Tk para Windows, caso necessário.
3. Execute `ABRIR_GERENCIADOR.bat`.
4. Use **Ler pasta**, escolhendo a pasta do jogo com `data`. Use uma instalação limpa, não uma já traduzida.
5. Navegue pelas categorias, edite o texto ou importe um CSV com ID, referências e tradução.
6. Salve o projeto separadamente. **Criar mod ZIP** gera os arquivos originais modificados em seus caminhos `data/...`, para drag-and-drop. **Exportar arquivo** gera um único arquivo. **Criar instalador** gera um ZIP com scripts de backup/restauração.
7. Feche o jogo, faça backup e teste no idioma inglês.

O japonês é referência por ID, sem duplicar registros. O filtro inicial oculta textos japoneses, mistos, códigos e nomes protegidos; **Status > Todos** revela todos os registros. Texturas gerais não são editadas. A V007 acrescenta geração opcional de fontes PT-BR (NumPy/Pillow).

## Fontes PT-BR (V007)

Execute INSTALAR_DEPENDENCIAS_FONTES.bat, leia a pasta original completa e acesse **Fontes PT-BR > Gerar fontes PT-BR** antes de editar. Os glifos ausentes do alfabeto brasileiro são acrescentados em cópias ABC/HIP e incluídos no mod ZIP (inclusive menus). Usa Arial, Segoe UI ou DejaVu Sans local; não inclui fontes do jogo. DCC e receitas permanecem protegidos. O desenho dos novos glifos pode diferir; não validado no jogo.

## Compatibilidade e limitações

- PACs FPAC/DFASFPAC com ATF compatível e arquivos `*_idlist.txt` (menus).
- Não implementa todos os formatos do jogo: LMD, CSV internos, ATF avulso e variantes desconhecidas são inventariados, mas não editados.
- DCC e receitas de desafios são protegidos. Glifos ausentes fora do preset ou em fontes incompatíveis continuam bloqueados. A estimativa de largura não garante que o texto caiba em todas as caixas.
- Testes offline realizados nas amostras originais recuperadas e na tradução V132. A interface Windows, instalador PowerShell e compatibilidade com instalação Steam completa **não foram validados integralmente**. Não existe garantia de funcionamento em futuras atualizações.
- Se o gerenciador ler poucos arquivos, exporte **Validação > Salvar diagnóstico da leitura**. Esse diagnóstico não inclui diálogos.

## Contribuições

O código foi reformatado e documentado em português brasileiro para facilitar manutenção. Veja o [guia técnico](codigos/GUIA_TECNICO.md) e a lista de prioridades. Relate problemas com a versão do jogo, passos para reproduzir, mensagem de erro e diagnóstico sem conteúdo do jogo. Não anexe arquivos proprietários em issues públicas.

Créditos: **GKariel Mods**, com auxílio de IA. BlazBlue pertence aos seus respectivos titulares, incluindo a Arc System Works. O projeto não é afiliado às desenvolvedoras.

---

## English

Experimental **BlazBlue Centralfiction Text Manager** for PC/Steam. It reads your own game files, pairs Japanese references with English IDs, edits text, imports/exports CSV and produces modified original files for manual installation or an optional scripted installer. No ModLoad or bundled game assets. Optional Brazilian Portuguese glyph generation; no general texture editing. Python 3.10+ with Tkinter required. This release is incomplete and has only been structurally tested offline. See the Portuguese technical documentation above.
