# ============================================================
# GexAgent - Daily Coding Session Helper
# Usage: .\dev_session.ps1 -Agent STATE
#        .\dev_session.ps1 -Agent CALC -Module greeks.py
#        .\dev_session.ps1 -Agent FRONT
# ============================================================

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("STATE","DATA","CALC","API","FRONT")]
    [string]$Agent,

    [string]$Module = ""
)

Write-Host ""
Write-Host "=== GexAgent Dev Session: $Agent ===" -ForegroundColor Cyan

# -- Define what each agent works on --------------------------
$AgentConfig = @{
    STATE = @{
        Folder     = "backend\state"
        Slice      = "context-slices\SLICE_STATE.md"
        Modules    = @(
            "redis_client.py",
            "postgres_client.py",
            "event_bus.py",
            "session_manager.py"
        )
        BuildFirst = "redis_client.py"
        Tip        = "Build redis_client.py first - DATA and CALC both depend on it"
        Rule       = "No business logic - typed wrappers only"
    }
    DATA = @{
        Folder     = "backend\providers"
        Slice      = "context-slices\SLICE_DATA.md"
        Modules    = @(
            "base.py",
            "schwab.py",
            "ibkr.py",
            "tradier.py",
            "router.py",
            "cache.py",
            "ws_monitor.py"
        )
        BuildFirst = "base.py"
        Tip        = "Build base.py first - all other providers implement it"
        Rule       = "Normalise all output to StandardChain / StandardOHLCV / StandardQuote"
    }
    CALC = @{
        Folder     = "backend\engines"
        Slice      = "context-slices\SLICE_CALC.md"
        Modules    = @(
            "greeks.py",
            "gex.py",
            "flip.py",
            "regime.py",
            "skew.py",
            "vanna_charm.py",
            "personality.py",
            "clusterer.py",
            "confidence.py",
            "macro_calendar.py",
            "delta_pressure.py",
            "unusual_oi.py",
            "gamma_trap.py",
            "correlator.py",
            "pipeline.py"
        )
        BuildFirst = "greeks.py"
        Tip        = "Build in order - each engine feeds the next. greeks.py first."
        Rule       = "Pure function - no Redis, no Postgres, no I/O"
    }
    API = @{
        Folder     = "backend\api"
        Slice      = "context-slices\SLICE_API.md"
        Modules    = @(
            "main.py",
            "scheduler.py",
            "routes\gex.py",
            "routes\flip.py",
            "routes\regime.py",
            "routes\skew.py",
            "routes\session.py",
            "routes\macro.py",
            "routes\opex.py",
            "routes\journal.py",
            "routes\analytics.py",
            "routes\backtest.py",
            "routes\positions.py",
            "routes\alerts.py",
            "routes\providers.py",
            "websockets\stream.py",
            "websockets\alerts.py",
            "alerts\manager.py",
            "models\responses.py"
        )
        BuildFirst = "main.py"
        Tip        = "Build routes\gex.py second - proves the full pipeline works end to end"
        Rule       = "Never calculate - only read from state layer and return"
    }
    FRONT = @{
        Folder     = "frontend\src"
        Slice      = "context-slices\SLICE_FRONT.md"
        Modules    = @(
            # Foundation - build these first
            "types\gex.ts",
            "store\gexStore.ts",
            "hooks\useGEXStream.ts",
            "hooks\useAlertStream.ts",
            # App shell
            "App.tsx",
            # Top-level panels
            "components\InstrumentSelector.tsx",
            "components\SessionIndicator.tsx",
            "components\MacroEventBanner.tsx",
            "components\OpExCalendar.tsx",
            "components\ModeSelector.tsx",
            "components\AlertPanel.tsx",
            "components\CrossInstrumentPanel.tsx",
            # Main chart area
            "components\MainChart.tsx",
            "components\GEXOverlayLayer.tsx",
            "components\ContestedZoneShading.tsx",
            "components\ExpectedMoveBounds.tsx",
            "components\TimeframeSelector.tsx",
            # Side panel
            "components\SidePanel.tsx",
            "components\NetGEXGauge.tsx",
            "components\FlipLevelPanel.tsx",
            "components\LevelLadderPanel.tsx",
            "components\KeyLevelsPanel.tsx",
            # Environment panel and sub-components
            "components\EnvironmentPanel.tsx",
            "components\VolRegimeBadge.tsx",
            "components\GreekDominanceBar.tsx",
            "components\PersonalityBadge.tsx",
            "components\SkewPanel.tsx",
            "components\VannaExposureBar.tsx",
            # GEX bar chart
            "components\GEXBarChart.tsx",
            # Flow panels
            "components\DeltaPressurePanel.tsx",
            "components\UnusualOIPanel.tsx",
            # Analytics and journal (separate tab)
            "components\TradeJournalModal.tsx",
            "components\AnalyticsTab.tsx"
        )
        BuildFirst = "types\gex.ts"
        Tip        = "Build in order: types -> store -> hooks -> App -> components"
        Rule       = "Never calculate - all data from API or WebSocket via Zustand store"
    }
}

