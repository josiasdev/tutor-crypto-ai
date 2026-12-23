# Contexto do Projeto: Agente de IA como Tutor Personalizado de Criptomoedas e Blockchain

## Visão Geral
O projeto Tutor Crypto AI é um Sistema Tutor Inteligente (ITS) baseado em Agentes de Inteligência Artificial e Recuperação Aumentada de Geração (RAG), projetado para apoiar o ensino-aprendizagem de Criptomoedas e Tecnologia Blockchain. A arquitetura executa modelos de linguagem localmente via Ollama para garantir privacidade de dados, autonomia operacional e controle contra alucinações factuais.

## Stack Tecnológica
- Backend: FastAPI (Python 3.10+) com validação via Pydantic e controle de sessão JWT leve
- Frontend: Streamlit (Python) com histórico de sessão e interface de chat
- Inferência Local: Ollama executando Llama 3.1 (8B) e `nomic-embed-text`
- Banco Vetorial: ChromaDB (persistência local em `crypto_db/`)
- Orquestração Cognitiva: LangChain e LangChain Expression Language (LCEL)
- Processamento Documental: PyPDF (`PyPDFLoader` e `RecursiveCharacterTextSplitter`)
- Persistência de histórico: SQLite (`SQLITE_DB_PATH`)

## Arquitetura e Responsabilidades das Camadas
O sistema adota princípios de Clean Architecture, dividindo o código em camadas:

- `app.py` (Apresentação Web): Interface Streamlit com tema claro/escuro nativo (tom azul) e textos em português do Brasil. Permite selecionar perfil (`Iniciante` ou `Avançado`), modo (`Explicação Direta` ou `Modo Socrático`), navegar entre Tutor, Trilha de Aprendizagem e Sobre o Projeto, visualizar histórico, consultar fontes e enviar feedback. Ao clicar em "Estudar este módulo" na trilha, a navegação retorna automaticamente para a aba Tutor com a pergunta pronta.
- `main.py` (API REST): Expõe endpoints de chat, sessões, feedback, auth/token e health.
- `src/application/` (Aplicação): DTOs (`dtos.py`), casos de uso (`use_cases.py`) e porta de persistência (`ports.py`).
- `src/infrastructure/` (Infraestrutura):
  - `rag_service.py`: `TutorRAGService` com recuperação por score (limiar `RAG_SCORE_THRESHOLD`, top-k `RAG_TOP_K`), recusa determinística sem LLM quando não há contexto relevante, e prompt adaptativo por nível/modo.
  - `document_loaders/ingest_data.py`: ingestão recursiva de PDFs em `data/`, metadados (`source`, `page`, `axis`), flag `--rebuild` e resumo por eixo.
  - `persistence/session_repository.py`: repositório SQLite para histórico e feedback.
- `src/presentation/`: componentes visuais (`components.py`, `styles.py`) e autenticação JWT leve (`auth.py`).
- `tests/`: testes unitários e integração (`test_integration_tcc.py`, marcador `integration`).

## Estrutura de Dados (Corpus)
- `data/01_Tecnologia_Blockchain/`
- `data/02_Criptomoedas/`

## Endpoints Principais
- `POST /api/v1/chat`: pergunta/resposta com `grounded`, `sources`, `session_id`
- `GET /api/v1/sessions/{session_id}/messages`: histórico da sessão
- `DELETE /api/v1/sessions/{session_id}`: limpa sessão
- `POST /api/v1/feedback`: registra feedback (`util` / `nao_util`)
- `POST /api/v1/auth/token`: gera token JWT leve de sessão
- `GET /health`: status da API, base vetorial e conectividade com Ollama

## Ciclo Percepção-Decisão-Ação do Agente
1. Percepção: o estudante envia pergunta, nível e modo no Streamlit.
2. Roteamento/Sessão: o frontend chama a API FastAPI (com sessão JWT opcional).
3. Recuperação Contextual: o serviço RAG busca chunks com score no ChromaDB.
4. Decisão de Ancoragem: sem chunks acima do limiar, retorna recusa pedagógica sem chamar o LLM.
5. Geração Ancorada: com contexto suficiente, gera resposta adaptada ao nível/modo.
6. Entrega e Registro: retorna resposta + fontes + grounded e persiste histórico/feedback no SQLite.

## Comandos Rápidos de Operação
1. Ingestão de Dados: `python src/infrastructure/document_loaders/ingest_data.py --rebuild`
2. Execução da API: `uvicorn main:app --reload`
3. Execução da Interface: `streamlit run app.py`
4. Testes unitários: `pytest -m "not integration"`
5. Testes de integração (Ollama/API ativos): `pytest -m integration`
