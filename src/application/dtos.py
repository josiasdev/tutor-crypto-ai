from typing import Optional, List, Dict

from pydantic import BaseModel, Field, model_validator


class SourceItem(BaseModel):
    """Fragmento de documento utilizado como fonte da resposta."""

    file: str = Field(default="", description="Nome do arquivo de origem")
    page: Optional[int] = Field(default=None, description="Página do documento")
    axis: Optional[str] = Field(default=None, description="Eixo temático")
    score: Optional[float] = Field(default=None, description="Escore de relevância do fragmento")
    excerpt: Optional[str] = Field(default=None, description="Trecho literal recuperado do fragmento do documento")


class ChatRequest(BaseModel):
    """Requisição de pergunta enviada ao tutor."""

    pergunta: Optional[str] = Field(default=None, description="Pergunta do usuário sobre Criptomoedas e Tecnologia Blockchain")
    nivel: str = Field(default="Iniciante", description="Nível de conhecimento: 'Iniciante' ou 'Avançado'")
    mode: str = Field(default="Explicativo", description="Modo de estudo: 'Explicativo' ou 'Socrático'")
    session_id: Optional[str] = Field(default=None, description="Identificador da sessão da conversa")
    question: Optional[str] = Field(default=None, description="Alias em inglês de 'pergunta', mantido por compatibilidade")
    level: Optional[str] = Field(default=None, description="Alias em inglês de 'nivel', mantido por compatibilidade")

    @model_validator(mode="before")
    @classmethod
    def _normalize_aliases(cls, data):
        if isinstance(data, dict):
            if not data.get("pergunta") and data.get("question"):
                data["pergunta"] = data["question"]
            if data.get("level") and not data.get("nivel"):
                data["nivel"] = data["level"]
            if not data.get("mode") and data.get("modo"):
                data["mode"] = data["modo"]
        return data

    @model_validator(mode="after")
    def _validate_required(self):
        if not self.pergunta or not str(self.pergunta).strip():
            raise ValueError("O campo 'pergunta' e obrigatorio.")
        if self.nivel not in ("Iniciante", "Avançado"):
            # normaliza valores inesperados para manter compatibilidade
            if str(self.nivel).lower().startswith("avan"):
                self.nivel = "Avançado"
            else:
                self.nivel = "Iniciante"
        if self.mode in ("Socratico", "socratico", "SOCRATICO"):
            self.mode = "Socrático"
        if self.mode not in ("Explicativo", "Socrático"):
            self.mode = "Explicativo"
        return self


class ChatResponse(BaseModel):
    """Resposta completa do tutor para uma pergunta."""

    resposta: str = Field(description="Resposta do tutor em texto corrido")
    answer: Optional[str] = Field(default=None, description="Alias em inglês da resposta, mantido por compatibilidade")
    level: str = Field(default="Iniciante", description="Nível usado na resposta: Iniciante ou Avançado")
    mode: str = Field(default="Explicativo", description="Modo de estudo usado: Explicativo ou Socrático")
    grounded: bool = Field(default=False, description="Indica se a resposta foi ancorada nas fontes recuperadas")
    sources: List[SourceItem] = Field(default_factory=list, description="Fontes utilizadas para construir a resposta")
    session_id: Optional[str] = Field(default=None, description="Identificador da sessão da conversa")

    @model_validator(mode="after")
    def _sync_answer(self):
        if self.answer is None:
            self.answer = self.resposta
        if not self.resposta and self.answer:
            self.resposta = self.answer
        return self


