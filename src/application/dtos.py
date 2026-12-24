from typing import Optional, List

from pydantic import BaseModel, Field, model_validator


class SourceItem(BaseModel):
    file: str = Field(default="", description="Nome do arquivo de origem")
    page: Optional[int] = Field(default=None, description="Pagina do documento")
    axis: Optional[str] = Field(default=None, description="Eixo tematico")
    score: Optional[float] = Field(default=None, description="Escore de relevancia")
    excerpt: Optional[str] = Field(default=None, description="Trecho literal recuperado do chunk")


class ChatRequest(BaseModel):
    pergunta: Optional[str] = Field(default=None, description="Pergunta do usuario sobre Criptomoedas e Tecnologia Blockchain")
    nivel: str = Field(default="Iniciante", description="Nivel de conhecimento: 'Iniciante' ou 'Avancado'")
    mode: str = Field(default="Explicativo", description="Modo de estudo: 'Explicativo' ou 'Socratico'")
    session_id: Optional[str] = Field(default=None, description="Identificador da sessao")
    question: Optional[str] = Field(default=None, description="Alias para pergunta")
    level: Optional[str] = Field(default=None, description="Alias para nivel")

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
    resposta: str
    answer: Optional[str] = None
    level: str = "Iniciante"
    mode: str = "Explicativo"
    grounded: bool = False
    sources: List[SourceItem] = Field(default_factory=list)
    session_id: Optional[str] = None

    @model_validator(mode="after")
    def _sync_answer(self):
        if self.answer is None:
            self.answer = self.resposta
        if not self.resposta and self.answer:
            self.resposta = self.answer
        return self


class FeedbackRequest(BaseModel):
    session_id: str = Field(..., description="Identificador da sessao")
    message_id: Optional[int] = Field(default=None, description="Identificador da mensagem")
    rating: str = Field(..., description="Avaliacao: util ou nao_util")
    comment: Optional[str] = Field(default=None, description="Comentario opcional")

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
    status: str
    feedback_id: int


class SessionMessage(BaseModel):
    id: int
    session_id: str
    pergunta: str
    resposta: str
    nivel: str
    mode: str
    grounded: bool
    sources: List[SourceItem] = Field(default_factory=list)
    feedback: Optional[str] = None
    created_at: str


class SessionHistoryResponse(BaseModel):
    session_id: str
    messages: List[SessionMessage] = Field(default_factory=list)
