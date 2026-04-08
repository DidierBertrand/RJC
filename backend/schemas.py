from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date

# Employee Schemas
class EmployeeBase(BaseModel):
    civilite: Optional[str] = None
    nom: Optional[str] = None
    prenom: Optional[str] = None
    tel_whatsapp: Optional[str] = None
    date_embauche: Optional[date] = None
    date_naissance: Optional[date] = None
    echelon: Optional[str] = None
    categorie: Optional[str] = None
    categorie_salarie: Optional[str] = None
    poste: Optional[str] = None
    departement: Optional[str] = None
    fonction: Optional[str] = None
    etablissement: Optional[str] = None
    code_banque: Optional[str] = None
    libelle_banque: Optional[str] = None
    code_guichet: Optional[str] = None
    cle_rib: Optional[str] = None
    compte_bancaire: Optional[str] = None
    rib: Optional[str] = None
    statut_marital: Optional[str] = "Célibataire"
    departement_origine: Optional[str] = None
    chef_lieu_origine: Optional[str] = None
    nombre_conjoints: Optional[int] = 0
    enfants_8_10: Optional[int] = 0
    enfants_11_21: Optional[int] = 0
    mot_de_passe_pdf: Optional[str] = None
    inclure_conjoint: Optional[bool] = False
    distance_km: Optional[float] = 0.0
    etablissement_id: Optional[int] = None

class EtablissementBase(BaseModel):
    CodeETablissement: str
    Libelle_Etablissement: str

class EtablissementCreate(EtablissementBase):
    pass

class Etablissement(EtablissementBase):
    IdEtablissement: int

    class Config:
        from_attributes = True

class EmployeeCreate(EmployeeBase):
    matricule: str = Field(..., min_length=1, max_length=50)
    nom: str # Still required for creation

class EmployeeUpdate(EmployeeBase):
    pass

class Employee(EmployeeBase):
    matricule: str
    etablissement_obj: Optional[Etablissement] = None

    class Config:
        from_attributes = True

# DB Configuration Schemas
class DBConfigBase(BaseModel):
    server: Optional[str] = None
    database: Optional[str] = None
    table_name: Optional[str] = "Employes"

class DBConfigCreate(DBConfigBase):
    pass

class DBConfig(DBConfigBase):
    id: int

    class Config:
        from_attributes = True
