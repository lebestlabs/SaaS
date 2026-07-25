import unittest
import os
import json
from datetime import date, datetime, timedelta
from app import app, db
from models import (
    School, SubscriptionPlan, SchoolSubscription, SchoolYear,
    Level, Classe, Student, FeeConfig, FeeOption, StudentFeeOption,
    User, Payment, AuditLog
)

class ScolarZenTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['SECRET_KEY'] = 'test_secret_key'
        self.client = app.test_client()

        with app.app_context():
            db.create_all()

            # Seed SaaS Plans only if not already seeded
            if not SubscriptionPlan.query.filter_by(code='TRIAL').first():
                trial_plan = SubscriptionPlan(
                    code='TRIAL',
                    name='Essai (Trial) - 45 jours',
                    price_annual=0.0,
                    duration_days=45,
                    features_json='["feature.excel_import", "feature.detailed_fees", "feature.receipt_customization", "feature.sms_notifications"]'
                )
                db.session.add(trial_plan)

            if not SubscriptionPlan.query.filter_by(code='FREE').first():
                free_plan = SubscriptionPlan(
                    code='FREE',
                    name='Gratuit (Free)',
                    price_annual=0.0,
                    duration_days=None,
                    features_json='["feature.detailed_fees"]'
                )
                db.session.add(free_plan)

            db.session.commit()

            # Seed global super admin if not exists
            if not User.query.filter_by(role='SUPER_ADMIN').first():
                sa = User(
                    username='super_admin',
                    role='SUPER_ADMIN',
                    is_active=True
                )
                sa.set_password('superadmin123')
                db.session.add(sa)
                db.session.commit()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def login_as_super_admin(self):
        return self.client.post('/login', data={
            'step': 'credentials',
            'username': 'super_admin',
            'password': 'superadmin123'
        }, follow_redirects=True)

    def test_saas_multi_tenant_flow(self):
        # 1. Login as Super Admin and create a new school
        self.login_as_super_admin()

        response = self.client.post('/super-admin/schools/create', data={
            'nom': "Collège Moderne de Cocody",
            'code_etablissement': "CMC-01",
            'drena_zone': "DRENA Abidjan 1",
            'contact_telephone': "+225 01 02 03 04 05",
            'contact_email': "contact@cocody.edu",
            'code_acces': "1234"
        }, follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Coll\xc3\xa8ge Moderne de Cocody", response.data)

        # 2. Register Admin École using the 4-digit code "1234"
        response = self.client.post('/register-school', data={
            'code_acces': '1234',
            'username': 'admin_cocody',
            'email': 'admin@cocody.edu',
            'password': 'password123'
        }, follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Votre \xc3\xa9cole a \xc3\xa9t\xc3\xa9 activ\xc3\xa9e", response.data)

        # 3. Log in as the School Admin
        response = self.client.post('/login', data={
            'step': 'credentials',
            'username': 'admin_cocody',
            'password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Espace Administration \xc3\x89tablissement", response.data)

        # 4. Create Levels & Classes
        response = self.client.post('/school/classes/level-create', data={
            'name': '3ème',
            'is_exam': 'y'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with app.app_context():
            lvl = Level.query.filter_by(name='3ème').first()
            self.assertIsNotNone(lvl)
            self.assertTrue(lvl.is_exam)
            level_id = lvl.id

        response = self.client.post('/school/classes/class-create', data={
            'level_id': str(level_id),
            'class_name': '3ème 1'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with app.app_context():
            cls = Classe.query.filter_by(name='3ème 1').first()
            self.assertIsNotNone(cls)
            classe_id = cls.id

        # 5. Paramétrage des frais scolaires (barème de frais)
        response = self.client.post('/school/fees/save', data={
            'level_id': str(level_id),
            'frais_inscription': '10000',
            'frais_annexe': '5000',
            'frais_scolarite': '45000',
            'frais_exam_blanc_drena': '2000',
            'frais_exam_blanc_ecole': '1500',
            'frais_exam_ecole_exam': '1500'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        # 6. Create Student manually
        response = self.client.post('/school/students/create', data={
            'matricule': '20261020A',
            'nom': 'Aka',
            'prenom': 'Koffi',
            'sexe': 'Masculin',
            'statut': 'Non affecté',
            'classe_id': str(classe_id),
            'date_naissance': '2010-05-15',
            'lieu_naissance': 'Abidjan',
            'contact_pere_nom': 'Aka François',
            'contact_pere_tel': '+225 05 06 07 08 09'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        # 7. Check Student Fee Calculations
        # Total dû = Inscription (10000) + Annexe (5000) + Scolarité (45000) + Examens (2000 + 1500 + 1500 = 5000) = 65000 CFA
        with app.app_context():
            student = Student.query.filter_by(matricule='20261020A').first()
            school = School.query.get(student.school_id)
            active_year = school.active_year

            total_due = student.get_total_due(active_year)
            self.assertEqual(total_due, 65000.0)

            # Record Payment
            # Sequence sequence reception unique format
            seq = Payment.query.filter_by(school_id=school.id).count() + 1
            receipt_number = f"{school.code_acces}-{active_year.label}-{(seq):06d}"

            p = Payment(
                school_id=school.id,
                student_id=student.id,
                school_year_id=active_year.id,
                receipt_number=receipt_number,
                amount=25000.0,
                payment_mode='Espèces'
            )
            db.session.add(p)
            db.session.commit()

            self.assertEqual(student.get_total_paid(active_year), 25000.0)
            self.assertEqual(student.get_remaining_due(active_year), 40000.0)
            self.assertEqual(student.get_payment_status(active_year), 'En cours')
            payment_id = p.id

        # 8. Download ReportLab Receipt PDF
        response = self.client.get(f'/school/payments/receipt-pdf/{payment_id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'application/pdf')

    def test_subscription_auto_fallback(self):
        # Test time simulation and auto subscription degradation to FREE plan
        with app.app_context():
            school = School(nom="Test School", code_acces="9999", status="ACTIVE")
            db.session.add(school)
            db.session.flush()

            trial_plan = SubscriptionPlan.query.filter_by(code='TRIAL').first()

            # Create active subscription that expired yesterday
            expired_sub = SchoolSubscription(
                school_id=school.id,
                plan_id=trial_plan.id,
                start_date=date.today() - timedelta(days=50),
                end_date=date.today() - timedelta(days=5), # Expired 5 days ago
                status='ACTIVE'
            )
            db.session.add(expired_sub)
            db.session.commit()

        # Log in as Super Admin and trigger simulation
        self.login_as_super_admin()
        response = self.client.post('/super-admin/simulate-time', follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with app.app_context():
            sch = School.query.filter_by(code_acces="9999").first()
            self.assertEqual(sch.active_subscription.plan.code, 'FREE')

if __name__ == '__main__':
    unittest.main()
