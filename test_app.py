import unittest
import os
from datetime import date
from app import app, db
from models import Client, Article, Facture, LigneFacture, EntrepriseConfig

class FactuZenTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

        with app.app_context():
            db.create_all()
            # Créer la config de base
            config = EntrepriseConfig(
                nom="Test Corp",
                siret="11122233300044",
                tva_intracom="FR99111222333",
                adresse="123 Test Street",
                email="test@test.corp",
                telephone="0102030405"
            )
            db.session.add(config)
            db.session.commit()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def test_entreprise_config(self):
        # Tester le chargement de la page de config
        response = self.client.get('/config')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Corp", response.data)

        # Tester la modification
        response = self.client.post('/config', data={
            'nom': 'New Test Corp',
            'siret': '99999999999999',
            'tva_intracom': 'FR99999999999',
            'adresse': 'New Address',
            'email': 'new@test.corp',
            'telephone': '0908070605',
            'conditions_paiement': 'Paid on delivery'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"New Test Corp", response.data)

    def test_clients_crud(self):
        # Tester l'affichage initial
        response = self.client.get('/clients')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Aucun client enregistr", response.data)

        # Tester la création d'un client
        response = self.client.post('/clients', data={
            'nom': 'Jean Dupont',
            'adresse': '1 Rue de Paris',
            'email': 'jean@dupont.fr',
            'telephone': '0601020304',
            'siret': '44455566600011',
            'tva_intracom': 'FR11444555666'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Jean Dupont", response.data)

        # Tester la modification
        with app.app_context():
            c = Client.query.filter_by(nom="Jean Dupont").first()
            client_id = c.id

        response = self.client.post(f'/clients/edit/{client_id}', data={
            'nom': 'Jean Dupont Modifié',
            'adresse': '1 Rue de Paris',
            'email': 'jean@dupont.fr',
            'telephone': '0601020304',
            'siret': '44455566600011',
            'tva_intracom': 'FR11444555666'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Jean Dupont Modifi", response.data)

    def test_articles_crud(self):
        # Tester l'affichage initial
        response = self.client.get('/articles')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Aucun article enregistr", response.data)

        # Création article
        response = self.client.post('/articles', data={
            'nom': 'Prestation Web',
            'description': 'Développement de site',
            'prix_ht': '500.00',
            'taux_tva': '20.0'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Prestation Web", response.data)

    def test_facture_creation_and_pdf(self):
        # Créer d'abord un client et un article en BDD
        with app.app_context():
            c = Client(nom="Dupont Client")
            a = Article(nom="Widget Pro", prix_ht=100.0, taux_tva=20.0)
            db.session.add(c)
            db.session.add(a)
            db.session.commit()
            client_id = c.id

        # Créer une facture via POST
        response = self.client.post('/facture/creer', data={
            'numero': 'FAC-2025-0001',
            'client_id': str(client_id),
            'date_creation': '2025-01-01',
            'date_echeance': '2025-01-31',
            'remise_globale_percent': '0.0',
            'remise_globale_montant': '0.0',
            # Lignes de facture
            'nom_article[]': ['Widget Pro'],
            'prix_unitaire_ht[]': ['100.00'],
            'quantite[]': ['2.0'],
            'taux_tva[]': ['20.0'],
            'remise_percent[]': ['0.0']
        }, follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"FAC-2025-0001", response.data)

        # Vérifier que les calculs de totaux sont corrects
        with app.app_context():
            f = Facture.query.filter_by(numero="FAC-2025-0001").first()
            self.assertIsNotNone(f)
            self.assertEqual(f.total_ht, 200.0)
            self.assertEqual(f.total_tva, 40.0)
            self.assertEqual(f.total_ttc, 240.0)
            facture_id = f.id

        # Télécharger le PDF
        response = self.client.get(f'/facture/pdf/{facture_id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'application/pdf')

        # Passer le statut à 'Payée' (ce qui génère le reçu)
        response = self.client.post(f'/facture/statut/{facture_id}/Payée', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Pay\xc3\xa9e (Re\xc3\xa7u)", response.data)

        # Re-télécharger le PDF pour valider l'affichage en "Facture acquittée/Reçu"
        response = self.client.get(f'/facture/pdf/{facture_id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'application/pdf')

if __name__ == '__main__':
    unittest.main()
