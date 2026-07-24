import os
from datetime import datetime, date
from flask import Flask, render_template, request, redirect, url_for, flash, send_file
from models import db, EntrepriseConfig, Client, Article, Facture, LigneFacture
from pdf_generator import generer_facture_pdf

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'factuzen_super_secret_key_12345')

# Configuration de la base de données SQLite
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'factures.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')

db.init_app(app)

# S'assurer que le dossier d'uploads existe
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialisation de la base de données et de la config entreprise par défaut
with app.app_context():
    db.create_all()
    # Créer une configuration d'entreprise par défaut si elle n'existe pas
    if not EntrepriseConfig.query.first():
        default_config = EntrepriseConfig(
            nom="Ma Super Entreprise",
            siret="12345678900012",
            tva_intracom="FR12123456789",
            adresse="10 Rue de la Paix, 75002 Paris",
            email="contact@masuperentreprise.fr",
            telephone="01 23 45 67 89",
            conditions_paiement="Paiement à réception de facture.\nEchéance à 30 jours fin de mois.\nPénalités de retard : 3 fois le taux d'intérêt légal."
        )
        db.session.add(default_config)
        db.session.commit()

# --- FILTRES JINJA ---
@app.template_filter('format_date')
def format_date_filter(val):
    if not val:
        return ''
    return val.strftime('%d/%m/%Y')

# --- ROUTES PRINCIPALES ---

@app.route('/')
def index():
    search_query = request.args.get('search', '')
    selected_statut = request.args.get('statut', '')

    query = Facture.query

    if selected_statut:
        query = query.filter(Facture.statut == selected_statut)

    if search_query:
        query = query.join(Client).filter(
            (Facture.numero.like(f'%{search_query}%')) |
            (Client.nom.like(f'%{search_query}%'))
        )

    # Trier par numéro ou date de création décroissante
    factures = query.order_by(Facture.numero.desc()).all()

    return render_template(
        'index.html',
        factures=factures,
        search_query=search_query,
        selected_statut=selected_statut
    )

# --- CONFIGURATION ENTREPRISE ---

@app.route('/config', methods=['GET', 'POST'])
def config():
    config_data = EntrepriseConfig.query.first()

    if request.method == 'POST':
        config_data.nom = request.form.get('nom')
        config_data.siret = request.form.get('siret')
        config_data.tva_intracom = request.form.get('tva_intracom')
        config_data.adresse = request.form.get('adresse')
        config_data.email = request.form.get('email')
        config_data.telephone = request.form.get('telephone')
        config_data.conditions_paiement = request.form.get('conditions_paiement')

        # Gestion du logo téléversé
        logo_file = request.files.get('logo')
        if logo_file and logo_file.filename != '':
            ext = os.path.splitext(logo_file.filename)[1]
            # Créer un nom unique pour éviter les conflits de cache
            filename = f"logo_{int(datetime.now().timestamp())}{ext}"
            logo_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            logo_file.save(logo_path)

            # Supprimer l'ancien logo s'il y en avait un
            if config_data.logo_filename:
                old_logo_path = os.path.join(app.config['UPLOAD_FOLDER'], config_data.logo_filename)
                if os.path.exists(old_logo_path):
                    try:
                        os.remove(old_logo_path)
                    except Exception:
                        pass

            config_data.logo_filename = filename

        db.session.commit()
        flash("La configuration de l'entreprise a bien été enregistrée.", "success")
        return redirect(url_for('config'))

    return render_template('config.html', config_data=config_data)

@app.route('/config/delete-logo')
def delete_logo():
    config_data = EntrepriseConfig.query.first()
    if config_data and config_data.logo_filename:
        logo_path = os.path.join(app.config['UPLOAD_FOLDER'], config_data.logo_filename)
        if os.path.exists(logo_path):
            try:
                os.remove(logo_path)
            except Exception:
                pass
        config_data.logo_filename = None
        db.session.commit()
        flash("Le logo a été supprimé.", "info")
    return redirect(url_for('config'))

