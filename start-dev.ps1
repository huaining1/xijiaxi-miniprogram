#Requires -Version 5.1
<#
.SYNOPSIS
    喜+喜本地一键启动。兼容 Windows PowerShell 5.1。
.DESCRIPTION
    幂等灌入演示数据，并分别启动后端 8000、管理后台 5173、H5 5174。
#>

$ErrorActionPreference = 'Stop'

try {
    cmd.exe /c 'chcp 65001 > nul'
} catch {
    # 代码页切换失败时继续，地址本身仍可用
}

$Root = $PSScriptRoot
if (-not $Root) {
    $Root = Split-Path -Parent $MyInvocation.MyCommand.Path
}

$BackendDir = Join-Path $Root 'backend'
$AdminDir = Join-Path $Root 'admin'
$H5Dir = Join-Path $Root 'miniprogram'
$Python = Join-Path $BackendDir '.venv\Scripts\python.exe'
$EnvFile = Join-Path $BackendDir '.env'
$EnvExample = Join-Path $BackendDir '.env.example'

function Test-PortOpen {
    param([Parameter(Mandatory = $true)][int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        $opened = $async.AsyncWaitHandle.WaitOne(500, $false)
        if (-not $opened) {
            return $false
        }
        $client.EndConnect($async)
        return [bool]$client.Connected
    } catch {
        return $false
    } finally {
        if ($null -ne $client) {
            $client.Close()
        }
    }
}

if (-not (Test-Path -LiteralPath $Python)) {
    Write-Host '未找到 backend\.venv\Scripts\python.exe。' -ForegroundColor Red
    Write-Host '请先在 backend 目录创建 Python 3.12 虚拟环境并安装依赖：'
    Write-Host '  cd backend'
    Write-Host '  py -3.12 -m venv .venv'
    Write-Host '  .\.venv\Scripts\python.exe -m pip install -r requirements.txt'
    exit 1
}

if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    Write-Host '未找到 npm.cmd。请安装 Node.js 20 或更高版本后重开终端。' -ForegroundColor Red
    exit 1
}

if (-not (Test-Path -LiteralPath (Join-Path $AdminDir 'node_modules'))) {
    Write-Host '缺少 admin\node_modules。请先执行：cd admin; npm install' -ForegroundColor Red
    exit 1
}

if (-not (Test-Path -LiteralPath (Join-Path $H5Dir 'node_modules'))) {
    Write-Host '缺少 miniprogram\node_modules。请先执行：cd miniprogram; npm install' -ForegroundColor Red
    exit 1
}

if (-not (Test-Path -LiteralPath $EnvFile)) {
    if (-not (Test-Path -LiteralPath $EnvExample)) {
        Write-Host '缺少 backend\.env.example，无法生成 backend\.env。' -ForegroundColor Red
        exit 1
    }
    Copy-Item -LiteralPath $EnvExample -Destination $EnvFile
    Write-Host '已根据 backend\.env.example 生成 backend\.env'
}

Write-Host '正在灌入演示数据（可重复执行）...'
Push-Location $BackendDir
$seedCode = 1
try {
    & $Python -m app.seed
    $seedCode = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($seedCode -ne 0) {
    Write-Host "演示数据灌入失败，退出码 $seedCode" -ForegroundColor Red
    exit $seedCode
}

if (Test-PortOpen -Port 8000) {
    Write-Host '后端已在 8000 端口监听，跳过启动。'
} else {
    Start-Process -FilePath $Python -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000', '--reload') -WorkingDirectory $BackendDir -WindowStyle Normal | Out-Null
    Write-Host '已启动后端 uvicorn：127.0.0.1:8000'
}

if (Test-PortOpen -Port 5173) {
    Write-Host '管理后台已在 5173 端口监听，跳过启动。'
} else {
    Start-Process -FilePath 'cmd.exe' -ArgumentList @('/k', 'npm.cmd run dev') -WorkingDirectory $AdminDir -WindowStyle Normal | Out-Null
    Write-Host '已启动管理后台 Vite：127.0.0.1:5173'
}

if (Test-PortOpen -Port 5174) {
    Write-Host 'H5 已在 5174 端口监听，跳过启动。'
} else {
    Start-Process -FilePath 'cmd.exe' -ArgumentList @('/k', 'npm.cmd run dev:h5') -WorkingDirectory $H5Dir -WindowStyle Normal | Out-Null
    Write-Host '已启动 H5 预览：127.0.0.1:5174'
}

$banner = @'

喜+喜本地开发服务已拉起。后端、管理后台、H5 各自占用一个窗口。

后端 API        http://127.0.0.1:8000
Swagger 文档    http://127.0.0.1:8000/docs
ReDoc           http://127.0.0.1:8000/redoc
管理后台        http://127.0.0.1:5173
H5 预览         http://127.0.0.1:5174
推广落地页      http://127.0.0.1:5174/#/pages/promo/h5?invite_code=XX888888&channel=h5

默认演示账号
  管理员        手机号 13800000000    密码 Admin@123456
  嘉宾林清浅    手机号 13900000001    密码 Demo@123456
  嘉宾周明远    手机号 13900000002    密码 Demo@123456
  嘉宾苏婉清    手机号 13900000003    密码 Demo@123456
  嘉宾陈致远    手机号 13900000004    密码 Demo@123456
  红娘王红梅    手机号 13900000005    密码 Demo@123456    邀请码 XX888888

'@
Write-Host $banner
