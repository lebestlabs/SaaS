# zoePay - Logiciel SaaS Multi-Établissements de Gestion des Paiements de Scolarité

**zoePay** est une application Web Python moderne, élégante et robuste conçue avec **Flask**, **Flask-SQLAlchemy (SQLite)**, **Bootstrap 5**, et **ReportLab**. Elle offre une solution SaaS multi-écoles complète permettant aux établissements scolaires secondaires de suivre et de recouvrer efficacement les frais de scolarité, d'émettre des reçus de caisse officiels, d'importer des listes d'élèves en lot, et d'envoyer des rappels par SMS.

---

## 🚀 Fonctionnalités Clés

1. **Architecture SaaS Multi-Tenant :**
   - **Super Admin global** : Gestion des établissements, des formules d'abonnements, journal d'audit global inviolable, et simulation temporelle.
   - **Admin École** : Paramétrage des classes, configuration des barèmes de frais, gestion des comptables de caisse, et assistant d'importation d'élèves.
   - **Comptable / Caissier** : Recherche d'élèves en un clic, calculatrice de solde interactive, et encaissement avec génération de reçu officiel.
   - **Portail Parent** : Suivi de scolarité en lecture seule pour les parents d'élèves rattachés par leur contact téléphonique.

2. **Moteur Évolutif de Calcul des Frais :**
   - Établit dynamiquement le montant total dû selon 4 critères fondamentaux (Élève Affecté ou Non affecté par l'État, Niveau de classe d'examen ou non, et options de services souscrites comme la cantine ou le transport).
   - Prise en charge complète des bourses en pourcentage (%) et des réductions forfaitaires (CFA).
   - Versioning historique des tarifs pour figer les règles comptables sans altérer rétroactivement les paiements passés.

3. **Génération de Reçus de Caisse Officiels (PDF) :**
   - Réplique conforme de la structure administrative ivoirienne (Ministère de l'Éducation Nationale et de l'Alphabétisation / DESPS).
   - Intègre les armoiries de la République, un QR Code cryptographique unique de validation d'authenticité, et la conversion automatique des montants en toutes lettres en français (ex: *Cinquante mille francs CFA*).

4. **Sécurité d'Entreprise :**
   - Chiffrement fort des mots de passe.
   - Double authentification (**2FA**) via TOTP (type Google Authenticator / Authy) avec génération de QR code d'activation.
   - Journal d'audit inviolable chaîné cryptographiquement en SHA-256 (façon *hash-chain*) pour garantir l'intégrité de toutes les opérations financières.

---

## 🔑 Identifiants d'Accès par Défaut

* **Super Admin Global :**
  - **Identifiant :** `Lebest`
  - **Mot de passe :** `Lebest@`
  - **Adresse de connexion :** `http://localhost:5000/login`

---

## 🛠️ Installation & Démarrage rapide

Assurez-vous d'avoir Python 3.8+ installé.

### 1. Installer les dépendances
Installez les bibliothèques requises en exécutant la commande suivante dans votre terminal :
```bash
pip install Flask Flask-SQLAlchemy reportlab openpyxl num2words pyotp qrcode pillow
```

### 2. Démarrer l'application
Pour lancer le serveur de développement local :
```bash
python3 app.py
```

Une fois lancée, ouvrez votre navigateur et accédez à :
👉 [**http://localhost:5000**](http://localhost:5000)

L'application initialise automatiquement la base de données relationnelle `scolarzen.db` et configure le compte Super Admin `Lebest`.

---

## 📖 Parcours d'Utilisation Typique (Démonstration)

1. **Connexion Super Admin :** Connectez-vous avec `Lebest` / `Lebest@`. Allez dans l'onglet **Écoles** et créez un établissement (ex: code d'accès à 4 chiffres `1234`).
2. **Activation de l'École :** Allez sur `http://localhost:5000/register-school`, entrez le code `1234`, puis configurez le compte de l'administrateur de l'école (ex: `admin_cocody` / `password123`).
3. **Configuration École :** Connectez-vous avec ce nouveau compte administrateur.
   - Créez un Niveau (ex: `3ème` en cochant "classe d'examen").
   - Créez une Classe physique (ex: `3ème 1`).
   - Allez dans **Barèmes de frais** pour définir les tarifs (inscription, scolarité, examens blancs...).
4. **Inscription ou Import :** Ajoutez des élèves manuellement ou via l'assistant d'import Excel.
5. **Encaissement de Scolarité :** Allez dans l'onglet **Nouveau Paiement**, sélectionnez l'élève pour prévisualiser sa situation comptable, entrez le montant versé et validez. Le reçu officiel PDF ReportLab est immédiatement généré et disponible en téléchargement !

---

## 🧪 Exécution des Tests

Un ensemble de tests d'intégration complets valide le modèle relationnel, les bourses, le cycle de vie SaaS et la génération PDF :
```bash
python3 -m unittest test_app.py
```