# --- CRUD CLIENTS ---

@app.route('/clients', methods=['GET', 'POST'])
def clients():
    if request.method == 'POST':
        nom = request.form.get('nom')
        adresse = request.form.get('adresse')
        email = request.form.get('email')
        telephone = request.form.get('telephone')
        siret = request.form.get('siret')
        tva_intracom = request.form.get('tva_intracom')

        if not nom:
            flash("Le nom du client est obligatoire.", "danger")
        else:
            new_client = Client(
                nom=nom,
                adresse=adresse,
                email=email,
                telephone=telephone,
                siret=siret,
                tva_intracom=tva_intracom
            )
            db.session.add(new_client)
            db.session.commit()
            flash(f"Client '{nom}' ajouté avec succès.", "success")
            return redirect(url_for('clients'))

    all_clients = Client.query.order_by(Client.nom).all()
    return render_template('clients.html', clients=all_clients, client_to_edit=None)

@app.route('/clients/edit/<int:client_id>', methods=['GET', 'POST'])
def edit_client(client_id):
    client_to_edit = Client.query.get_or_404(client_id)

    if request.method == 'POST':
        client_to_edit.nom = request.form.get('nom')
        client_to_edit.adresse = request.form.get('adresse')
        client_to_edit.email = request.form.get('email')
        client_to_edit.telephone = request.form.get('telephone')
        client_to_edit.siret = request.form.get('siret')
        client_to_edit.tva_intracom = request.form.get('tva_intracom')

        if not client_to_edit.nom:
            flash("Le nom du client est obligatoire.", "danger")
        else:
            db.session.commit()
            flash(f"Client '{client_to_edit.nom}' mis à jour.", "success")
            return redirect(url_for('clients'))

    all_clients = Client.query.order_by(Client.nom).all()
    return render_template('clients.html', clients=all_clients, client_to_edit=client_to_edit)

@app.route('/clients/delete/<int:client_id>', methods=['POST'])
def delete_client(client_id):
    client_to_delete = Client.query.get_or_404(client_id)

    # Supprimer également les factures associées ?
    # Le modèle n'a pas cascade="all, delete" pour les factures mais on peut le gérer
    # ou interdire si des factures existent pour la traçabilité comptable.
    # Pour simplifier, on supprime tout pour ce client
    Facture.query.filter_by(client_id=client_id).delete()

    db.session.delete(client_to_delete)
    db.session.commit()
    flash(f"Client '{client_to_delete.nom}' et ses factures associées ont été supprimés.", "warning")
    return redirect(url_for('clients'))

# --- CRUD ARTICLES ---

@app.route('/articles', methods=['GET', 'POST'])
def articles():
    if request.method == 'POST':
        nom = request.form.get('nom')
        description = request.form.get('description')
        prix_ht = float(request.form.get('prix_ht', 0))
        taux_tva = float(request.form.get('taux_tva', 20.0))

        if not nom:
            flash("Le nom de l'article est obligatoire.", "danger")
        else:
            new_article = Article(
                nom=nom,
                description=description,
                prix_ht=prix_ht,
                taux_tva=taux_tva
            )
            db.session.add(new_article)
            db.session.commit()
            flash(f"Article '{nom}' enregistré avec succès.", "success")
            return redirect(url_for('articles'))

    all_articles = Article.query.order_by(Article.nom).all()
    return render_template('articles.html', articles=all_articles, article_to_edit=None)

@app.route('/articles/edit/<int:article_id>', methods=['GET', 'POST'])
def edit_article(article_id):
    article_to_edit = Article.query.get_or_404(article_id)

    if request.method == 'POST':
        article_to_edit.nom = request.form.get('nom')
        article_to_edit.description = request.form.get('description')
        article_to_edit.prix_ht = float(request.form.get('prix_ht', 0))
        article_to_edit.taux_tva = float(request.form.get('taux_tva', 20.0))

        if not article_to_edit.nom:
            flash("Le nom de l'article est obligatoire.", "danger")
        else:
            db.session.commit()
            flash(f"Article '{article_to_edit.nom}' mis à jour.", "success")
            return redirect(url_for('articles'))

    all_articles = Article.query.order_by(Article.nom).all()
    return render_template('articles.html', articles=all_articles, article_to_edit=article_to_edit)

