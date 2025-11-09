# ⚡ Performance Optimization Guide

## 🐌 Current Performance Issues

If you're experiencing slow query times (> 30 seconds), here's why and how to fix it:

### Problem: Ollama LLM is Too Slow

**Symptoms:**
- Intent Classification: 50-60 seconds
- SQL Reasoning: 120+ seconds
- Total workflow: 3-4 minutes

**Root Causes:**
1. **Large model** (llama3.1:8b or llama2:7b) - Too slow on CPU
2. **CPU/GPU split** - Hybrid mode is slower than pure GPU
3. **No GPU** or **insufficient VRAM** - CPU-only inference is very slow

---

## ✅ Solutions (Ranked by Impact)

### 🥇 Solution 1: Use a Faster, Smaller Model (RECOMMENDED)

**llama3.2:3b** is 2-3x faster than 7-8B models with minimal quality loss:

```powershell
# Pull the faster model
ollama pull llama3.2:3b

# The config is already set to use it!
# Just restart your tests
python test_complete_workflow.py
```

**Expected Performance:**
- Intent Classification: **15-20s** (was 50-60s)
- SQL Reasoning: **30-40s** (was 120s+)
- **Total workflow: ~1 minute** (was 3-4 minutes)

---

### 🥈 Solution 2: Force GPU-Only Mode (If You Have NVIDIA GPU)

If you have an NVIDIA GPU with **8GB+ VRAM**, force Ollama to use GPU only:

```powershell
# Stop Ollama if running
Stop-Process -Name ollama -Force

# Set environment variable to use all GPU layers
$env:OLLAMA_NUM_GPU = 99

# Restart Ollama
ollama serve

# In another terminal, verify it's using GPU
ollama ps  # Should show 100% GPU, 0% CPU
```

**Expected Performance:**
- Intent Classification: **5-10s**
- SQL Reasoning: **15-25s**
- **Total workflow: ~30-40 seconds**

---

### 🥉 Solution 3: Use OpenAI/Cloud LLMs (Fastest)

For production use, switch to cloud LLMs:

```python
# In sql_generator/config.py
@dataclass
class LLMConfig:
    provider: str = "openai"  # or "anthropic", "azure"
    model: str = "gpt-4o-mini"  # Fast and cheap
    api_key: str = "your-api-key"
    temperature: float = 0.0
    max_tokens: int = 2000
    timeout: int = 10  # Cloud LLMs are much faster
```

**Expected Performance:**
- Intent Classification: **2-3s**
- SQL Reasoning: **5-8s**
- **Total workflow: ~15-20 seconds**

**Cost:** ~$0.001-0.003 per query (GPT-4o-mini)

---

## 📊 Performance Benchmarks

| Configuration | Intent Class | SQL Reasoning | Total Time | Cost |
|---------------|--------------|---------------|------------|------|
| **llama3.1:8b (CPU/GPU)** | 56s | 133s | **4 min** | Free |
| **llama3.2:3b (CPU/GPU)** | 18s | 40s | **1 min** | Free |
| **llama3.2:3b (GPU only)** | 8s | 20s | **30s** | Free |
| **GPT-4o-mini (Cloud)** | 2s | 6s | **15s** | $0.002 |

---

## 🔧 Additional Optimizations

### 1. Reduce Schema Context
Enable column pruning to send less data to LLM:

```python
result = await pipeline.run(
    query="Your question",
    project_id="adventureworks",
    enable_column_pruning=True  # Prune irrelevant columns
)
```

**Trade-off:** Adds 1 extra LLM call (5-10s) but reduces main LLM calls by 20-30%

### 2. Increase Similarity Thresholds
Retrieve fewer, more relevant results:

```python
from sql_generator.config import update_config

update_config(
    retrieval__table_similarity_threshold=0.3,  # Was 0.0
    retrieval__sql_pairs_similarity_threshold=0.8,  # Was 0.7
)
```

### 3. Reduce Token Limits
Limit LLM output tokens:

```python
update_config(
    llm__max_tokens=1500  # Reduced from 2000
)
```

### 4. Parallel Retrieval
Retrievals already run in parallel where possible (SQL Pairs + Instructions), but you can further optimize by caching:

```python
# Cache schema for multiple queries
schema_result = await schema_pipeline.run(query="", project_id="proj1")
# Reuse schema_result for multiple queries
```

---

## 🎯 Recommended Setup

For the **best balance of speed, quality, and cost**:

1. **Local Development:**
   ```powershell
   ollama pull llama3.2:3b
   # Use default config (already set to 3b)
   ```

2. **Production:**
   ```python
   # Switch to GPT-4o-mini or GPT-4o
   update_config(
       llm__provider="openai",
       llm__model="gpt-4o-mini",
       llm__timeout=10
   )
   ```

---

## 🐛 Troubleshooting

### Model Not Found
```powershell
ollama list  # Check available models
ollama pull llama3.2:3b  # Pull if missing
```

### Still Slow After Switching Models
```powershell
# Check what's running
ollama ps

# If wrong model is loaded, restart Ollama
Stop-Process -Name ollama -Force
ollama serve
```

### Out of Memory Errors
```powershell
# Use smaller model
ollama pull llama3.2:1b  # Even smaller (1B params)

# Or reduce context window
update_config(llm__max_tokens=1000)
```

---

## 📈 Monitoring Performance

Run the performance test to measure each component:

```powershell
python test_performance.py
```

**Target Times (with llama3.2:3b):**
- Historical Check: < 1s
- Intent Classification: 15-20s
- SQL Pairs: < 1s
- Instructions: < 1s
- DB Schema: < 1s
- SQL Reasoning: 30-40s
- **Total: ~1 minute**

---

## 💡 Future Optimizations

1. **Streaming LLM Responses** - Show reasoning as it's generated
2. **Prompt Caching** - Reuse system prompts across queries
3. **Batch Processing** - Process multiple queries in parallel
4. **Quantized Models** - Use Q4 or Q5 quantization (smaller, faster)
5. **Local GPU Optimization** - Fine-tune GPU memory allocation

---

## ❓ Questions?

Check your current performance:
```powershell
python test_performance.py
```

Check your Ollama setup:
```powershell
ollama ps  # What's running?
ollama list  # What models are available?
```
