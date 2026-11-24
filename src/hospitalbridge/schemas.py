"""Contracts are entirely fictional, NOT real Tasy or MV API fields."""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MeasurementA(Strict):
    id: str = Field(min_length=1, max_length=100)
    codigo_loinc: str = Field(pattern=r"^[0-9]+-[0-9]$")
    valor: float = Field(ge=-1000, le=10000)
    unidade: str = Field(min_length=1, max_length=30)
    data: datetime


class MeasurementB(Strict):
    id_medida: str = Field(min_length=1, max_length=100)
    loinc: str = Field(pattern=r"^[0-9]+-[0-9]$")
    resultado: float = Field(ge=-1000, le=10000)
    unidade: str = Field(min_length=1, max_length=30)
    coletado_em: datetime


class SourceA(Strict):
    id_paciente: str = Field(min_length=1, max_length=100)
    sexo: Literal["M", "F", "O", "U"] = "U"
    id_atendimento: str = Field(min_length=1, max_length=100)
    dt_entrada: datetime
    tipo_atendimento: Literal["AMB", "EMER", "IMP"] = "AMB"
    status_atendimento: Literal["finalizado", "em_andamento"] = "finalizado"
    cid_principal: str | None = Field(default=None, max_length=20)
    observacoes: list[MeasurementA] = Field(default_factory=list, max_length=25)


class SourceB(Strict):
    cd_pessoa: str = Field(min_length=1, max_length=100)
    sexo: Literal["M", "F", "O", "U"] = "U"
    nr_atendimento: str = Field(min_length=1, max_length=100)
    data_admissao: datetime
    tp_atendimento: Literal["AMB", "EMER", "IMP"] = "AMB"
    situacao: Literal["concluido", "aberto"] = "concluido"
    codigo_diagnostico: str | None = Field(default=None, max_length=20)
    medidas: list[MeasurementB] = Field(default_factory=list, max_length=25)


class Batch(Strict):
    records: list[dict] = Field(min_length=1, max_length=100)


class CanonicalMeasurement(Strict):
    external_id: str
    loinc: str
    value: float
    unit: str
    date: datetime


class CanonicalEncounter(Strict):
    patient_external: str
    gender: Literal["male", "female", "other", "unknown"]
    encounter_external: str
    date: datetime
    encounter_class: Literal["AMB", "EMER", "IMP"]
    status: Literal["finished", "in-progress"]
    icd10: str | None
    measurements: list[CanonicalMeasurement]


class IngestResult(Strict):
    job_id: str
    status: str
    received: int
    resources_written: int
    error_code: str | None = None


class Sample(Strict):
    source: Literal["erp_a", "erp_b"]
    count: int = Field(ge=1, le=100)
