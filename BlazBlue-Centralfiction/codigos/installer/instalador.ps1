# V006: instala apenas arquivos listados no manifesto; nunca precisa do ModLoad.
param([switch]$Restore)
$ErrorActionPreference = 'Stop'
# Valida caminhos relativos e impede a escrita de arquivos protegidos.
function SafePath([string]$root,[string]$rel) {
    if ($rel -notmatch '^data/' -or $rel -match '(^|/)[.]{1,2}(/|$)' -or $rel -match '[:\\]' -or $rel -match '/(dcc_text1|challengecomborecipe)\.pac$') { throw "Caminho invalido: $rel" }
    $p = [IO.Path]::GetFullPath((Join-Path $root ($rel.Replace('/','\'))))
    $prefix = [IO.Path]::GetFullPath($root).TrimEnd('\')+'\'
    if (!$p.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) { throw 'Caminho fora da pasta.' }
    return $p
}
function Hash($p) { return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() }
try {
    $game = (Read-Host 'Pasta principal do BlazBlue (contem data)').Trim('"')
    $game = (Resolve-Path -LiteralPath $game).Path
    if (!(Test-Path -LiteralPath (Join-Path $game 'data') -PathType Container)) { throw 'Pasta data ausente.' }
    $root = $PSScriptRoot
    # Restauração exige backup válido e jogo ainda na versão instalada pelo mod.
    if ($Restore) {
        $backup = (Read-Host 'Pasta de backup BBCF_BACKUP_... criada pelo instalador').Trim('"')
        $backup = (Resolve-Path -LiteralPath $backup).Path
        $manifest = Get-Content -LiteralPath (Join-Path $backup 'manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
        $plan = @()
        foreach ($f in $manifest.files) {
            $dst = SafePath $game $f.path; $src = SafePath $backup $f.path
            if (!(Test-Path -LiteralPath $src -PathType Leaf) -or (Hash $src) -ne $f.original_sha256) { throw "Backup invalido: $($f.path)" }
            if (!(Test-Path -LiteralPath $dst -PathType Leaf) -or (Hash $dst) -ne $f.modified_sha256) { throw "Arquivo do jogo foi alterado desde a instalacao: $($f.path)" }
            $plan += @{src=$src;dst=$dst}
        }
        if ((Read-Host "Restaurar $($plan.Count) arquivos? Digite SIM") -ne 'SIM') { return }
        foreach ($x in $plan) { Copy-Item -LiteralPath $x.src -Destination $x.dst -Force }
        Write-Host 'Restauracao concluida.'; return
    }
    # Valida todos os arquivos ANTES de criar backup ou copiar qualquer mod.
    $manifest = Get-Content -LiteralPath (Join-Path $root 'manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $plan = @()
    foreach ($f in $manifest.files) {
        $dst = SafePath $game $f.path; $src = SafePath $root $f.path
        if (!(Test-Path -LiteralPath $src -PathType Leaf) -or (Hash $src) -ne $f.modified_sha256) { throw "Arquivo mod invalido: $($f.path)" }
        if (!(Test-Path -LiteralPath $dst -PathType Leaf) -or (Hash $dst) -ne $f.original_sha256) { throw "Versao original diferente: $($f.path). Restaure a base correta." }
        $plan += @{src=$src;dst=$dst;rel=$f.path;sha=$f.original_sha256;newsha=$f.modified_sha256}
    }
    if (!$plan.Count) { throw 'Nenhum arquivo.' }
    if ((Read-Host "Substituir $($plan.Count) arquivos apos backup? Digite SIM") -ne 'SIM') { return }
    $backup = Join-Path $root ('BBCF_BACKUP_'+(Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
    foreach ($x in $plan) {
        $save = SafePath $backup $x.rel
        New-Item -ItemType Directory -Path (Split-Path $save) -Force | Out-Null
        Copy-Item -LiteralPath $x.dst -Destination $save
        if ((Hash $save) -ne $x.sha) { throw 'Falha no backup.' }
    }
    Copy-Item -LiteralPath (Join-Path $root 'manifest.json') -Destination (Join-Path $backup 'manifest.json')
    # Em caso de erro durante a cópia, tenta restaurar os arquivos já afetados.
    $written=@()
    try {
        foreach ($x in $plan) {
            $written+= $x
            Copy-Item -LiteralPath $x.src -Destination $x.dst -Force
            if ((Hash $x.dst) -ne $x.newsha) { throw 'Falha na verificacao apos copia.' }
        }
    } catch {
        foreach ($x in $written) { Copy-Item -LiteralPath (SafePath $backup $x.rel) -Destination $x.dst -Force }
        throw
    }
    Write-Host "Instalacao concluida. Backup: $backup"
} catch { Write-Host ("ERRO: "+$_.Exception.Message) -ForegroundColor Red; exit 1 }
