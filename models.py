import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class EntrepriseConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False, default="Mon Entreprise")
    siret = db.Column(db.String(50), nullable=True)
    tva_intracom = db.Column(db.String(50), nullable=True)
    adresse = db.Column(db.Text, nullable=True)
    email = db.Column(db.String(150), nullable=True)
    telephone = db.Column(db.String(50), nullable=True)
    conditions_paiement = db.Column(db.Text, nullable=True, default="Paiement à réception de facture.")
    logo_filename = db.Column(db.String(250), nullable=True)

class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False)
    adresse = db.Column(db.Text, nullable=True)
    email = db.Column(db.String(150), nullable=True)
    telephone = db.Column(db.String(50), nullable=True)
    siret = db.Column(db.String(50), nullable=True)
    tva_intracom = db.Column(db.String(50), nullable=True)

class Article(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    prix_ht = db.Column(db.Float, nullable=False, default=0.0)
    taux_tva = db.Column(db.Float, nullable=False, default=20.0) # ex: 20.0 pour 20%

class Facture(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(50), unique=True, nullable=False) # e.g. FAC-2025-0001
    date_creation = db.Column(db.Date, nullable=False)
    date_echeance = db.Column(db.Date, nullable=True)
    statut = db.Column(db.String(50), nullable=False, default="Brouillon") # Brouillon, Envoyée, Payée
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'), nullable=False)
    client = db.relationship('Client', backref=db.backref('factures', lazy=True))
    remise_globale_percent = db.Column(db.Float, nullable=False, default=0.0)
    remise_globale_montant = db.Column(db.Float, nullable=False, default=0.0)

    lignes = db.relationship('LigneFacture', backref='facture', cascade="all, delete-orphan", lazy=True)

    @property
    def total_ht_avant_remise(self):
        return sum(ligne.total_ht for ligne in self.lignes)

    @property
    def total_remise(self):
        # On calcule d'abord la somme des remises par ligne, puis la remise globale
        remise_lignes = sum(ligne.montant_remise for ligne in self.lignes)
        base_apres_lignes = self.total_ht_avant_remise - remise_lignes
        remise_globale = 0.0
        if self.remise_globale_percent > 0:
            remise_globale += base_apres_lignes * (self.remise_globale_percent / 100.0)
        if self.remise_globale_montant > 0:
            remise_globale += self.remise_globale_montant
        return remise_lignes + remise_globale

    @property
    def total_ht(self):
        # Total HT après toutes les remises
        total = self.total_ht_avant_remise - self.total_remise
        return max(0.0, total)

    @property
    def detail_tva(self):
        # Calcule la TVA par taux
        # On doit répartir la remise globale proportionnellement ou appliquer les taxes ligne par ligne.
        # Pour faire simple et précis : on applique les remises ligne par ligne s'il y en a,
        # et si remise globale, on l'applique au prorata des lignes sur la base HT pour chaque taux.
        totaux_par_taux = {}
        total_ht_lignes_apres_remise_ligne = 0.0
        lignes_data = []

        for ligne in self.lignes:
            ht_ligne = ligne.total_ht - ligne.montant_remise
            total_ht_lignes_apres_remise_ligne += ht_ligne
            lignes_data.append({
                'ht': ht_ligne,
                'taux_tva': ligne.taux_tva
            })

        # Remise globale à répartir
        remise_globale = 0.0
        base_apres_lignes = total_ht_lignes_apres_remise_ligne
        if self.remise_globale_percent > 0:
            remise_globale += base_apres_lignes * (self.remise_globale_percent / 100.0)
        if self.remise_globale_montant > 0:
            remise_globale += self.remise_globale_montant

        # Facteur de prorata pour la remise globale
        facteur_remise = 0.0
        if total_ht_lignes_apres_remise_ligne > 0:
            facteur_remise = max(0.0, 1.0 - (remise_globale / total_ht_lignes_apres_remise_ligne))

        for ld in lignes_data:
            ht_final = ld['ht'] * facteur_remise
            taux = ld['taux_tva']
            tva_calculee = ht_final * (taux / 100.0)
            if taux not in totaux_par_taux:
                totaux_par_taux[taux] = {'base_ht': 0.0, 'montant_tva': 0.0}
            totaux_par_taux[taux]['base_ht'] += ht_final
            totaux_par_taux[taux]['montant_tva'] += tva_calculee

        return totaux_par_taux

    @property
    def total_tva(self):
        return sum(info['montant_tva'] for info in self.detail_tva.values())

    @property
    def total_ttc(self):
        return self.total_ht + self.total_tva

class LigneFacture(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    facture_id = db.Column(db.Integer, db.ForeignKey('facture.id'), nullable=False)
    article_id = db.Column(db.Integer, db.ForeignKey('article.id'), nullable=True)
    article = db.relationship('Article')

    nom_article = db.Column(db.String(150), nullable=False) # Copie du nom au moment de la facturation
    description_article = db.Column(db.Text, nullable=True)
    quantite = db.Column(db.Float, nullable=False, default=1.0)
    prix_unitaire_ht = db.Column(db.Float, nullable=False)
    taux_tva = db.Column(db.Float, nullable=False, default=20.0)
    remise_percent = db.Column(db.Float, nullable=False, default=0.0)

    @property
    def total_ht(self):
        return self.quantite * self.prix_unitaire_ht

    @property
    def montant_remise(self):
        return self.total_ht * (self.remise_percent / 100.0)

    @property
    def total_ht_apres_remise(self):
        return self.total_ht - self.montant_remise

    @property
    def montant_tva(self):
        return self.total_ht_apres_remise * (self.taux_tva / 100.0)

    @property
    def total_ttc(self):
        return self.total_ht_apres_remise + self.montant_tva
