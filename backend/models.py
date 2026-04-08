from sqlalchemy import Column, Integer, String, Boolean, Date, Float, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base

class Employe(Base):
    __tablename__ = "Employe"
    # Identification & Basic Info
    matricule = Column(String(50), primary_key=True, index=True)
    civilite = Column(String(20))
    nom = Column(String(100), nullable=False)
    prenom = Column(String(100))
    tel_whatsapp = Column(String(20))
    date_embauche = Column(Date, nullable=True)
    date_naissance = Column(Date, nullable=True)
    
    # Career & Structure (from CSV)
    echelon = Column(String(50))
    categorie = Column(String(50)) # categorie (number like 12, 11)
    categorie_salarie = Column(String(50)) # Catégorie du salarié (number like 1, 2)
    poste = Column(String(150))
    departement = Column(String(100))
    fonction = Column(String(150))
    etablissement = Column(String(100))
    etablissement_id = Column(Integer, ForeignKey("Etablissement.IdEtablissement"), nullable=True)
    
    # Banking Info (from CSV)
    code_banque = Column(String(50))
    libelle_banque = Column(String(100))
    code_guichet = Column(String(50))
    cle_rib = Column(String(10))
    compte_bancaire = Column(String(50))
    rib = Column(String(100)) # keeping for backward compatibility
    
    # Personal & Family
    statut_marital = Column(String(50), nullable=True) # Situation familiale
    departement_origine = Column(String(100))
    chef_lieu_origine = Column(String(100))
    nombre_conjoints = Column(Integer, default=0)
    enfants_8_10 = Column(Integer, default=0)
    enfants_11_21 = Column(Integer, default=0)
    
    # Technical & Settings
    mot_de_passe_pdf = Column(String(50))
    inclure_conjoint = Column(Boolean, default=False)
    distance_km = Column(Float, default=0.0)
    
    # Relationships
    children = relationship("Child", back_populates="parent")
    documents = relationship("Document", back_populates="employee")
    etablissement_obj = relationship("Etablissement", back_populates="employes")

class Etablissement(Base):
    __tablename__ = "Etablissement"
    IdEtablissement = Column(Integer, primary_key=True, index=True)
    CodeETablissement = Column(String(50), unique=True, nullable=False)
    Libelle_Etablissement = Column(String(200), nullable=False)

    employes = relationship("Employe", back_populates="etablissement_obj")

class Document(Base):
    __tablename__ = "Document"
    id = Column(Integer, primary_key=True, index=True)
    nom_fichier = Column(String(255), nullable=False)
    chemin_fichier = Column(String(500), nullable=False)
    dropbox_path = Column(String(500), nullable=True)
    dropbox_link = Column(String(1000), nullable=True)
    matricule_employe = Column(String(50), ForeignKey("Employe.matricule"))
    date_traitement = Column(DateTime, server_default=func.now())
    periode = Column(String(50))
    mois = Column(String(20))
    annee = Column(String(10))
    
    employee = relationship("Employe", back_populates="documents")
    messages = relationship("Message", back_populates="document")

class Message(Base):
    __tablename__ = "Message"
    id = Column(Integer, primary_key=True, index=True)
    telephone_destination = Column(String(20), nullable=False)
    document_id = Column(Integer, ForeignKey("Document.id"))
    statut = Column(String(50)) # 'sent', 'failed', 'pending'
    date_envoi = Column(DateTime, server_default=func.now())
    
    document = relationship("Document", back_populates="messages")

class ModeleMessage(Base):
    __tablename__ = "ModeleMessage"
    id = Column(Integer, primary_key=True, index=True)
    titre = Column(String(100), nullable=False)
    contenu = Column(String, nullable=False)

class JournalAction(Base):
    __tablename__ = "JournalAction"
    id = Column(Integer, primary_key=True, index=True)
    utilisateur_id = Column(Integer, ForeignKey("Utilisateur.id"))
    action = Column(String(255), nullable=False)
    details = Column(String)
    date_action = Column(DateTime, server_default=func.now())
    
    utilisateur = relationship("Utilisateur", back_populates="actions")

class JournalBug(Base):
    __tablename__ = "JournalBug"
    id = Column(Integer, primary_key=True, index=True)
    description = Column(String, nullable=False)
    severite = Column(String(50))
    statut = Column(String(50), default="open")
    date_rapport = Column(DateTime, server_default=func.now())

class Roles(Base):
    __tablename__ = "Roles"
    id = Column(Integer, primary_key=True, index=True)
    nom = Column(String(50), unique=True, nullable=False)
    
    utilisateurs = relationship("Utilisateur", back_populates="role")

class Utilisateur(Base):
    __tablename__ = "Utilisateur"
    id = Column(Integer, primary_key=True, index=True)
    nom_utilisateur = Column(String(100), unique=True, nullable=False)
    mot_de_passe = Column(String(255), nullable=False)
    email = Column(String(150))
    role_id = Column(Integer, ForeignKey("Roles.id"))
    date_creation = Column(DateTime, server_default=func.now())
    
    role = relationship("Roles", back_populates="utilisateurs")
    actions = relationship("JournalAction", back_populates="utilisateur")

class Child(Base):
    __tablename__ = "children"
    id = Column(Integer, primary_key=True, index=True)
    parent_id = Column(String(50), ForeignKey("Employe.matricule"))
    nom = Column(String(100), nullable=False)
    date_naissance = Column(Date, nullable=False)
    
    parent = relationship("Employe", back_populates="children")

class Distance(Base):
    __tablename__ = "distances"
    id = Column(Integer, primary_key=True, index=True)
    ville_destination = Column(String(100), unique=True, nullable=False)
    distance_km = Column(Float, nullable=False) # Distance from Douala

class SettingsPrime(Base):
    __tablename__ = "settings_primes"
    id = Column(Integer, primary_key=True, index=True)
    tarif_par_kilo = Column(Float, default=0.0)
    tarif_par_km = Column(Float, default=0.0)
    poids_employe = Column(Float, default=100.0)
    poids_conjoint = Column(Float, default=100.0)
    poids_enfant = Column(Float, default=50.0)

class DBConfig(Base):
    __tablename__ = "db_config"
    id = Column(Integer, primary_key=True, index=True)
    server = Column(String(200), nullable=True)
    database = Column(String(200), nullable=True)
    table_name = Column(String(200), default="Employes")