$config = $AgentConfig[$Agent]

# -- Show what to open in VS Code -----------------------------
Write-Host ""
Write-Host "--- Open these 3 files in VS Code ---" -ForegroundColor Yellow
Write-Host "  1. schemas\data_contracts.py       (always open - has all types)" -ForegroundColor White
Write-Host "  2. $($config.Slice)" -ForegroundColor White

if ($Module -ne "") {
    $targetFile = Join-Path $config.Folder $Module
    Write-Host "  3. $targetFile   <-- TARGET" -ForegroundColor Green
} else {
    $targetFile = Join-Path $config.Folder $config.BuildFirst
    Write-Host "  3. $targetFile   <-- suggested next" -ForegroundColor Green
}

# -- Show module build status ---------------------------------
Write-Host ""
Write-Host "--- Module Status for $Agent ---" -ForegroundColor Yellow

$doneCount    = 0
$stubCount    = 0
$missingCount = 0

foreach ($mod in $config.Modules) {
    $filePath = Join-Path $config.Folder $mod

    if (Test-Path $filePath) {
        $lineCount = (Get-Content $filePath -ErrorAction SilentlyContinue | Measure-Object -Line).Lines

        if ($lineCount -gt 15) {
            $status = "[DONE]   "
            $color  = "Green"
            $doneCount++
        } else {
            $status = "[STUB]   "
            $color  = "Yellow"
            $stubCount++
        }
    } else {
        $status = "[MISSING]"
        $color  = "Red"
        $missingCount++
    }

    Write-Host "  $status  $mod" -ForegroundColor $color
}

# -- Summary counts -------------------------------------------
Write-Host ""
Write-Host "  Summary: $doneCount done  |  $stubCount stubs  |  $missingCount missing" -ForegroundColor Cyan

# -- List all missing files for bulk generation ---------------
$missingFiles = @()
foreach ($mod in $config.Modules) {
    $filePath = Join-Path $config.Folder $mod
    if (-not (Test-Path $filePath)) {
        $missingFiles += ($filePath -replace '\\','/')
    }
}

if ($missingFiles.Count -gt 0) {
    Write-Host ""
    Write-Host "--- Missing files (for Copilot Edits bulk generation) ---" -ForegroundColor Magenta
    Write-Host "Open Copilot Edits: Ctrl+Shift+P -> 'Copilot Edits'" -ForegroundColor White
    Write-Host "Add ALL these files to the edit session:" -ForegroundColor White
    foreach ($f in $missingFiles) {
        Write-Host "  $f" -ForegroundColor Red
    }
}

# -- Determine target module ----------------------------------
$targetModule = if ($Module -ne "") { $Module } else { $config.BuildFirst }
$targetPath   = Join-Path $config.Folder $targetModule
$targetSlash  = $targetPath -replace '\\','/'
$sliceSlash   = $config.Slice -replace '\\','/'

