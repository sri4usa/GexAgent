# ============================================================
# GexAgent - Infrastructure Helper (Local Install - No Docker)
# Assumes Redis and Postgres are installed locally on Windows
#
# Usage:
#   .\start_infra.ps1           start Redis + Postgres + apply schema
#   .\start_infra.ps1 -Stop     stop Redis + Postgres
#   .\start_infra.ps1 -Status   check if everything is running
# ============================================================

param(
    [switch]$Stop,
    [switch]$Status
)

# -- Configuration --------------------------------------------
# Update these paths if your installs are in different locations

$RedisPath     = "C:\Program Files\Redis"           # folder containing redis-server.exe
$RedisPort     = 6379
$RedisConf     = ""                                  # leave empty to use defaults

$PgHost        = "localhost"
$PgPort        = 5432
$PgUser        = "gex"
$PgPassword    = "gex"
$PgDatabase    = "gex"
$SchemaFile    = "schemas\postgres_schema.sql"

# Common Postgres install paths - script will find the right one
$PgPaths = @(
    "C:\Program Files\PostgreSQL\16\bin",
    "C:\Program Files\PostgreSQL\15\bin",
    "C:\Program Files\PostgreSQL\14\bin",
    "C:\Program Files\PostgreSQL\13\bin",
    "C:\Program Files\PostgreSQL\17\bin"
)

# -- Helper: find psql.exe ------------------------------------
function Find-Psql {
    # Check PATH first
    $inPath = Get-Command psql -ErrorAction SilentlyContinue
    if ($inPath) { return $inPath.Source }

    # Check common install locations
    foreach ($p in $PgPaths) {
        $candidate = Join-Path $p "psql.exe"
        if (Test-Path $candidate) { return $candidate }
    }
    return $null
}

# -- Helper: find redis-server.exe ----------------------------
function Find-Redis {
    $inPath = Get-Command redis-server -ErrorAction SilentlyContinue
    if ($inPath) { return Split-Path $inPath.Source }

    if (Test-Path $RedisPath) { return $RedisPath }

    # Check Chocolatey install
    $choco = "C:\ProgramData\chocolatey\lib\redis\tools"
    if (Test-Path $choco) { return $choco }

    # Check Scoop install
    $scoop = "$env:USERPROFILE\scoop\apps\redis\current"
    if (Test-Path $scoop) { return $scoop }

    return $null
}

# -- Helper: check if port is listening -----------------------
function Test-Port {
    param([int]$Port)
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $tcp.Connect("127.0.0.1", $Port)
        $tcp.Close()
        return $true
    } catch {
        return $false
    }
}

# =============================================================
# STATUS
# =============================================================
if ($Status) {
    Write-Host ""
    Write-Host "=== GEX Tool Infrastructure Status ===" -ForegroundColor Cyan
    Write-Host ""

    # Redis
    Write-Host "Redis (port $RedisPort):" -NoNewline -ForegroundColor Yellow
    if (Test-Port $RedisPort) {
        Write-Host "  RUNNING" -ForegroundColor Green

        $redisCli = Join-Path (Find-Redis) "redis-cli.exe"
        if (Test-Path $redisCli) {
            $ping = & $redisCli ping 2>$null
            Write-Host "  Ping: $ping" -ForegroundColor Gray
        }
    } else {
        Write-Host "  NOT RUNNING" -ForegroundColor Red
    }

    # Postgres
    Write-Host "Postgres (port $PgPort):" -NoNewline -ForegroundColor Yellow
    if (Test-Port $PgPort) {
        Write-Host "  RUNNING" -ForegroundColor Green

        $psql = Find-Psql
        if ($psql) {
            $env:PGPASSWORD = $PgPassword
            $tables = & $psql -h $PgHost -p $PgPort -U $PgUser -d $PgDatabase -c "\dt" 2>$null
            $tableCount = ($tables | Select-String "public").Count
            Write-Host "  Tables in gex db: $tableCount" -ForegroundColor Gray
        }
    } else {
        Write-Host "  NOT RUNNING" -ForegroundColor Red
    }

    Write-Host ""
    exit 0
}

