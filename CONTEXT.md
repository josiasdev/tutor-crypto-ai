# Contexto do Projeto: Agente de IA como Tutor Personalizado de Criptomoedas e Blockchain

## Visão Geral
O projeto Tutor Crypto AI é um Sistema Tutor Inteligente (ITS) baseado em Agentes de Inteligência Artificial e Recuperação Aumentada de Geração (RAG), projetado para apoiar o ensino-aprendizagem de Criptomoedas e Tecnologia Blockchain. A arquitetura executa modelos de linguagem localmente via Ollama para garantir privacidade de dados, autonomia operacional e controle contra alucinações factuais.

## Stack Tecnológica
- Backend: FastAPI (Python 3.10+) com validação via Pydantic, JWT leve e SSE para streaming
- Frontend: Streamlit (Python) com chat, trilha/quiz, feedback e avaliação pós-uso
- Inferência Local: Ollama executando Llama 3.1 (8B) e `nomic-embed-text`
- Banco Vetorial: ChromaDB (persistência local em `crypto_db/`)
- Recuperação: busca híbrida (vetorial/BM25), reranking local em CPU (FlashRank)
- Orquestração Cognitiva: LangChain e LangChain Expression Language (LCEL)
- Processamento Documental: PyPDF (`PyPDFLoader` e `RecursiveCharacterTextSplitter`), ingestão incremental por hash SHA-256
- Persistência: SQLite (`SQLITE_DB_PATH`) para sessões/mensagens/feedback/quiz/progresso/survey/latência
- Qualidade: pytest, ruff, mypy e GitHub Actions (inclui Gitleaks)

## Arquitetura e Responsabilidades das Camadas
O sistema adota princípios de Clean Architecture, dividindo o código em camadas:

- `app.py` (Apresentação Web): Interface Streamlit com tema claro/escuro e textos em PT-BR. Permite selecionar perfil (`Iniciante` ou `Avançado`), modo (`Explicação Direta` ou `Modo Socrático`), navegar entre Tutor e Trilha de Aprendizagem, conversar por streaming, consultar fontes, enviar feedback e responder questionário pós-uso anônimo (LGPD).
- `main.py` (API REST): Expõe endpoints de chat/stream, sessões, feedback, quiz/progresso, survey, admin (protegido por `ADMIN_TOKEN`), auth/token e health.
- `src/application/` (Aplicação): DTOs (`dtos.py`), casos de uso (`use_cases.py`) e porta de persistência (`ports.py`).
- `src/infrastructure/` (Infraestrutura):
  - `rag_service.py`: `TutorRAGService` com rewrite condicional, recuperação (vetorial/BM25/híbrida), reranking FlashRank, limiar `RAG_SCORE_THRESHOLD`, recusa determinística sem contexto e prompt adaptativo por nível/modo.
  - `guardrails.py`: bloqueio determinístico de injeção de prompt e pedidos financeiros antes do RAG/LLM.
  - `reranker_service.py`: reranker local (CPU/ONNX) com fallback.
  - `quiz_service.py`: geração/correção de quiz por módulo.
  - `document_loaders/ingest_data.py`: ingestão recursiva de PDFs, metadados (`source`, `page`, `axis`), incremental por SHA-256 e `--rebuild`.
  - `persistence/session_repository.py`: repositório SQLite para sessões/mensagens, feedback, quiz/progresso, survey anônimo e métricas de latência.
- `src/presentation/`: componentes visuais (`components.py`, `styles.py`) e autenticação (`auth.py`, JWT de sessão + `ADMIN_TOKEN`).
- `tests/`: testes unitários e integração (marcador `integration`).

## Estrutura de Dados (Corpus)
- `data/01_Tecnologia_Blockchain/`
- `data/02_Criptomoedas/`

## Endpoints Principais
- `POST /api/v1/chat` e `POST /api/v1/chat/stream`: pergunta/resposta (SSE no stream) com `grounded`, `sources`, `session_id`
- `GET /api/v1/sessions`, `GET/PATCH/DELETE /api/v1/sessions/{session_id}`, `GET /api/v1/sessions/{session_id}/messages`, `GET /api/v1/sessions/{session_id}/export`: gestão de conversas
- `POST /api/v1/feedback`: feedback (`util` / `nao_util`)
- `POST /api/v1/quiz/generate`, `POST /api/v1/quiz/answer`, `GET /api/v1/progress/{session_id}`: quiz e progresso
- `POST /api/v1/survey`: questionário pós-uso anônimo (Likert/LGPD)
- `GET /api/v1/admin/gaps`, `GET /api/v1/admin/gaps/export`: métricas/lacunas e CSV anonimizado (requer `ADMIN_TOKEN`)
- `POST /api/v1/auth/token`: token JWT leve de sessão
- `GET /health`: status da API, base vetorial e Ollama

## Ciclo Percepção-Decisão-Ação do Agente
1. Percepção: o estudante envia pergunta, nível e modo no Streamlit.
2. Roteamento/Sessão: o frontend chama a API FastAPI (JWT de sessão opcional).
3. Guardrails: bloqueio determinístico de injeção/pedido financeiro antes do RAG.
4. Recuperação Contextual: rewrite condicional + busca (vetorial/BM25/híbrida) + reranking local.
5. Decisão de Ancoragem: sem chunks acima do limiar, retorna recusa pedagógica sem chamar o LLM.
6. Geração Ancorada: com contexto suficiente, gera resposta adaptada ao nível/modo (streaming ou resposta completa).
7. Entrega e Registro: retorna resposta + fontes + grounded e persiste histórico/feedback/latência no SQLite.

## Comandos Rápidos de Operação
1. Ingestão de Dados: `python src/infrastructure/document_loaders/ingest_data.py --rebuild` (incremental por hash; `--rebuild` força reindexação completa)
2. Execução da API: `uvicorn main:app --reload`
3. Execução da Interface: `streamlit run app.py`
4. Lint/tipos: `ruff check .` e `mypy .`
5. Testes unitários: `pytest -m "not integration"`
6. Testes de integração (Ollama/API ativos): `pytest -m integration`
7. Avaliação RAG: `python scripts/eval_rag.py` (`--ragas` opcional, requer `requirements-eval.txt`)