# -- Print the Copilot Chat prompt (single file) --------------
Write-Host ""
Write-Host "--- Single file: paste into Copilot Chat (Ctrl+Shift+I) ---" -ForegroundColor Cyan
Write-Host "-----------------------------------------------------" -ForegroundColor DarkGray
Write-Host "#file:schemas/data_contracts.py" -ForegroundColor White
Write-Host "#file:$sliceSlash" -ForegroundColor White
Write-Host "#file:$targetSlash" -ForegroundColor White
Write-Host "" -ForegroundColor White
Write-Host "I am building $targetSlash for the GEX Tool." -ForegroundColor White
Write-Host "" -ForegroundColor White
Write-Host "Read the SLICE file for the full specification of this module." -ForegroundColor White
Write-Host "Write the complete implementation now." -ForegroundColor White
Write-Host "Rules:" -ForegroundColor White
Write-Host "  - Import all models from schemas.data_contracts only" -ForegroundColor White
Write-Host "  - $($config.Rule)" -ForegroundColor White
Write-Host "  - Follow the interface in the SLICE file exactly" -ForegroundColor White
Write-Host "-----------------------------------------------------" -ForegroundColor DarkGray

# -- Print bulk Copilot Edits prompt --------------------------
if ($missingFiles.Count -gt 0) {
    Write-Host ""
    Write-Host "--- Bulk generation: paste into Copilot Edits ---" -ForegroundColor Cyan
    Write-Host "-----------------------------------------------------" -ForegroundColor DarkGray
    Write-Host "Generate all missing $Agent files for the GEX Tool." -ForegroundColor White
    Write-Host "" -ForegroundColor White
    Write-Host "Reference files (already added to context):" -ForegroundColor White
    Write-Host "  - schemas/data_contracts.py  (all Pydantic models and types)" -ForegroundColor White
    Write-Host "  - context-slices/$($Agent)_SLICE.md  (full specification)" -ForegroundColor White
    Write-Host "" -ForegroundColor White
    Write-Host "Generate each missing file completely - no placeholders, no TODOs." -ForegroundColor White
    Write-Host "Rule: $($config.Rule)" -ForegroundColor White
    Write-Host "Follow the interface in the SLICE file exactly for each file." -ForegroundColor White
    Write-Host "-----------------------------------------------------" -ForegroundColor DarkGray
}

# -- Claude.ai fix prompt -------------------------------------
Write-Host ""
Write-Host "--- When Copilot needs fixing, paste this into claude.ai ---" -ForegroundColor Cyan
Write-Host "-----------------------------------------------------" -ForegroundColor DarkGray
Write-Host "This is from $targetSlash in my GEX Tool project." -ForegroundColor White
Write-Host "" -ForegroundColor White
Write-Host "[PASTE THE BROKEN FUNCTION HERE]" -ForegroundColor DarkGray
Write-Host "" -ForegroundColor White
Write-Host "The issue is: [DESCRIBE WHAT IS WRONG]" -ForegroundColor DarkGray
Write-Host "" -ForegroundColor White
Write-Host "Rules this code must follow:" -ForegroundColor White
Write-Host "  - All models from schemas/data_contracts.py" -ForegroundColor White
Write-Host "  - $($config.Rule)" -ForegroundColor White
Write-Host "  - See SLICE file: $sliceSlash" -ForegroundColor White
Write-Host "" -ForegroundColor White
Write-Host "Fix only the broken part. Keep all imports and other functions the same." -ForegroundColor White
Write-Host "-----------------------------------------------------" -ForegroundColor DarkGray

# -- Tip and quick commands -----------------------------------
Write-Host ""
Write-Host "TIP: $($config.Tip)" -ForegroundColor Magenta
Write-Host ""
Write-Host "--- Quick Commands ---" -ForegroundColor Yellow
if ($Agent -eq "FRONT") {
    Write-Host "  Setup frontend:  cd frontend && npm install" -ForegroundColor White
    Write-Host "  Run frontend:    cd frontend && npm run dev" -ForegroundColor White
    Write-Host "  Run backend:     uvicorn backend.api.main:app --reload --port 8000" -ForegroundColor White
} else {
    Write-Host "  Run tests:       pytest tests\unit -v" -ForegroundColor White
    Write-Host "  Run app:         uvicorn backend.api.main:app --reload --port 8000" -ForegroundColor White
    Write-Host "  Redis check:     docker exec -it gex-redis redis-cli ping" -ForegroundColor White
    Write-Host "  Infra status:    .\start_infra.ps1 -Status" -ForegroundColor White
}
Write-Host "  Open editor:     code ." -ForegroundColor White
Write-Host ""