# =============================================================
# STOP
# =============================================================
if ($Stop) {
    Write-Host ""
    Write-Host "=== Stopping GEX Tool Infrastructure ===" -ForegroundColor Cyan

    # Stop Redis
    $redisDir = Find-Redis
    if ($redisDir) {
        $redisCli = Join-Path $redisDir "redis-cli.exe"
        if (Test-Path $redisCli) {
            Write-Host "Stopping Redis..." -ForegroundColor Yellow
            & $redisCli shutdown nosave 2>$null
            Start-Sleep -Seconds 1
            if (-not (Test-Port $RedisPort)) {
                Write-Host "  Redis stopped." -ForegroundColor Green
            } else {
                Write-Host "  Redis still running - stop manually if needed." -ForegroundColor Yellow
            }
        }
    }

    # Stop Postgres (Windows service)
    Write-Host "Stopping Postgres service..." -ForegroundColor Yellow
    $pgServices = Get-Service | Where-Object { $_.Name -like "postgresql*" }
    if ($pgServices) {
        foreach ($svc in $pgServices) {
            Stop-Service $svc.Name -ErrorAction SilentlyContinue
            Write-Host "  Stopped service: $($svc.Name)" -ForegroundColor Green
        }
    } else {
        Write-Host "  No Postgres Windows service found." -ForegroundColor DarkGray
        Write-Host "  Stop manually via pg_ctl if needed." -ForegroundColor DarkGray
    }

    Write-Host ""
    exit 0
}

# =============================================================
# START
# =============================================================
Write-Host ""
Write-Host "=== Starting GEX Tool Infrastructure (Local) ===" -ForegroundColor Cyan

# -- Step 1: Start Redis --------------------------------------
Write-Host ""
Write-Host "[1/3] Redis..." -ForegroundColor Green

if (Test-Port $RedisPort) {
    Write-Host "  Already running on port $RedisPort" -ForegroundColor DarkGray
} else {
    $redisDir = Find-Redis
    if (-not $redisDir) {
        Write-Host "  ERROR: redis-server.exe not found." -ForegroundColor Red
        Write-Host "  Install Redis:" -ForegroundColor Yellow
        Write-Host "    Option A (Chocolatey):  choco install redis-64" -ForegroundColor White
        Write-Host "    Option B (Scoop):       scoop install redis" -ForegroundColor White
        Write-Host "    Option C (MSI):         https://github.com/microsoftarchive/redis/releases" -ForegroundColor White
        Write-Host ""
        Write-Host "  After install, run this script again." -ForegroundColor Yellow
        exit 1
    }

    $redisExe = Join-Path $redisDir "redis-server.exe"
    Write-Host "  Found Redis at: $redisDir" -ForegroundColor Gray
    Write-Host "  Starting redis-server..." -ForegroundColor Gray

    if ($RedisConf -ne "" -and (Test-Path $RedisConf)) {
        Start-Process -FilePath $redisExe -ArgumentList $RedisConf -WindowStyle Minimized
    } else {
        Start-Process -FilePath $redisExe -ArgumentList "--port $RedisPort --save 60 1 --loglevel warning" -WindowStyle Minimized
    }

    # Wait for Redis to be ready
    $retries = 0
    do {
        Start-Sleep -Milliseconds 500
        $retries++
    } while (-not (Test-Port $RedisPort) -and $retries -lt 10)

    if (Test-Port $RedisPort) {
        Write-Host "  Redis started on port $RedisPort" -ForegroundColor Green
    } else {
        Write-Host "  ERROR: Redis did not start after 5 seconds." -ForegroundColor Red
        exit 1
    }
}

# -- Step 2: Start Postgres -----------------------------------
Write-Host ""
Write-Host "[2/3] Postgres..." -ForegroundColor Green

if (Test-Port $PgPort) {
    Write-Host "  Already running on port $PgPort" -ForegroundColor DarkGray
} else {
    # Try Windows service first
    $pgServices = Get-Service | Where-Object { $_.Name -like "postgresql*" }

    if ($pgServices) {
        foreach ($svc in $pgServices) {
            Write-Host "  Starting service: $($svc.Name)..." -ForegroundColor Gray
            Start-Service $svc.Name -ErrorAction SilentlyContinue
        }

        $retries = 0
        do {
            Start-Sleep -Seconds 1
            $retries++
        } while (-not (Test-Port $PgPort) -and $retries -lt 15)

        if (Test-Port $PgPort) {
            Write-Host "  Postgres started on port $PgPort" -ForegroundColor Green
        } else {
            Write-Host "  ERROR: Postgres service did not start." -ForegroundColor Red
            exit 1
        }
    } else {
        # Try pg_ctl
        $psql = Find-Psql
        if ($psql) {
            $pgBin = Split-Path $psql
            $pgCtl = Join-Path $pgBin "pg_ctl.exe"

            if (Test-Path $pgCtl) {
                Write-Host "  No Windows service found - trying pg_ctl..." -ForegroundColor Gray
                Write-Host "  Run manually: pg_ctl start -D [your data directory]" -ForegroundColor Yellow
            }
        }

        Write-Host ""
        Write-Host "  Postgres not running and could not auto-start." -ForegroundColor Red
        Write-Host "  Start it manually:" -ForegroundColor Yellow
        Write-Host "    Option A: Open pgAdmin and start the server" -ForegroundColor White
        Write-Host "    Option B: Run as admin: Start-Service postgresql*" -ForegroundColor White
        Write-Host "    Option C: pg_ctl start -D C:\path\to\data" -ForegroundColor White
        exit 1
    }
}

