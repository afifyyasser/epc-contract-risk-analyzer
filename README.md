# EPC Contract Risk Analyzer

An AI Agent for analyzing risk clauses in EPC (Engineering, Procurement, and Construction) contracts in the oil & gas sector, built with a genuine LangGraph architecture (State + Loops + Conditional Routing). Supports fully local execution via Ollama or Claude API, with a professional web interface powered by FastAPI.

## The Problem It Solves

EPC contracts (especially in oil & gas) can run to hundreds of clauses, and reviewing them manually takes days or weeks. A single missed risky clause (an uncapped delay penalty, an unconditional bank guarantee, unlimited liability) can cost a company millions. This system reads the contract, splits it into clauses, and classifies each one (green/yellow/red) based on a customizable "red flags" library — so the bid team can focus its time on the clauses that actually carry risk instead of reading the entire document.

## Features

- **Smart PDF extraction** that works even when clause numbering formats differ between contracts (auto-detects two patterns)
- **Automatic table-of-contents cleanup** so it doesn't interfere with clause splitting
- **Per-clause classification** based on a customizable red-flags library (`config/red_flags_reference.json`)
- **Self-verification node** — any clause classified "red" is reviewed by an independent critic before being finalized, reducing false positives
- **Context-overflow protection** — any oversized clause is automatically truncated before being sent to the model
- **Full flexibility in model choice** — run fully locally via Ollama (complete data privacy) or use Claude API (higher accuracy)
- **Full API via FastAPI**, handling long-running requests with Background Tasks
- **Web interface** for uploading a file, tracking progress live, and viewing the final report
- **Docker-ready**

## Architecture

The system is built as a genuine Agent using LangGraph, not a linear script:


START -> load_contract -> split_clauses -> classify_current_clause
|
v
verify_if_red  (only if "red")
|
more clauses left? (conditional routing)
/                        
classify_current_clause      generate_report -> END
(loop back)

**Why a separate verification node?**
To reduce false positives. Any clause the first-pass analyzer classifies as "red" is re-reviewed by an independent "critic" using a different prompt before it reaches management. Green/yellow clauses skip this step to save cost and time (roughly a 70-80% reduction in model calls, depending on the contract's risk distribution).

## Project Structure
epc-contract-risk-analyzer/
├── api.py                    # FastAPI backend
├── run.py                     # Run directly from the terminal (no API)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── static/
│   └── index.html              # Web interface
├── config/
│   └── red_flags_reference.json  # Red-flags library - the system's "brain"
├── data/
│   └── sample_contract.txt       # Sample contract for testing
└── src/
├── state.py                  # Agent state definition
├── prompts.py                 # Classification and verification prompts
├── nodes.py                    # Graph nodes (load, split, classify, verify)
├── graph.py                     # StateGraph assembly and conditional loop
└── report.py                     # Final report generation

## Running the Project

### Option 1: Via Docker (recommended)

```bash
# Ollama must be running and listening on all network interfaces
OLLAMA_HOST=0.0.0.0:11434 ollama serve &
ollama pull qwen2.5:7b

docker compose up --build
```
Open `http://localhost:8000`

### Option 2: Locally without Docker

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

ollama serve &
ollama pull qwen2.5:7b

# Run directly from the terminal
python run.py data/sample_contract.txt

# Or run the API
uvicorn api:app --reload
```

### Option 3: Using Claude API instead of Ollama

Modify `OLLAMA_MODEL` in `src/nodes.py`, or add a separate provider-selection layer (see "Extension Points" below).

## Output

- `data/risk_report.md` - a tabular report sorted from highest to lowest risk
- `data/risk_report.json` - the same data in JSON format for integration with other systems

## Extension Points Built Into This Architecture (without breaking anything existing)

- **Adding a new node easily**: Want to add "compare against past contracts via a Vector DB"? Add a `retrieve_similar_clauses` node before `classify_current_clause` and pass its result into the prompt, without touching the rest of the graph.
- **Resuming after interruption**: The Checkpointer (`MemorySaver`) is already enabled. If you want real persistence across different run sessions (not just within the same process), swap `MemorySaver` for `SqliteSaver` or `PostgresSaver`.
- **Different numbering formats**: Modify `CLAUSE_PATTERN_WITH_KEYWORD` or `CLAUSE_PATTERN_NUMBERED` in `src/nodes.py` to match the actual format of any new contract.
- **OCR for scanned PDFs**: `_extract_text_from_pdf` in `src/nodes.py` currently returns empty text for image-only pages — integrating an OCR library (e.g., `pytesseract`) as an additional step is needed.

## Project Status and Testing Performed

- The loop logic and conditional routing were tested by mocking the LLM response, confirming that every clause is processed exactly once (no duplicates or omissions), and that only clauses classified "red" go through the second verification node.
- Tested on a real EPC contract in GTC format (127 clauses) using Ollama locally.
- The full API (file upload, progress tracking, receiving the final report) was tested via FastAPI's TestClient.

## Known Current Limitations

- Jobs in the API are stored in memory only (no persistent database) — they're lost if the server restarts.
- No OCR support for scanned PDFs yet.
- Small local models (like `llama3.2` 3B) showed relatively weak reasoning quality for this complex legal-classification task — larger models (`qwen2.5:7b` or above) or Claude API are recommended for serious use.