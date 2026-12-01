# Scrum vs. Waterfall — Simulador Pixel 2D com LangGraph + IA

Simulador educativo de gerenciamento de projetos de software com interface **Pixel Art 2D** e arquitetura de agentes baseada em **LangChain 1.0 + LangGraph 1.0 + Guardrail**, usando a **árvore de decisão como engenharia de prompt** para gerar cases e perguntas dinamicamente enquanto o jogo se desenvolve.

## Estrutura de Pastas (padrão `guardrail` + Pixel 2D)

```text
├── src/
│   ├── agente.py          # ChatOpenAI + @tool + create_agent + OpenAIModerationMiddleware
│   ├── graph_loop.py      # StateGraph LangGraph com loop (generate -> guardrail -> retry/END)
│   ├── prompt_tree.py     # Árvore de decisão usada como engenharia de prompt etapa a etapa
│   └── schemas.py         # Schemas Pydantic para saída estruturada e validação
├── game/                  # Motor de regras (GameEngine), métricas, personagens e provedores
├── web/                   # Interface Pixel Art 2D (tela inicial, cascata/Scrum e palco 2D)
├── tests/                 # Testes automatizados (engine, API HTTP e loop LangGraph)
├── langgraph.json         # Configuração do LangGraph CLI/Server
├── requirements.txt       # Dependências (LangChain 1.0, LangGraph 1.0, OpenAI, Pydantic)
├── .env.example           # Modelo de variáveis de ambiente
├── web_server.py          # Servidor local da interface Pixel 2D
└── main.py                # Modo terminal clássico
```

## Passo a passo de instalação no VS Code

1. **Crie e ative o ambiente virtual** (no terminal do VS Code):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

2. **Instale as dependências**:

```powershell
pip install -r requirements.txt
```

3. **Configure sua chave da OpenAI**:
   - Copie `.env.example` para `.env`:
     ```powershell
     Copy-Item .env.example .env
     ```
   - Abra o arquivo `.env` e coloque sua `OPENAI_API_KEY`.

4. **Inicie o jogo com a interface Pixel 2D**:

```powershell
python web_server.py
```

   - Abra `http://127.0.0.1:8000` no navegador ou via `Ctrl + Shift + P` → **Browser: Open Integrated Browser**.
   - Na tela inicial, clique em **GERAR CASE COM IA** (com tema opcional) para a IA criar um novo projeto do zero, escolha **SCRUM** ou **WATERFALL** e jogue com todas as perguntas e reações geradas em tempo real pelo loop LangGraph!

5. **Rodar os testes**:

```powershell
python -m unittest discover -s tests -v
```
