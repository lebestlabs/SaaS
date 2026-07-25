import os
import json
import hashlib
from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# Permissions catalog is defined inside models.py for convenience and accessibility.
PERMISSIONS_CATALOG = {
    # Category A
    'schools.create': ('Créer une nouvelle école', 'Administration des écoles', 'Permet de créer une école'),
    'schools.edit': ('Modifier les informations d\'une école', 'Administration des écoles', 'Permet de modifier les infos d\'une école'),
    'schools.toggle_status': ('Activer / désactiver une école', 'Administration des écoles', 'Permet de suspendre ou réactiver une école'),
    'schools.access_code.manage': ('Gérer le code d\'accès à 4 chiffres', 'Administration des écoles', 'Permet de générer/régénérer le code d\'accès'),
    'schools.delete': ('Supprimer définitivement une école', 'Administration des écoles', 'Permet de supprimer une école'),
    'schools.global_dashboard.view': ('Consulter le tableau de bord global', 'Administration des écoles', 'Permet d\'accéder au dashboard Super Admin'),
    'schools.subscriptions.manage': ('Gérer les abonnements/plans SaaS', 'Administration des écoles', 'Permet d\'attribuer ou modifier des plans'),
    'schools.global_audit.view': ('Superviser l\'activité globale', 'Administration des écoles', 'Permet de consulter tous les logs'),

    # Category B
    'users.create': ('Créer un utilisateur', 'Gestion des utilisateurs', 'Permet d\'ajouter des comptables/utilisateurs'),
    'users.edit': ('Modifier un utilisateur', 'Gestion des utilisateurs', 'Permet d\'éditer les profils utilisateurs'),
    'users.toggle_status': ('Activer / désactiver un utilisateur', 'Gestion des utilisateurs', 'Permet d\'activer/bloquer un compte'),
    'users.delete': ('Supprimer un utilisateur', 'Gestion des utilisateurs', 'Permet de supprimer un utilisateur'),
    'users.role.assign': ('Attribuer un rôle', 'Gestion des utilisateurs', 'Permet d\'assigner des rôles globaux'),
    'users.permissions.assign': ('Attribuer des permissions individuelles', 'Gestion des utilisateurs', 'Permet de modifier finement les droits'),
    'users.password.reset': ('Réinitialiser le mot de passe', 'Gestion des utilisateurs', 'Permet de forcer un reset de mot de passe'),
    'users.2fa.enforce': ('Forcer l\'activation de la 2FA', 'Gestion des utilisateurs', 'Permet d\'obliger la double authentification'),
    'users.view': ('Consulter la liste des utilisateurs', 'Gestion des utilisateurs', 'Permet de voir la liste'),

    # Category C
    'school_config.edit': ('Modifier les informations de l\'école', 'Configuration de l\'école', 'Modifier nom, logo, en-tête officiel'),
    'classes.config.manage': ('Gérer les niveaux et formats', 'Configuration de l\'école', 'Gérer les niveaux et formats de nommage'),
    'classes.manage': ('Créer / modifier / supprimer une classe', 'Configuration de l\'école', 'Gérer les classes physiques'),
    'receipts.template.manage': ('Configurer les templates de reçus PDF', 'Configuration de l\'école', 'Modifier couleurs d\'accent, logo, etc.'),
    'notifications.template.manage': ('Configurer les modèles de SMS', 'Configuration de l\'école', 'Modifier les templates de SMS'),
    'reminders.config.manage': ('Configurer les paliers de relance', 'Configuration de l\'école', 'Paramétrer l\'échéancier des relances'),
    'payment_methods.config.manage': ('Configurer les moyens de paiement', 'Configuration de l\'école', 'Activer/désactiver espèces, mobile money, etc.'),
    'integrations.config.manage': ('Configurer les intégrations', 'Configuration de l\'école', 'Configurer les clés API SMS, Mobile Money'),

    # Category D
    'school_years.create': ('Créer une nouvelle année scolaire', 'Gestion des années scolaires', 'Ajouter des exercices scolaires'),
    'school_years.close': ('Clôturer une année scolaire', 'Gestion des années scolaires', 'Fermer l\'exercice en cours'),
    'school_years.archive.view': ('Consulter les années antérieures', 'Gestion des années scolaires', 'Visualiser les données archivées'),
    'school_years.compare': ('Comparer les indicateurs', 'Gestion des années scolaires', 'Comparer les taux de recouvrement'),

    # Category E
    'students.import': ('Importer depuis Excel', 'Gestion des élèves', 'Importer la liste des élèves en lot via XLSX'),
    'students.create': ('Ajouter un élève manuellement', 'Gestion des élèves', 'Créer une fiche élève individuelle'),
    'students.edit': ('Modifier un élève', 'Gestion des élèves', 'Éditer les fiches élèves'),
    'students.delete': ('Supprimer un élève', 'Gestion des élèves', 'Supprimer un élève'),
    'students.view': ('Consulter les fiches élèves', 'Gestion des élèves', 'Voir la liste et le dossier des élèves'),
    'students.export': ('Exporter la liste des élèves', 'Gestion des élèves', 'Exporter les élèves vers Excel/PDF'),
    'students.reassign_class': ('Réaffecter un élève de classe', 'Gestion des élèves', 'Transférer un élève d\'une classe à une autre'),
    'students.enrollment.manage': ('Gérer les inscriptions', 'Gestion des élèves', 'Inscrire des nouveaux élèves'),
    'students.reenrollment.manage': ('Gérer les réinscriptions', 'Gestion des élèves', 'Gérer les passages d\'une année à l\'autre'),
    'students.id_card.generate': ('Gérer les cartes scolaires', 'Gestion des élèves', 'Générer les cartes scolaires avec QR Code'),
    'students.duplicates.manage': ('Détecter et fusionner les doublons', 'Gestion des élèves', 'Nettoyer la base des doublons d\'import'),

    # Category F
    'fees.view': ('Consulter les barèmes de frais', 'Gestion des frais scolaires', 'Voir la configuration des tarifs'),
    'fees.manage': ('Créer / modifier un barème de frais', 'Gestion des frais scolaires', 'Modifier les tarifs par niveau/statut'),
    'fees.history.view': ('Consulter l\'historique des tarifs', 'Gestion des frais scolaires', 'Consulter les versions antérieures'),
    'fees.discounts.manage': ('Gérer bourses et exonérations', 'Gestion des frais scolaires', 'Accorder des bourses ou des réductions'),
    'fees.installment_plan.manage': ('Gérer les plans échelonnés', 'Gestion des frais scolaires', 'Mettre en place des échéanciers personnalisés'),

    # Category G
    'payments.create': ('Enregistrer un paiement', 'Gestion des paiements', 'Saisir un nouvel encaissement'),
    'payments.edit': ('Modifier un paiement existant', 'Gestion des paiements', 'Éditer un versement'),
    'payments.delete': ('Annuler / supprimer un paiement', 'Gestion des paiements', 'Supprimer un versement'),
    'payments.view': ('Consulter l\'historique des paiements', 'Gestion des paiements', 'Voir la liste des encaissements'),
    'payments.online.validate': ('Valider un paiement Mobile Money', 'Gestion des paiements', 'Confirmer les transactions mobiles'),
    'payments.export': ('Exporter les données de paiement', 'Gestion des paiements', 'Exporter les encaissements'),
    'payments.recovery_dashboard.view': ('Consulter le tableau de recouvrement', 'Gestion des paiements', 'Voir les statistiques de recouvrement'),
    'payments.risk_score.view': ('Consulter le score de risque', 'Gestion des paiements', 'Analyser le risque de retard'),

    # Category H
    'receipts.generate': ('Générer un reçu PDF', 'Reçus et documents', 'Produire le reçu officiel après paiement'),
    'receipts.reprint': ('Réimprimer un reçu', 'Reçus et documents', 'Réimprimer un reçu existant'),
    'receipts.bulk_print': ('Imprimer en lot', 'Reçus et documents', 'Imprimer des listes, reçus ou fiches en lot'),
    'receipts.verify': ('Vérifier l\'authenticité', 'Reçus et documents', 'Scanner le QR code pour valider le document'),

    # Category I
    'notifications.send_manual': ('Envoyer un SMS manuel', 'Notifications et relances', 'Envoyer une notification ponctuelle'),
    'reminders.trigger': ('Déclencher une campagne de relance', 'Notifications et relances', 'Lancer la relance des retards'),
    'notifications.history.view': ('Consulter l\'historique des envois', 'Notifications et relances', 'Voir le journal des SMS'),
    'notifications.center.manage': ('Gérer le centre de notifications', 'Notifications et relances', 'Gérer les configurations d\'envoi'),

    # Category J
    'reports.view': ('Consulter les rapports périodiques', 'Comptabilité et rapports', 'Voir les bilans financiers'),
    'reports.custom.generate': ('Générer un rapport personnalisé', 'Comptabilité et rapports', 'Créer des rapports financiers à la demande'),
    'reports.accounting.export': ('Export comptable normalisé', 'Comptabilité et rapports', 'Exporter au format CSV comptable'),
    'dashboards.view': ('Consulter les tableaux de bord', 'Comptabilité et rapports', 'Accéder aux statistiques visuelles de l\'école'),
    'dashboards.global.view': ('Consulter le tableau de bord Super Admin', 'Comptabilité et rapports', 'Dashboard global'),

    # Category K
    'audit.view': ('Consulter le journal d\'audit', 'Sécurité et audit', 'Consulter le journal d\'audit inviolable'),
    'security.policy.manage': ('Gérer la politique de sécurité', 'Sécurité et audit', 'Règles de mot de passe, durée de session'),
    'security.2fa.manage': ('Gérer la 2FA', 'Sécurité et audit', 'Paramètres de double authentification'),
    'security.alerts.view': ('Consulter les alertes d\'intrusion', 'Sécurité et audit', 'Voir les tentatives suspectes'),

    # Category L
    'backup.create': ('Lancer une sauvegarde', 'Sauvegardes et synchro', 'Déclencher une sauvegarde manuelle'),
    'backup.restore': ('Restaurer une sauvegarde', 'Sauvegardes et synchro', 'Restaurer une version précédente'),
    'backup.schedule.manage': ('Planifier les sauvegardes', 'Sauvegardes et synchro', 'Configurer les sauvegardes régulières'),
    'sync.trigger': ('Forcer la synchronisation', 'Sauvegardes et synchro', 'Forcer l\'envoi des données locales'),
    'sync.conflicts.manage': ('Résoudre les conflits', 'Sauvegardes et synchro', 'Gérer les conflits de synchronisation'),

    # Category M
    'parent_portal.manage': ('Gérer le portail parent', 'Fonctionnalités avancées', 'Activer/paramétrer le portail parent'),
    'parent_portal.view': ('Consulter les données du portail', 'Fonctionnalités avancées', 'Voir les accès parents'),
    'api.manage': ('Gérer les clés d\'API publiques', 'Fonctionnalités avancées', 'Générer des clés d\'API'),
    'settings.language.manage': ('Gérer le multi-langue', 'Fonctionnalités avancées', 'Changer la langue de l\'interface'),
    'settings.theme.manage': ('Gérer l\'apparence', 'Fonctionnalités avancées', 'Personnaliser le thème de l\'école'),

    # Category N
    'settings.general.manage': ('Paramètres généraux', 'Paramètres système', 'Accéder aux réglages de base'),
    'settings.license.manage': ('Gérer les licences', 'Paramètres système', 'Gérer les licences d\'utilisation'),
    'settings.system_logs.view': ('Consulter les logs techniques', 'Paramètres système', 'Voir les logs serveurs et erreurs'),

    # Category O
    'plans.manage': ('Gérer les plans d\'abonnement', 'Gestion des abonnements', 'Créer ou modifier des plans SaaS'),
    'plans.assign_to_school': ('Attribuer manuellement un plan', 'Gestion des abonnements', 'Faire un geste commercial à une école'),
    'plans.global_overview.view': ('Consulter la liste des abonnements', 'Gestion des abonnements', 'Superviser les échéances de toutes les écoles'),
    'plans.global_history.view': ('Consulter l\'historique des changements', 'Gestion des abonnements', 'Voir l\'historique des abonnements'),
    'subscription.view': ('Consulter l\'abonnement de son école', 'Gestion des abonnements', 'Accéder à l\'écran "Mon Abonnement"'),
    'subscription.subscribe': ('Souscrire ou renouveler', 'Gestion des abonnements', 'Initier un paiement d\'abonnement'),
    'subscription.autorenew.manage': ('Gérer la reconduction automatique', 'Gestion des abonnements', 'Activer ou non le renouvellement auto'),
}