# -- Step 3: Setup database and apply schema ------------------
Write-Host ""
Write-Host "[3/3] Database setup..." -ForegroundColor Green

$psql = Find-Psql
if (-not $psql) {
    Write-Host "  ERROR: psql.exe not found. Add Postgres bin folder to PATH." -ForegroundColor Red
    exit 1
}

Write-Host "  Found psql at: $psql" -ForegroundColor Gray
$env:PGPASSWORD = $PgPassword

# Create database if it does not exist
$dbExists = & $psql -h $PgHost -p $PgPort -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$PgDatabase'" 2>$null
if ($dbExists -ne "1") {
    Write-Host "  Creating database '$PgDatabase'..." -ForegroundColor Gray

    # Create user if not exists
    & $psql -h $PgHost -p $PgPort -U postgres -c "CREATE USER $PgUser WITH PASSWORD '$PgPassword';" 2>$null | Out-Null
    # Create database
    & $psql -h $PgHost -p $PgPort -U postgres -c "CREATE DATABASE $PgDatabase OWNER $PgUser;" 2>$null | Out-Null

    if ($LASTEXITCODE -eq 0) {
        Write-Host "  Database '$PgDatabase' created." -ForegroundColor Green
    } else {
        Write-Host "  Could not auto-create database." -ForegroundColor Yellow
        Write-Host "  Create manually in pgAdmin:" -ForegroundColor Yellow
        Write-Host "    User: $PgUser  Password: $PgPassword  Database: $PgDatabase" -ForegroundColor White
    }
} else {
    Write-Host "  Database '$PgDatabase' already exists." -ForegroundColor DarkGray
}

# Apply schema
if (Test-Path $SchemaFile) {
    Write-Host "  Applying schema from $SchemaFile..." -ForegroundColor Gray
    $env:PGPASSWORD = $PgPassword
    $result = & $psql -h $PgHost -p $PgPort -U $PgUser -d $PgDatabase -f $SchemaFile 2>&1

    if ($LASTEXITCODE -eq 0) {
        Write-Host "  Schema applied OK." -ForegroundColor Green
    } else {
        # Tables already existing is fine
        if ($result -match "already exists") {
            Write-Host "  Schema already applied (tables exist)." -ForegroundColor DarkGray
        } else {
            Write-Host "  Schema result: $result" -ForegroundColor Yellow
        }
    }
} else {
    Write-Host "  $SchemaFile not found - skipping schema apply." -ForegroundColor Yellow
    Write-Host "  Run manually when ready: psql -U $PgUser -d $PgDatabase -f schemas\postgres_schema.sql" -ForegroundColor White
}

# -- Final status check ---------------------------------------
Write-Host ""
Write-Host "=== Status ===" -ForegroundColor Cyan

Write-Host "Redis    port $RedisPort : " -NoNewline
if (Test-Port $RedisPort) { Write-Host "RUNNING" -ForegroundColor Green } else { Write-Host "DOWN" -ForegroundColor Red }

Write-Host "Postgres port $PgPort : " -NoNewline
if (Test-Port $PgPort) { Write-Host "RUNNING" -ForegroundColor Green } else { Write-Host "DOWN" -ForegroundColor Red }

Write-Host ""
Write-Host "Connection strings:" -ForegroundColor Yellow
Write-Host "  Redis:    redis://localhost:$RedisPort" -ForegroundColor White
Write-Host "  Postgres: postgresql://${PgUser}:${PgPassword}@${PgHost}:${PgPort}/${PgDatabase}" -ForegroundColor White
Write-Host ""
Write-Host "To stop:   .\start_infra.ps1 -Stop" -ForegroundColor DarkGray
Write-Host "To check:  .\start_infra.ps1 -Status" -ForegroundColor DarkGray
Write-Host ""
