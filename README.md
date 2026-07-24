# FactuZen - Application de Création de Reçus et Factures en Python

**FactuZen** est une application Web Python moderne, élégante et robuste développée avec **Flask**, **SQLite** et **Bootstrap 5**. Elle permet de gérer facilement votre catalogue d'articles/services, vos clients, et de concevoir des factures professionnelles interactives avec calcul automatique des taxes (TVA) et des remises.

Une fois qu'une facture est marquée comme **"Payée"**, l'application génère automatiquement un **Reçu de Paiement** (ou Facture Acquittée) au format PDF, téléchargeable en un clic.

---

## 🚀 Fonctionnalités Clés

1. **Mon Entreprise (Configuration émetteur) :**
   - Renseignez vos coordonnées professionnelles (Nom, SIRET, N° TVA, Adresse).
   - Téléversez (uploadez) votre **logo** pour qu'il apparaisse proprement sur vos documents PDF.
   - Configurez vos conditions de paiement personnalisées.

2. **Gestion des Clients (CRUD) :**
   - Créez, modifiez et listez vos clients avec adresse complète, SIRET, email et téléphone.

3. **Catalogue d'Articles & Services (CRUD) :**
   - Enregistrez vos prestations de services ou vos produits physiques.
   - Associez-leur un prix unitaire HT et un taux de TVA par défaut (20%, 10%, 5.5%, etc.).

4. **Création & Gestion Dynamique des Factures :**
   - Interface interactive de création de factures.
   - Ajoutez des lignes d'articles d'un simple clic ou chargez des articles préenregistrés depuis votre catalogue.
   - Appliquez des **remises en % par ligne**, ou des **remises globales** (en % ou montant fixe HT) sur tout le document.
   - Visualisez les totaux (Total HT brut, Montant des remises, Bases de TVA, Total TVA, Total TTC) calculés en temps réel.
   - Suivi d'état : **Brouillon ➡️ Envoyée ➡️ Payée**.

5. **Génération de PDF Professionnels :**
   - Conception soignée et mise en page épurée via ReportLab.
   - Si la facture est en brouillon/envoyée ➡️ Document intitulé "**FACTURE**".
   - Si la facture est payée ➡️ Document intitulé "**FACTURE ACQUITTÉE / REÇU**".

---

## 🛠️ Prérequis & Installation

Assurez-vous d'avoir Python 3.8+ installé sur votre machine.

### 1. Cloner ou télécharger le dépôt
Placez-vous dans le répertoire du projet.

### 2. Installer les dépendances
Installez les bibliothèques requises en exécutant la commande suivante dans votre terminal :
```bash
pip install Flask Flask-SQLAlchemy reportlab
```

---

## 🏃 Comment démarrer l'application ?

Pour lancer le serveur de développement local :

```bash
python3 app.py
```

Une fois démarrée, ouvrez votre navigateur web favori et accédez à l'URL suivante :
👉 [**http://localhost:5000**](http://localhost:5000)

L'application initialise automatiquement la base de données SQLite `factures.db` à son premier lancement ainsi qu'une configuration d'entreprise par défaut que vous pourrez modifier à votre guise dans l'onglet **"Mon Entreprise"**.

---

## 🧪 Exécuter les tests automatisés

Un ensemble complet de tests unitaires et d'intégration a été conçu pour valider l'intégrité de la base de données, des calculs financiers et de la génération des PDF.

Pour exécuter les tests :
```bash
python3 -m unittest test_app.py
```

---

## 📁 Structure du Projet

* `app.py` : Point d'entrée de l'application Flask et définition de l'ensemble des routes (API et Web).
* `models.py` : Schéma de base de données SQLite défini avec Flask-SQLAlchemy (Entreprise, Client, Article, Facture, Lignes). Contient la logique interne d'arrondi et de prorata des taxes.
* `pdf_generator.py` : Logique de construction et de mise en page du PDF professionnel avec ReportLab.
* `test_app.py` : Tests unitaires.
* `templates/` : Fichiers HTML Jinja2 stylisés avec Bootstrap 5.
* `static/` : Dossier contenant les feuilles de style CSS et les logos téléversés.
