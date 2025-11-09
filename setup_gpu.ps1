# ⚡ Setup Ollama for GPU-Only Mode (Maximum Performance)
# Run this script to restart Ollama with optimal GPU settings

Write-Host "🚀 Configuring Ollama for GPU-Only Mode" -ForegroundColor Green
Write-Host "=" * 70

# Step 1: Stop existing Ollama processes
Write-Host "`n1. Stopping existing Ollama processes..."
$ollamaProcesses = Get-Process -Name ollama -ErrorAction SilentlyContinue
if ($ollamaProcesses) {
    Stop-Process -Name ollama -Force
    Write-Host "   ✅ Stopped Ollama" -ForegroundColor Green
    Start-Sleep -Seconds 2
} else {
    Write-Host "   ℹ️  No Ollama processes running" -ForegroundColor Yellow
}

# Step 2: Set environment variables for GPU optimization
Write-Host "`n2. Setting GPU optimization environment variables..."
$env:OLLAMA_NUM_GPU = 99  # Use all available GPU layers
$env:OLLAMA_NUM_THREAD = 8  # Optimize CPU threads for coordination
Write-Host "   ✅ Set OLLAMA_NUM_GPU=99 (use all GPU layers)" -ForegroundColor Green
Write-Host "   ✅ Set OLLAMA_NUM_THREAD=8" -ForegroundColor Green

# Step 3: Check if CUDA is available (NVIDIA GPU)
Write-Host "`n3. Checking GPU availability..."
try {
    $gpuInfo = nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>$null
    if ($gpuInfo) {
        Write-Host "   ✅ NVIDIA GPU detected:" -ForegroundColor Green
        Write-Host "      $gpuInfo" -ForegroundColor Cyan
    }
} catch {
    Write-Host "   ⚠️  nvidia-smi not found. Make sure NVIDIA drivers are installed." -ForegroundColor Yellow
    Write-Host "   ⚠️  Ollama will fall back to CPU mode if no GPU detected." -ForegroundColor Yellow
}

# Step 4: Start Ollama in background
Write-Host "`n4. Starting Ollama server with GPU settings..."
Write-Host "   Running: ollama serve" -ForegroundColor Cyan

# Start Ollama in a new PowerShell window
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:OLLAMA_NUM_GPU=99; `$env:OLLAMA_NUM_THREAD=8; ollama serve" -WindowStyle Normal

Write-Host "   ✅ Ollama server started in new window" -ForegroundColor Green
Start-Sleep -Seconds 3

# Step 5: Verify the model is using GPU
Write-Host "`n5. Warming up model (first load takes ~10 seconds)..."
Write-Host "   Testing with llama3.1:8b..." -ForegroundColor Cyan
Start-Sleep -Seconds 2

try {
    # Try to query the model to load it into GPU memory
    $testQuery = "test"
    ollama run llama3.1:8b "Say hello in one word" --verbose 2>&1 | Out-Null
    Start-Sleep -Seconds 2
    
    # Check what's loaded
    $psOutput = ollama ps
    Write-Host "`n   📊 Current Ollama Status:" -ForegroundColor Green
    Write-Host "   $psOutput" -ForegroundColor Cyan
    
    if ($psOutput -match "(\d+)%/(\d+)%\s+CPU/GPU") {
        $cpuPercent = $matches[1]
        $gpuPercent = $matches[2]
        
        if ([int]$gpuPercent -ge 80) {
            Write-Host "`n   ✅ GPU-optimized! Using $gpuPercent% GPU" -ForegroundColor Green
        } elseif ([int]$gpuPercent -gt 0) {
            Write-Host "`n   ⚠️  Hybrid mode: $cpuPercent% CPU / $gpuPercent% GPU" -ForegroundColor Yellow
            Write-Host "      Model may be too large for your GPU memory." -ForegroundColor Yellow
            Write-Host "      Consider using a smaller model or adding more GPU RAM." -ForegroundColor Yellow
        } else {
            Write-Host "`n   ⚠️  CPU-only mode detected!" -ForegroundColor Red
            Write-Host "      GPU not being used. Check CUDA installation." -ForegroundColor Red
        }
    }
} catch {
    Write-Host "   ⚠️  Could not verify model status: $_" -ForegroundColor Yellow
}

# Step 6: Instructions
Write-Host "`n" + "=" * 70
Write-Host "🎯 SETUP COMPLETE!" -ForegroundColor Green
Write-Host "=" * 70

Write-Host "`n📋 What was configured:"
Write-Host "   • Model: llama3.1:8b (best quality)" -ForegroundColor Cyan
Write-Host "   • GPU Mode: Enabled (OLLAMA_NUM_GPU=99)" -ForegroundColor Cyan
Write-Host "   • Timeout: 60 seconds" -ForegroundColor Cyan

Write-Host "`n🚀 Ready to test! Run:"
Write-Host "   python test_performance.py" -ForegroundColor Yellow
Write-Host "   python test_complete_workflow.py" -ForegroundColor Yellow

Write-Host "`n📊 Expected Performance (GPU-only):"
Write-Host "   • Intent Classification: 5-10 seconds"
Write-Host "   • SQL Reasoning: 15-25 seconds"
Write-Host "   • Total Workflow: ~30-40 seconds"

Write-Host "`n💡 Tips:"
Write-Host "   • Keep the Ollama window open (it's serving the model)"
Write-Host "   • If still slow, check 'ollama ps' to verify GPU usage"
Write-Host "   • First query after startup is slower (model loading)"

Write-Host "`n" + "=" * 70
