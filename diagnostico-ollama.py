"""
Diagnóstico completo do Ollama
Execute: python diagnostico_ollama.py
"""
import requests
import json
 
BASE = "http://localhost:11434"
MODEL = "llama3"
 
print("=" * 55)
print("  Diagnóstico Ollama")
print("=" * 55)
 
# 1. Ping básico
print("\n[1] Testando conexão básica...")
try:
    r = requests.get(BASE, timeout=5)
    print(f"    GET /  →  {r.status_code}  |  body: {r.text[:80]}")
except Exception as e:
    print(f"    ❌ Sem conexão: {e}")
 
# 2. Listar modelos
print("\n[2] Listando modelos disponíveis...")
for path in ["/api/tags", "/v1/models"]:
    try:
        r = requests.get(BASE + path, timeout=5)
        print(f"    GET {path}  →  {r.status_code}")
        if r.status_code == 200:
            print(f"    {r.text[:300]}")
    except Exception as e:
        print(f"    GET {path}  →  ❌ {e}")
 
# 3. Testar /api/chat
print("\n[3] Testando /api/chat ...")
try:
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": "Diga apenas: OK"}],
        "stream": False
    }
    r = requests.post(BASE + "/api/chat", json=payload, timeout=30)
    print(f"    POST /api/chat  →  {r.status_code}")
    print(f"    Resposta: {r.text[:300]}")
except Exception as e:
    print(f"    ❌ {e}")
 
# 4. Testar /api/generate
print("\n[4] Testando /api/generate ...")
try:
    payload = {
        "model": MODEL,
        "prompt": "Diga apenas: OK",
        "stream": False
    }
    r = requests.post(BASE + "/api/generate", json=payload, timeout=30)
    print(f"    POST /api/generate  →  {r.status_code}")
    print(f"    Resposta: {r.text[:300]}")
except Exception as e:
    print(f"    ❌ {e}")
 
# 5. Testar API compatível com OpenAI
print("\n[5] Testando /v1/chat/completions (OpenAI-compat) ...")
try:
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": "Diga apenas: OK"}]
    }
    r = requests.post(BASE + "/v1/chat/completions", json=payload, timeout=30)
    print(f"    POST /v1/chat/completions  →  {r.status_code}")
    print(f"    Resposta: {r.text[:300]}")
except Exception as e:
    print(f"    ❌ {e}")
 
print("\n" + "=" * 55)
print("  Cole o resultado acima no chat para diagnóstico.")
print("=" * 55)