class FeedbackRequest(BaseModel):
    """Avaliação do usuário sobre uma resposta do tutor."""

    session_id: str = Field(..., description="Identificador da sessão da conversa")
    message_id: Optional[int] = Field(default=None, description="Identificador da mensagem avaliada")
    rating: str = Field(..., description="Avaliação: 'util' ou 'nao_util'")
    comment: Optional[str] = Field(default=None, description="Comentário opcional do usuário")

    @model_validator(mode="after")
    def _validate_rating(self):
        normalized = str(self.rating).strip().lower()
        if normalized in ("util", "útil", "useful"):
            self.rating = "util"
        elif normalized in ("nao_util", "não_util", "nao util", "não útil", "not_useful"):
            self.rating = "nao_util"
        else:
            raise ValueError("O campo 'rating' deve ser 'util' ou 'nao_util'.")
        return self


class FeedbackResponse(BaseModel):
    """Confirmação do registro do feedback."""

    status: str = Field(description="Status do registro: 'ok'")
    feedback_id: int = Field(description="Identificador do feedback registrado")


class SessionMessage(BaseModel):
    """Mensagem salva no histórico da conversa."""

    id: int = Field(description="Identificador da mensagem")
    session_id: str = Field(description="Identificador da sessão da conversa")
    pergunta: str = Field(description="Pergunta feita pelo usuário")
    resposta: str = Field(description="Resposta do tutor")
    nivel: str = Field(description="Nível usado na conversa: Iniciante ou Avançado")
    mode: str = Field(description="Modo de estudo usado: Explicativo ou Socrático")
    grounded: bool = Field(description="Indica se a resposta foi ancorada nas fontes recuperadas")
    sources: List[SourceItem] = Field(default_factory=list, description="Fontes citadas na resposta")
    feedback: Optional[str] = Field(default=None, description="Feedback registrado: 'util' ou 'nao_util'")
    created_at: str = Field(description="Data e hora de criação da mensagem")


class SessionHistoryResponse(BaseModel):
    """Histórico completo de uma conversa."""

    session_id: str = Field(description="Identificador da sessão da conversa")
    messages: List[SessionMessage] = Field(default_factory=list, description="Mensagens da conversa, na ordem em que foram criadas")


class SessionSummary(BaseModel):
    """Resumo de uma conversa salva."""

    session_id: str = Field(description="Identificador da sessão da conversa")
    title: str = Field(default="", description="Título da conversa")
    created_at: str = Field(default="", description="Data e hora de criação da conversa")
    updated_at: str = Field(default="", description="Data e hora da última atualização")
    message_count: int = Field(default=0, description="Número de mensagens na conversa")


class SessionListResponse(BaseModel):
    """Lista de conversas salvas."""

    sessions: List[SessionSummary] = Field(default_factory=list, description="Conversas salvas")


class SessionRenameRequest(BaseModel):
    """Novo título para uma conversa."""

    title: str = Field(..., description="Novo título da conversa (1 a 80 caracteres)")

    @model_validator(mode="after")
    def _normalize_title(self):
        normalizado = " ".join(str(self.title).split())
        if not normalizado:
            raise ValueError("O titulo nao pode ficar vazio.")
        self.title = normalizado[:80]
        return self


class QuizGenerateRequest(BaseModel):
    """Requisição de geração de pergunta de quiz."""

    module_id: str = Field(..., description="Identificador do módulo: modulo_1 a modulo_5")
    level: str = Field(default="Iniciante", description="Nível: 'Iniciante' ou 'Avançado'")

    @model_validator(mode="after")
    def _normalize_level(self):
        if str(self.level).lower().startswith("avan"):
            self.level = "Avançado"
        else:
            self.level = "Iniciante"
        return self


class QuizGenerateResponse(BaseModel):
    """Pergunta de quiz gerada."""

    quiz_id: str = Field(description="Identificador único da pergunta gerada")
    module_id: str = Field(description="Identificador do módulo da pergunta")
    question: str = Field(description="Enunciado da pergunta")
    options: Dict[str, str] = Field(default_factory=dict, description="Alternativas A a D")
    sources: List[SourceItem] = Field(default_factory=list, description="Fontes usadas na pergunta")