@app.route('/articles/delete/<int:article_id>', methods=['POST'])
def delete_article(article_id):
    article_to_delete = Article.query.get_or_404(article_id)
    db.session.delete(article_to_delete)
    db.session.commit()
    flash(f"Article '{article_to_delete.nom}' supprimé.", "warning")
    return redirect(url_for('articles'))

# --- FACTURATION (CRÉATION / MODIFICATION) ---

@app.route('/facture/creer', methods=['GET', 'POST'])
def create_facture():
    all_clients = Client.query.order_by(Client.nom).all()
    all_articles = Article.query.order_by(Article.nom).all()

    # Générer un numéro de facture par défaut (FAC-YYYY-Nbr)
    current_year = datetime.now().year
    count_this_year = Facture.query.filter(Facture.numero.like(f'FAC-{current_year}-%')).count()
    next_num = f"FAC-{current_year}-{(count_this_year + 1):04d}"

    selected_client_id = request.args.get('client_id', type=int)

    if request.method == 'POST':
        numero = request.form.get('numero')
        client_id = request.form.get('client_id')
        date_creation_str = request.form.get('date_creation')
        date_echeance_str = request.form.get('date_echeance')
        remise_globale_percent = float(request.form.get('remise_globale_percent', 0.0) or 0.0)
        remise_globale_montant = float(request.form.get('remise_globale_montant', 0.0) or 0.0)

        date_creation = datetime.strptime(date_creation_str, '%Y-%m-%d').date() if date_creation_str else date.today()
        date_echeance = datetime.strptime(date_echeance_str, '%Y-%m-%d').date() if date_echeance_str else None

        # Vérifier l'existence d'un doublon de numéro
        exist = Facture.query.filter_by(numero=numero).first()
        if exist:
            flash(f"Le numéro {numero} existe déjà. Veuillez en choisir un autre.", "danger")
            return redirect(url_for('create_facture'))

        new_facture = Facture(
            numero=numero,
            client_id=client_id,
            date_creation=date_creation,
            date_echeance=date_echeance,
            remise_globale_percent=remise_globale_percent,
            remise_globale_montant=remise_globale_montant,
            statut="Brouillon"
        )

        db.session.add(new_facture)
        db.session.flush() # Récupérer l'id de la facture avant commit

        # Ajouter les lignes de facture transmises par le formulaire
        nom_articles = request.form.getlist('nom_article[]')
        prix_unitaires = request.form.getlist('prix_unitaire_ht[]')
        quantites = request.form.getlist('quantite[]')
        taux_tvas = request.form.getlist('taux_tva[]')
        remise_percents = request.form.getlist('remise_percent[]')

        for i in range(len(nom_articles)):
            if nom_articles[i].strip() != '':
                ligne = LigneFacture(
                    facture_id=new_facture.id,
                    nom_article=nom_articles[i],
                    prix_unitaire_ht=float(prix_unitaires[i] or 0),
                    quantite=float(quantites[i] or 1),
                    taux_tva=float(taux_tvas[i] or 20),
                    remise_percent=float(remise_percents[i] or 0)
                )
                db.session.add(ligne)

        db.session.commit()
        flash(f"La facture {numero} a bien été créée.", "success")
        return redirect(url_for('index'))

    return render_template(
        'facture_form.html',
        is_edit=False,
        clients=all_clients,
        articles_disponibles=all_articles,
        next_num=next_num,
        today=date.today().strftime('%Y-%m-%d'),
        selected_client_id=selected_client_id
    )

