# Gerar requirements.txt

pip freeze > requirements.txt


# Gerar venv

python -m venv meu_ambiente_virtual


# Ativar o ambiente virtual

meu_ambiente_virtual\Scripts\activate


# Install dependencias

pip install --upgrade pip setuptools wheel (opcional)

pip install -r requirements.txt

pip install playwright requests

python -m playwright install chromium

# Install Ollama

irm https://ollama.com/install.ps1 | iex

Ollama run llama3:8b


# Instalar o playwright

playwright install


# Garantir que o Ollama está rodando

ollama serve

(deixar este terminal aberto)


# Rodar o script

Abrir outro terminal e rodar o comando:

python thn_linkedin.py

# Modelos recomendados no Ollama

llama3 --> ollama pull llama3

mistral --> ollama pull mistral

gemma3 --> ollama pull gemma3

phi3 --> ollama pull phi3