FEATURES_CATALOG = {
    'feature.limit_students_100': 'Limitation à 100 élèves',
    'feature.limit_users_1': 'Limitation à 1 comptable',
    'feature.excel_import': 'Importation Excel d\'élèves',
    'feature.detailed_fees': 'Paramétrage des frais complet',
    'feature.receipt_customization': 'Personnalisation du reçu PDF (Logo, couleur)',
    'feature.sms_notifications': 'Notifications SMS automatiques',
    'feature.reminders': 'Relances automatiques de retard',
    'feature.risk_score': 'Score de risque de retard de paiement',
    'feature.online_payment': 'Paiement en ligne Mobile Money',
    'feature.parent_portal': 'Portail Parent',
    'feature.discounts': 'Bourses, réductions, exonérations',
    'feature.installment_plans': 'Paiements échelonnés',
    'feature.audit_log_unlimited': 'Journal d\'audit complet',
    'feature.api_access': 'Accès à l\'API publique',
    'feature.multi_year': 'Gestion multi-année scolaire',
    'feature.school_cards': 'Cartes scolaires imprimables',
    'feature.two_factor_auth': 'Authentification 2FA',
}

class School(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False)
    logo_filename = db.Column(db.String(250), nullable=True)
    color_accent = db.Column(db.String(10), default='#1B8A4B') # Default Green institutionnel
    code_acces = db.Column(db.String(4), unique=True, nullable=False) # 4-digit registration code
    code_etablissement = db.Column(db.String(50), nullable=True)
    drena_zone = db.Column(db.String(100), nullable=True)
    contact_telephone = db.Column(db.String(50), nullable=True)
    contact_email = db.Column(db.String(150), nullable=True)
    status = db.Column(db.String(20), default='ACTIVE') # ACTIVE or INACTIVE
    creation_date = db.Column(db.Date, default=date.today)
    address = db.Column(db.Text, nullable=True)
    ville = db.Column(db.String(100), default='Abidjan')

    # Relationships
    subscriptions = db.relationship('SchoolSubscription', backref='school', cascade="all, delete-orphan", lazy=True)
    years = db.relationship('SchoolYear', backref='school', cascade="all, delete-orphan", lazy=True)
    levels = db.relationship('Level', backref='school', cascade="all, delete-orphan", lazy=True)
    students = db.relationship('Student', backref='school', cascade="all, delete-orphan", lazy=True)
    users = db.relationship('User', backref='school', cascade="all, delete-orphan", lazy=True)
    payments = db.relationship('Payment', backref='school', cascade="all, delete-orphan", lazy=True)

    @property
    def active_subscription(self):
        # Returns the current active subscription (including trial, standard, premium, or fallback to free)
        sub = SchoolSubscription.query.filter_by(school_id=self.id, status='ACTIVE').first()
        return sub

    @property
    def active_year(self):
        return SchoolYear.query.filter_by(school_id=self.id, is_active=True).first()

    def has_feature(self, feature_code):
        # A school has a feature if its active plan has it.
        sub = self.active_subscription
        if not sub:
            return False
        plan = sub.plan
        if not plan:
            return False
        try:
            allowed_features = json.loads(plan.features_json)
        except Exception:
            allowed_features = []
        return feature_code in allowed_features

class SubscriptionPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False) # TRIAL, FREE, STANDARD, PREMIUM
    name = db.Column(db.String(100), nullable=False)
    price_annual = db.Column(db.Float, default=0.0)
    duration_days = db.Column(db.Integer, nullable=True) # e.g. 45 for trial, 365 for standard, Null for free
    features_json = db.Column(db.Text, nullable=False, default='[]') # JSON list of feature codes

    subscriptions = db.relationship('SchoolSubscription', backref='plan', lazy=True)

class SchoolSubscription(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey('subscription_plan.id'), nullable=False)
    start_date = db.Column(db.Date, nullable=False, default=date.today)
    end_date = db.Column(db.Date, nullable=True) # Expiry date, null means infinite
    status = db.Column(db.String(20), default='ACTIVE') # ACTIVE, EXPIRED, CANCELLED
    auto_renew = db.Column(db.Boolean, default=True)

class SchoolYear(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    label = db.Column(db.String(50), nullable=False) # e.g. '2025-2026'
    is_active = db.Column(db.Boolean, default=False)
    is_closed = db.Column(db.Boolean, default=False)

    fee_configs = db.relationship('FeeConfig', backref='school_year', cascade="all, delete-orphan", lazy=True)
    payments = db.relationship('Payment', backref='school_year', cascade="all, delete-orphan", lazy=True)

class Level(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False) # e.g. '6ème', '3ème', 'Tle D'
    is_exam = db.Column(db.Boolean, default=False)

    classes = db.relationship('Classe', backref='level', cascade="all, delete-orphan", lazy=True)
    fee_configs = db.relationship('FeeConfig', backref='level', cascade="all, delete-orphan", lazy=True)
    students = db.relationship('Student', backref='level', cascade="all, delete-orphan", lazy=True)

class Classe(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    level_id = db.Column(db.Integer, db.ForeignKey('level.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False) # e.g. '6ème 1', '6ème A'

    students = db.relationship('Student', backref='classe', cascade="all, delete-orphan", lazy=True)

class FeeConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    level_id = db.Column(db.Integer, db.ForeignKey('level.id'), nullable=False)
    school_year_id = db.Column(db.Integer, db.ForeignKey('school_year.id'), nullable=False)

    frais_inscription = db.Column(db.Float, default=0.0)
    frais_annexe = db.Column(db.Float, default=0.0)
    frais_scolarite = db.Column(db.Float, default=0.0) # For non affecté

    # Exam fees details
    frais_exam_blanc_drena = db.Column(db.Float, default=0.0)
    frais_exam_blanc_ecole = db.Column(db.Float, default=0.0)
    frais_exam_ecole_exam = db.Column(db.Float, default=0.0)

    version = db.Column(db.Integer, default=1)
    is_active = db.Column(db.Boolean, default=True)

    payments = db.relationship('Payment', backref='fee_config', lazy=True)

class FeeOption(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False) # e.g. 'Cantine', 'Transport'
    amount = db.Column(db.Float, default=0.0)

    student_options = db.relationship('StudentFeeOption', backref='fee_option', cascade="all, delete-orphan", lazy=True)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    matricule = db.Column(db.String(50), unique=True, nullable=False)
    nom = db.Column(db.String(100), nullable=False)
    prenom = db.Column(db.String(150), nullable=False)
    sexe = db.Column(db.String(20), nullable=False) # Masculin, Féminin
    statut = db.Column(db.String(30), nullable=False) # Affecté, Non affecté
    level_id = db.Column(db.Integer, db.ForeignKey('level.id'), nullable=False)
    classe_id = db.Column(db.Integer, db.ForeignKey('classe.id'), nullable=False)
    date_naissance = db.Column(db.Date, nullable=False)
    lieu_naissance = db.Column(db.String(150), nullable=True)

    # Contacts
    contact_pere_nom = db.Column(db.String(150), nullable=True)
    contact_pere_tel = db.Column(db.String(50), nullable=True)
    contact_mere_nom = db.Column(db.String(150), nullable=True)
    contact_mere_tel = db.Column(db.String(50), nullable=True)
    tuteur_nom = db.Column(db.String(150), nullable=True)
    tuteur_tel = db.Column(db.String(50), nullable=True)

    creation_date = db.Column(db.Date, default=date.today)

    # Discounts, scholarships
    bourse_percent = db.Column(db.Float, default=0.0) # Percentage deduction on tuition fees
    reduction_montant = db.Column(db.Float, default=0.0) # Flat amount deduction on the grand total

    # Relationships
    payments = db.relationship('Payment', backref='student', cascade="all, delete-orphan", lazy=True)
    fee_options = db.relationship('StudentFeeOption', backref='student', cascade="all, delete-orphan", lazy=True)
    notifications = db.relationship('Notification', backref='student', cascade="all, delete-orphan", lazy=True)

    def get_fee_config(self, school_year):
        # Fetch the active fee config for the student's level and year
        return FeeConfig.query.filter_by(
            school_id=self.school_id,
            level_id=self.level_id,
            school_year_id=school_year.id,
            is_active=True
        ).first()

    def get_total_due(self, school_year):
        # Call the central calculation logic:
        # Total dû = Frais d'inscription + Frais annexe + (Frais de scolarité if non-affecté) + (Frais d'examens if exam level) + Sum(Frais optionnels)
        config = self.get_fee_config(school_year)
        if not config:
            return 0.0

        total = 0.0

        # 1. Frais d'inscription & Frais annexe
        total += (config.frais_inscription or 0.0)
        total += (config.frais_annexe or 0.0)

        # 2. Scolarité (only if Non affecté)
        if self.statut == 'Non affecté':
            base_scolarite = (config.frais_scolarite or 0.0)
            # Apply bourse_percent deduction on scolarite
            if self.bourse_percent > 0:
                base_scolarite = base_scolarite * (1.0 - (self.bourse_percent / 100.0))
            total += base_scolarite

        # 3. Exam fees (if level is exam level)
        if self.level.is_exam:
            exam_fees = (config.frais_exam_blanc_drena or 0.0) + (config.frais_exam_blanc_ecole or 0.0) + (config.frais_exam_ecole_exam or 0.0)
            total += exam_fees

        # 4. Optional subscribed fees
        for sfo in self.fee_options:
            if sfo.school_year_id == school_year.id:
                total += (sfo.fee_option.amount or 0.0)

        # 5. Direct flat reduction on total scolarite
        total -= (self.reduction_montant or 0.0)

        return max(0.0, total)

    def get_total_paid(self, school_year):
        # Sum payments made in this school year
        return sum(p.amount for p in self.payments if p.school_year_id == school_year.id)

    def get_remaining_due(self, school_year):
        return max(0.0, self.get_total_due(school_year) - self.get_total_paid(school_year))

    def get_payment_status(self, school_year):
        due = self.get_total_due(school_year)
        if due <= 0:
            return 'Soldé'
        paid = self.get_total_paid(school_year)
        if paid >= due:
            return 'Soldé'
        elif paid > 0:
            return 'En cours'
        else:
            return 'En retard' # Default status if no payment done yet

class StudentFeeOption(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    fee_option_id = db.Column(db.Integer, db.ForeignKey('fee_option.id'), nullable=False)
    school_year_id = db.Column(db.Integer, db.ForeignKey('school_year.id'), nullable=False)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=True) # Null for Super Admin
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(150), nullable=True)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False) # SUPER_ADMIN, ADMIN_ECOLE, COMPTABLE, PARENT
    is_active = db.Column(db.Boolean, default=True)

    # 2FA Fields
    totp_secret = db.Column(db.String(100), nullable=True)
    is_2fa_enabled = db.Column(db.Boolean, default=False)

    # Relationships
    permissions = db.relationship('UserPermission', backref='user', cascade="all, delete-orphan", lazy=True)
    payments_recorded = db.relationship('Payment', backref='comptable', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_permission(self, permission_code):
        # Super admin has all permissions
        if self.role == 'SUPER_ADMIN':
            return True

        # Check explicit user-level surcharge first
        up = UserPermission.query.filter_by(user_id=self.id, permission_code=permission_code).first()
        if up is not None:
            return up.is_granted

        # Otherwise check if role default has it
        rp = RolePermission.query.filter_by(role=self.role, permission_code=permission_code).first()
        return rp is not None

class Permission(db.Model):
    code = db.Column(db.String(100), primary_key=True)
    label = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(250), nullable=True)

class RolePermission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(50), nullable=False)
    permission_code = db.Column(db.String(100), db.ForeignKey('permission.code'), nullable=False)

class UserPermission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    permission_code = db.Column(db.String(100), db.ForeignKey('permission.code'), nullable=False)
    is_granted = db.Column(db.Boolean, default=True)

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    school_year_id = db.Column(db.Integer, db.ForeignKey('school_year.id'), nullable=False)
    fee_config_id = db.Column(db.Integer, db.ForeignKey('fee_config.id'), nullable=True) # captured fee version

    receipt_number = db.Column(db.String(100), unique=True, nullable=False) # e.g. "054663-2025-2026-000123"
    amount = db.Column(db.Float, nullable=False)
    payment_date = db.Column(db.DateTime, default=datetime.utcnow)
    payment_mode = db.Column(db.String(50), nullable=False) # Espèces, Mobile Money, Chèque, Virement
    transaction_reference = db.Column(db.String(150), nullable=True)
    comptable_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    signature_electronique = db.Column(db.String(250), nullable=True)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=True)
    type = db.Column(db.String(50), nullable=False) # SMS, Email, WhatsApp
    recipient = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='SENT') # SENT, FAILED, PENDING
    sent_date = db.Column(db.DateTime, default=datetime.utcnow)

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    hash = db.Column(db.String(100), nullable=False)

    @classmethod
    def log_action(cls, school_id, user_id, action, details_dict=None):
        details_str = json.dumps(details_dict or {})

        # Hash chain logic
        last_log = cls.query.order_by(cls.id.desc()).first()
        prev_hash = last_log.hash if last_log else 'genesis'

        payload = f"{prev_hash}|{school_id}|{user_id}|{action}|{details_str}|{datetime.utcnow().isoformat()}"
        current_hash = hashlib.sha256(payload.encode('utf-8')).hexdigest()

        log = cls(
            school_id=school_id,
            user_id=user_id,
            action=action,
            details=details_str,
            hash=current_hash
        )
        db.session.add(log)
        db.session.commit()
        return log

# Export the central fee calculation helper for exact match
def calculerTotalDu(student, school_year):
    return student.get_total_due(school_year)