@app.route('/facture/modifier/<int:facture_id>', methods=['GET', 'POST'])
def edit_facture(facture_id):
    facture = Facture.query.get_or_404(facture_id)

    if facture.statut != "Brouillon":
        flash("Seules les factures au statut 'Brouillon' peuvent être modifiées.", "warning")
        return redirect(url_for('index'))

    all_clients = Client.query.order_by(Client.nom).all()
    all_articles = Article.query.order_by(Article.nom).all()

    if request.method == 'POST':
        client_id = request.form.get('client_id')
        date_creation_str = request.form.get('date_creation')
        date_echeance_str = request.form.get('date_echeance')
        remise_globale_percent = float(request.form.get('remise_globale_percent', 0.0) or 0.0)
        remise_globale_montant = float(request.form.get('remise_globale_montant', 0.0) or 0.0)

        facture.client_id = client_id
        facture.date_creation = datetime.strptime(date_creation_str, '%Y-%m-%d').date() if date_creation_str else date.today()
        facture.date_echeance = datetime.strptime(date_echeance_str, '%Y-%m-%d').date() if date_echeance_str else None
        facture.remise_globale_percent = remise_globale_percent
        facture.remise_globale_montant = remise_globale_montant

        # Supprimer les anciennes lignes et rajouter les nouvelles
        LigneFacture.query.filter_by(facture_id=facture.id).delete()

        nom_articles = request.form.getlist('nom_article[]')
        prix_unitaires = request.form.getlist('prix_unitaire_ht[]')
        quantites = request.form.getlist('quantite[]')
        taux_tvas = request.form.getlist('taux_tva[]')
        remise_percents = request.form.getlist('remise_percent[]')

        for i in range(len(nom_articles)):
            if nom_articles[i].strip() != '':
                ligne = LigneFacture(
                    facture_id=facture.id,
                    nom_article=nom_articles[i],
                    prix_unitaire_ht=float(prix_unitaires[i] or 0),
                    quantite=float(quantites[i] or 1),
                    taux_tva=float(taux_tvas[i] or 20),
                    remise_percent=float(remise_percents[i] or 0)
                )
                db.session.add(ligne)

        db.session.commit()
        flash(f"La facture {facture.numero} a été mise à jour.", "success")
        return redirect(url_for('index'))

    return render_template(
        'facture_form.html',
        is_edit=True,
        facture=facture,
        clients=all_clients,
        articles_disponibles=all_articles
    )

@app.route('/facture/statut/<int:facture_id>/<string:status>', methods=['POST'])
def update_status(facture_id, status):
    facture = Facture.query.get_or_404(facture_id)
    if status in ['Brouillon', 'Envoyée', 'Payée']:
        facture.statut = status
        db.session.commit()

        msg = f"Le statut de la facture {facture.numero} a été mis à jour : {status}."
        if status == 'Payée':
            msg += " Le reçu de paiement est maintenant disponible au téléchargement."
        flash(msg, "success")
    return redirect(url_for('index'))

@app.route('/facture/supprimer/<int:facture_id>', methods=['POST'])
def delete_facture(facture_id):
    facture = Facture.query.get_or_404(facture_id)
    db.session.delete(facture)
    db.session.commit()
    flash(f"La facture {facture.numero} a été supprimée.", "warning")
    return redirect(url_for('index'))

# --- TÉLÉCHARGEMENT DU PDF ---

@app.route('/facture/pdf/<int:facture_id>')
def download_pdf(facture_id):
    facture = Facture.query.get_or_404(facture_id)
    config_data = EntrepriseConfig.query.first()

    # S'assurer que le dossier temporaire existe
    tmp_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'temp_pdf')
    os.makedirs(tmp_dir, exist_ok=True)

    pdf_filename = f"{facture.numero}.pdf"
    pdf_path = os.path.join(tmp_dir, pdf_filename)

    # Génération
    generer_facture_pdf(facture, config_data, pdf_path)

    # Envoi au navigateur
    return send_file(pdf_path, as_attachment=False, mimetype='application/pdf', download_name=pdf_filename)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