class QuizAnswerRequest(BaseModel):
    """Resposta do usuário para uma pergunta de quiz."""

    session_id: str = Field(..., description="Identificador da sessão da conversa")
    module_id: str = Field(..., description="Identificador do módulo")
    quiz_id: str = Field(..., description="Identificador da pergunta gerada")
    selected_option: str = Field(..., description="Alternativa escolhida: A, B, C ou D")

    @model_validator(mode="after")
    def _normalize_option(self):
        self.selected_option = str(self.selected_option).strip().upper()
        if self.selected_option not in ("A", "B", "C", "D"):
            raise ValueError("O campo 'selected_option' deve ser A, B, C ou D.")
        return self


class ModuleProgress(BaseModel):
    """Progresso de uma sessão em um módulo da trilha."""

    session_id: str = Field(description="Identificador da sessão da conversa")
    module_id: str = Field(description="Identificador do módulo")
    attempts: int = Field(default=0, description="Número de tentativas no módulo")
    correct_answers: int = Field(default=0, description="Número de acertos no módulo")
    completed: bool = Field(default=False, description="Indica se o módulo foi concluído")
    updated_at: str = Field(default="", description="Data e hora da última atualização")


class QuizAnswerResponse(BaseModel):
    """Resultado da resposta a uma pergunta de quiz."""

    correct: bool = Field(description="Indica se a resposta está correta")
    correct_option: str = Field(description="Alternativa correta: A, B, C ou D")
    explanation: str = Field(default="", description="Explicação da resposta correta")
    sources: List[SourceItem] = Field(default_factory=list, description="Fontes da pergunta")
    progress: Optional[ModuleProgress] = Field(default=None, description="Progresso atualizado do módulo")


class ProgressResponse(BaseModel):
    """Progresso da sessão em todos os módulos da trilha."""

    session_id: str = Field(description="Identificador da sessão da conversa")
    modules: List[ModuleProgress] = Field(default_factory=list, description="Progresso por módulo")


class SurveyRequest(BaseModel):
    """Questionário pós-uso anônimo (Likert) com consentimento LGPD."""

    consent_accepted: bool = Field(..., description="Confirmação de consentimento LGPD; deve ser true para registrar")
    survey_type: str = Field(default="session", description="Tipo: 'session' (fim de sessão) ou 'module' (fim de módulo)")
    module_id: Optional[str] = Field(default=None, description="Identificador do módulo quando survey_type='module'")
    clarity_score: int = Field(..., ge=1, le=5, description="Clareza das respostas (1 a 5)")
    usability_score: int = Field(..., ge=1, le=5, description="Facilidade de uso (1 a 5)")
    trust_score: int = Field(..., ge=1, le=5, description="Confiança nas respostas/fontes (1 a 5)")
    sus_score: Optional[float] = Field(default=None, ge=0, le=100, description="Escore SUS opcional (0 a 100)")
    session_id: Optional[str] = Field(default=None, description="Identificador da sessão (usado apenas para gerar hash opaco anti-duplicidade; não é armazenado)")

    @model_validator(mode="after")
    def _validate_survey(self):
        if self.consent_accepted is not True:
            raise ValueError("O consentimento LGPD e obrigatorio para registrar a avaliacao.")
        tipo = str(self.survey_type).strip().lower()
        if tipo not in ("session", "module"):
            raise ValueError("O campo 'survey_type' deve ser 'session' ou 'module'.")
        self.survey_type = tipo
        if self.survey_type == "module":
            if not self.module_id or not str(self.module_id).strip():
                raise ValueError("O campo 'module_id' e obrigatorio quando survey_type='module'.")
            self.module_id = str(self.module_id).strip()
        else:
            self.module_id = None
        return self


class SurveyResponse(BaseModel):
    """Confirmação do registro do questionário pós-uso."""

    status: str = Field(description="Status do registro: 'ok' ou 'already_answered'")
    survey_id: Optional[int] = Field(default=None, description="Identificador do registro (quando criado)")
    message: str = Field(default="", description="Mensagem de confirmação")
