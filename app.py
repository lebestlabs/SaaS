import os
import io
import re
import json
import pyotp
import qrcode
from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from werkzeug.security import generate_password_hash
import openpyxl

from models import (
    db, School, SubscriptionPlan, SchoolSubscription, SchoolYear,
    Level, Classe, Student, FeeConfig, FeeOption, StudentFeeOption,
    User, Permission, RolePermission, UserPermission, Payment,
    Notification, AuditLog, PERMISSIONS_CATALOG, FEATURES_CATALOG, calculerTotalDu
)
from pdf_generator import generer_facture_pdf

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'zoepay_super_secret_key_987654321')

# SQLite Database Setup
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scolarzen.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')

db.init_app(app)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- DB INITIALIZATION & SEEDING ---
with app.app_context():
    db.create_all()

    # Seed Default SaaS Plans if empty
    if not SubscriptionPlan.query.first():
        trial_plan = SubscriptionPlan(
            code='TRIAL',
            name='Essai (Trial) - 45 jours',
            price_annual=0.0,
            duration_days=45,
            features_json='["feature.limit_students_100", "feature.limit_users_1", "feature.excel_import", "feature.detailed_fees", "feature.receipt_customization", "feature.sms_notifications", "feature.reminders", "feature.risk_score", "feature.online_payment", "feature.parent_portal", "feature.discounts", "feature.installment_plans", "feature.audit_log_unlimited", "feature.api_access", "feature.multi_year", "feature.school_cards", "feature.two_factor_auth"]'
        )
        free_plan = SubscriptionPlan(
            code='FREE',
            name='Gratuit (Free)',
            price_annual=0.0,
            duration_days=None,
            features_json='["feature.limit_students_100", "feature.limit_users_1", "feature.excel_import", "feature.detailed_fees", "feature.receipt_customization"]'
        )
        standard_plan = SubscriptionPlan(
            code='STANDARD',
            name='Standard',
            price_annual=250000.0,
            duration_days=365,
            features_json='["feature.excel_import", "feature.detailed_fees", "feature.receipt_customization", "feature.sms_notifications", "feature.reminders", "feature.discounts", "feature.installment_plans", "feature.multi_year", "feature.school_cards", "feature.two_factor_auth"]'
        )
        premium_plan = SubscriptionPlan(
            code='PREMIUM',
            name='Premium',
            price_annual=500000.0,
            duration_days=365,
            features_json='["feature.excel_import", "feature.detailed_fees", "feature.receipt_customization", "feature.sms_notifications", "feature.reminders", "feature.risk_score", "feature.online_payment", "feature.parent_portal", "feature.discounts", "feature.installment_plans", "feature.audit_log_unlimited", "feature.api_access", "feature.multi_year", "feature.school_cards", "feature.two_factor_auth"]'
        )
        db.session.add_all([trial_plan, free_plan, standard_plan, premium_plan])
        db.session.commit()

    # Seed Permissions Catalog
    for p_code, (p_label, p_cat, p_desc) in PERMISSIONS_CATALOG.items():
        if not Permission.query.filter_by(code=p_code).first():
            perm = Permission(code=p_code, label=p_label, category=p_cat, description=p_desc)
            db.session.add(perm)
    db.session.commit()

    # Seed default Role Permissions
    roles_defaults = {
        'ADMIN_ECOLE': [
            'users.create', 'users.edit', 'users.toggle_status', 'users.delete', 'users.view',
            'school_config.edit', 'classes.config.manage', 'classes.manage', 'receipts.template.manage',
            'notifications.template.manage', 'reminders.config.manage', 'payment_methods.config.manage',
            'integrations.config.manage', 'school_years.create', 'school_years.close', 'school_years.archive.view',
            'students.import', 'students.create', 'students.edit', 'students.delete', 'students.view',
            'students.reassign_class', 'students.enrollment.manage', 'students.id_card.generate',
            'fees.view', 'fees.manage', 'fees.history.view', 'fees.discounts.manage', 'fees.installment_plan.manage',
            'payments.create', 'payments.edit', 'payments.delete', 'payments.view', 'payments.export',
            'payments.recovery_dashboard.view', 'payments.risk_score.view', 'receipts.generate', 'receipts.reprint',
            'notifications.send_manual', 'reminders.trigger', 'notifications.history.view', 'reports.view',
            'reports.custom.generate', 'reports.accounting.export', 'dashboards.view', 'audit.view', 'backup.create',
            'sync.trigger', 'subscription.view', 'subscription.subscribe'
        ],
        'COMPTABLE': [
            'students.view', 'payments.create', 'payments.view', 'receipts.generate', 'receipts.reprint',
            'dashboards.view'
        ],
        'CAISSIER': [
            'students.view', 'payments.create', 'payments.view', 'receipts.generate', 'receipts.reprint',
            'dashboards.view'
        ],
        'ECONOME': [
            'fees.view', 'fees.manage', 'students.view', 'dashboards.view', 'reports.view'
        ],
        'SECRETAIRE': [
            'students.import', 'students.create', 'students.edit', 'students.view', 'dashboards.view'
        ],
        'PARENT': [
            'students.view', 'payments.view', 'dashboards.view'
        ]
    }
    for role, p_codes in roles_defaults.items():
        for p_code in p_codes:
            if not RolePermission.query.filter_by(role=role, permission_code=p_code).first():
                db.session.add(RolePermission(role=role, permission_code=p_code))
    db.session.commit()

    # Seed Default Global Super Admin
    if not User.query.filter_by(role='SUPER_ADMIN').first():
        sa = User(
            username='Lebest',
            email='superadmin@zoepay.com',
            role='SUPER_ADMIN',
            is_active=True
        )
        sa.set_password('Lebest@')
        db.session.add(sa)
        db.session.commit()


# --- HELPER DECORATORS & ACCESS CONTROLS ---

def get_current_school():
    school_id = session.get('school_id')
    if not school_id:
        return None
    return School.query.get(school_id)

def get_current_user():
    user_id = session.get('user_id')
    if not user_id:
        return None
    return User.query.get(user_id)

def check_permission(permission_code):
    user = get_current_user()
    if not user:
        return False
    return user.has_permission(permission_code)

def check_feature(feature_code):
    school = get_current_school()
    if not school:
        return False
    return school.has_feature(feature_code)

@app.context_processor
def inject_permissions():
    return dict(check_permission=check_permission, check_feature=check_feature)


# --- GENERAL ROUTES ---

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    role = session.get('role')
    if role == 'SUPER_ADMIN':
        return redirect(url_for('super_admin_dashboard'))
    elif role == 'ADMIN_ECOLE':
        return redirect(url_for('school_dashboard'))
    elif role == 'COMPTABLE':
        return redirect(url_for('comptable_dashboard'))
    elif role == 'CAISSIER':
        return redirect(url_for('caissier_dashboard'))
    elif role == 'ECONOME':
        return redirect(url_for('econome_dashboard'))
    elif role == 'SECRETAIRE':
        return redirect(url_for('secretaire_dashboard'))
    elif role == 'PARENT':
        return redirect(url_for('parent_dashboard'))

    return redirect(url_for('login'))


# --- AUTHENTICATION ROUTES ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        step = request.form.get('step')

        if step == 'credentials':
            username = request.form.get('username')
            password = request.form.get('password')

            user = User.query.filter_by(username=username).first()
            if not user or not user.check_password(password) or not user.is_active:
                flash("Identifiants incorrects ou compte suspendu.", "danger")
                return render_template('login.html', step='credentials')

            # Check 2FA
            if user.is_2fa_enabled:
                return render_template('login.html', step='2fa', user_id=user.id)

            # Standard login
            complete_login(user)
            return redirect(url_for('index'))

        elif step == '2fa':
            user_id = request.form.get('user_id')
            otp_token = request.form.get('otp_token')

            user = User.query.get_or_404(user_id)
            totp = pyotp.TOTP(user.totp_secret)
            if totp.verify(otp_token):
                complete_login(user)
                return redirect(url_for('index'))
            else:
                flash("Code OTP incorrect.", "danger")
                return render_template('login.html', step='2fa', user_id=user.id)

    return render_template('login.html', step='credentials')

def complete_login(user):
    session['user_id'] = user.id
    session['username'] = user.username
    session['role'] = user.role
    session['school_id'] = user.school_id

    if user.school:
        session['school_name'] = user.school.nom
        sub = user.school.active_subscription
        if sub:
            session['plan_name'] = sub.plan.name
            session['has_excel_import'] = user.school.has_feature('feature.excel_import')
            session['has_sms_notifications'] = user.school.has_feature('feature.sms_notifications')

    AuditLog.log_action(
        school_id=user.school_id,
        user_id=user.id,
        action="CONNEXION",
        details_dict={"username": user.username, "timestamp": datetime.now().isoformat()}
    )

@app.route('/logout')
def logout():
    user_id = session.get('user_id')
    school_id = session.get('school_id')
    if user_id:
        AuditLog.log_action(
            school_id=school_id,
            user_id=user_id,
            action="DECONNEXION",
            details_dict={"timestamp": datetime.now().isoformat()}
        )
    session.clear()
    flash("Vous avez été déconnecté avec succès.", "success")
    return redirect(url_for('login'))

@app.route('/register-school', methods=['GET', 'POST'])
def register_school():
    if request.method == 'POST':
        code_acces = request.form.get('code_acces')
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        school = School.query.filter_by(code_acces=code_acces).first()
        if not school:
            flash("Code d'accès d'école invalide ou inexistant.", "danger")
            return redirect(url_for('register_school'))

        # Check if Admin Account already exists for this school
        existing_admin = User.query.filter_by(school_id=school.id, role='ADMIN_ECOLE').first()
        if existing_admin:
            flash("Cette école possède déjà un compte administrateur actif.", "warning")
            return redirect(url_for('login'))

        # Check if username taken
        if User.query.filter_by(username=username).first():
            flash("Nom d'utilisateur déjà pris.", "danger")
            return redirect(url_for('register_school'))

        # Create Admin
        admin = User(
            school_id=school.id,
            username=username,
            email=email,
            role='ADMIN_ECOLE',
            is_active=True
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()

        # Seeding a default active year for the school
        default_year = SchoolYear(
            school_id=school.id,
            label="2025-2026",
            is_active=True,
            is_closed=False
        )
        db.session.add(default_year)
        db.session.commit()

        flash("Votre école a été activée avec succès ! Vous pouvez maintenant vous connecter.", "success")
        return redirect(url_for('login'))

    return render_template('register_school.html')


# --- PROFILE & SECURITY ROUTES ---

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = get_current_user()
    return render_template('profile.html', user=user)

@app.route('/profile/update', methods=['POST'])
def profile_update():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = get_current_user()
    user.email = request.form.get('email')
    db.session.commit()
    flash("Informations personnelles enregistrées.", "success")
    return redirect(url_for('profile'))

@app.route('/profile/password', methods=['POST'])
def profile_password():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = get_current_user()
    old_p = request.form.get('old_password')
    new_p = request.form.get('new_password')

    if not user.check_password(old_p):
        flash("Ancien mot de passe incorrect.", "danger")
    else:
        user.set_password(new_p)
        db.session.commit()
        flash("Votre mot de passe a bien été mis à jour.", "success")
    return redirect(url_for('profile'))

@app.route('/profile/2fa-qr')
def profile_2fa_qr():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = get_current_user()

    if not user.totp_secret:
        user.totp_secret = pyotp.random_base32()
        db.session.commit()

    provisioning_uri = pyotp.totp.TOTP(user.totp_secret).provisioning_uri(
        name=user.username,
        issuer_name="zoePay"
    )

    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(provisioning_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_byte_arr.seek(0)

    return send_file(img_byte_arr, mimetype='image/png')

@app.route('/profile/2fa-enable', methods=['POST'])
def profile_2fa_enable():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = get_current_user()
    otp_code = request.form.get('otp_code')

    totp = pyotp.TOTP(user.totp_secret)
    if totp.verify(otp_code):
        user.is_2fa_enabled = True
        db.session.commit()
        flash("La double authentification a été activée avec succès.", "success")
    else:
        flash("Code de validation OTP invalide.", "danger")
    return redirect(url_for('profile'))

@app.route('/profile/2fa-disable', methods=['POST'])
def profile_2fa_disable():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = get_current_user()
    user.is_2fa_enabled = False
    user.totp_secret = None
    db.session.commit()
    flash("La double authentification a été désactivée.", "warning")
    return redirect(url_for('profile'))


# --- SUPER ADMIN CONSOLE ROUTES ---

@app.route('/super-admin')
def super_admin_dashboard():
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    schools_count = School.query.count()
    students_count = Student.query.count()
    admins_count = User.query.filter_by(role='ADMIN_ECOLE').count()

    return render_template(
        'super_admin/dashboard.html',
        schools_count=schools_count,
        students_count=students_count,
        admins_count=admins_count
    )

@app.route('/super-admin/schools')
def super_admin_schools():
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    schools = School.query.all()
    # Generate random 4 digit code for next school
    import random
    generated_code = f"{random.randint(1000, 9999)}"

    return render_template(
        'super_admin/schools.html',
        schools=schools,
        generated_code=generated_code
    )

@app.route('/super-admin/schools/create', methods=['POST'])
def super_admin_school_create():
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    nom = request.form.get('nom')
    code_etablissement = request.form.get('code_etablissement')
    ville = request.form.get('ville', 'Abidjan')
    drena_zone = request.form.get('drena_zone')
    contact_tel = request.form.get('contact_telephone')
    contact_email = request.form.get('contact_email')
    code_acces = request.form.get('code_acces')

    if School.query.filter_by(code_acces=code_acces).first():
        flash("Ce code d'accès de 4 chiffres est déjà utilisé par une autre école.", "danger")
        return redirect(url_for('super_admin_schools'))

    school = School(
        nom=nom,
        code_etablissement=code_etablissement,
        ville=ville,
        drena_zone=drena_zone,
        contact_telephone=contact_tel,
        contact_email=contact_email,
        code_acces=code_acces,
        status='ACTIVE'
    )
    db.session.add(school)
    db.session.commit()

    # Auto attach default Trial SaaS plan for 45 days
    trial_plan = SubscriptionPlan.query.filter_by(code='TRIAL').first()
    if trial_plan:
        sub = SchoolSubscription(
            school_id=school.id,
            plan_id=trial_plan.id,
            start_date=date.today(),
            end_date=date.today() + timedelta(days=45),
            status='ACTIVE'
        )
        db.session.add(sub)
        db.session.commit()

    AuditLog.log_action(
        school_id=None,
        user_id=session.get('user_id'),
        action="CREATION_ECOLE",
        details_dict={"school_name": nom}
    )

    flash(f"L'école '{nom}' a été créée avec le code d'accès {code_acces}.", "success")
    return redirect(url_for('super_admin_schools'))

@app.route('/super-admin/schools/toggle/<int:school_id>', methods=['POST'])
def super_admin_school_toggle(school_id):
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    school = School.query.get_or_404(school_id)
    school.status = 'INACTIVE' if school.status == 'ACTIVE' else 'ACTIVE'
    db.session.commit()

    flash(f"Le statut de l'école '{school.nom}' a été modifié.", "info")
    return redirect(url_for('super_admin_schools'))

@app.route('/super-admin/schools/regenerate/<int:school_id>', methods=['POST'])
def super_admin_school_regenerate_code(school_id):
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    school = School.query.get_or_404(school_id)
    import random
    school.code_acces = f"{random.randint(1000, 9999)}"
    db.session.commit()

    flash(f"Nouveau code d'accès de 4 chiffres généré pour {school.nom} : {school.code_acces}.", "success")
    return redirect(url_for('super_admin_schools'))

@app.route('/super-admin/plans')
def super_admin_plans():
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    schools = School.query.all()
    plans = SubscriptionPlan.query.all()

    # Parse features for listing
    for p in plans:
        try:
            feats = json.loads(p.features_json)
            p.features_list = [FEATURES_CATALOG.get(f, f) for f in feats]
        except Exception:
            p.features_list = []

    return render_template('super_admin/plans.html', schools=schools, plans=plans)

@app.route('/super-admin/plans/assign', methods=['POST'])
def super_admin_plan_assign():
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    school_id = request.form.get('school_id')
    plan_code = request.form.get('plan_code')
    duration_days = request.form.get('duration_days')

    school = School.query.get_or_404(school_id)
    plan = SubscriptionPlan.query.filter_by(code=plan_code).first_or_404()

    # Terminate existing active subscription
    active_sub = SchoolSubscription.query.filter_by(school_id=school_id, status='ACTIVE').first()
    if active_sub:
        active_sub.status = 'EXPIRED'

    # Calculate end date
    days = int(duration_days) if duration_days else plan.duration_days
    end_dt = date.today() + timedelta(days=days) if days else None

    new_sub = SchoolSubscription(
        school_id=school_id,
        plan_id=plan.id,
        start_date=date.today(),
        end_date=end_dt,
        status='ACTIVE'
    )
    db.session.add(new_sub)
    db.session.commit()

    AuditLog.log_action(
        school_id=school_id,
        user_id=session.get('user_id'),
        action="CHANGEMENT_ABONNEMENT",
        details_dict={"plan_code": plan_code, "end_date": end_dt.isoformat() if end_dt else "Null"}
    )

    flash(f"L'abonnement de '{school.nom}' a été mis à jour vers le plan: {plan.name}.", "success")
    return redirect(url_for('super_admin_plans'))

@app.route('/super-admin/simulate-time', methods=['POST'])
def super_admin_simulate_time():
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))

    # Simulation: Check subscriptions expiry and automatically fallback expired ones to FREE plan
    all_subs = SchoolSubscription.query.filter_by(status='ACTIVE').all()
    free_plan = SubscriptionPlan.query.filter_by(code='FREE').first()

    expired_count = 0
    today_dt = date.today()

    for sub in all_subs:
        if sub.end_date and sub.end_date < today_dt:
            sub.status = 'EXPIRED'

            # Auto-assign FREE plan
            new_sub = SchoolSubscription(
                school_id=sub.school_id,
                plan_id=free_plan.id,
                start_date=today_dt,
                end_date=None,
                status='ACTIVE'
            )
            db.session.add(new_sub)
            expired_count += 1

            AuditLog.log_action(
                school_id=sub.school_id,
                user_id=None,
                action="EXPIRATION_ABONNEMENT_AUTO",
                details_dict={"old_plan": sub.plan.code, "new_plan": "FREE"}
            )

    db.session.commit()
    flash(f"Simulation terminée. {expired_count} abonnements expirés ont été basculés vers le plan GRATUIT.", "info")
    return redirect(url_for('super_admin_dashboard'))

@app.route('/super-admin/audit')
def super_admin_audit():
    if 'user_id' not in session or session.get('role') != 'SUPER_ADMIN':
        return redirect(url_for('login'))
    logs = AuditLog.query.order_by(AuditLog.id.desc()).all()
    return render_template('super_admin/audit.html', logs=logs)


# --- SCHOOL ADMIN CONSOLE ROUTES ---

@app.route('/school')
def school_dashboard():
    if 'user_id' not in session or session.get('role') != 'ADMIN_ECOLE':
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    total_students = Student.query.filter_by(school_id=school.id).count()

    # Financial indicators calculation for the active school year
    total_due_year = 0.0
    total_paid_year = 0.0
    late_students_count = 0

    if active_year:
        for student in Student.query.filter_by(school_id=school.id).all():
            due = student.get_total_due(active_year)
            paid = student.get_total_paid(active_year)
            total_due_year += due
            total_paid_year += paid
            if student.get_payment_status(active_year) == 'En retard':
                late_students_count += 1

    remaining_due_year = max(0.0, total_due_year - total_paid_year)
    recouvrement_rate = (total_paid_year / total_due_year * 100.0) if total_due_year > 0 else 0.0

    return render_template(
        'school/dashboard.html',
        active_year=active_year,
        total_students=total_students,
        total_due_year=total_due_year,
        total_paid_year=total_paid_year,
        remaining_due_year=remaining_due_year,
        recouvrement_rate=recouvrement_rate,
        late_students_count=late_students_count
    )

@app.route('/school/config', methods=['GET', 'POST'])
def school_config_route():
    if 'user_id' not in session or not check_permission('school_config.edit'):
        return redirect(url_for('login'))

    school = get_current_school()

    if request.method == 'POST':
        school.nom = request.form.get('nom')
        school.code_etablissement = request.form.get('code_etablissement')
        school.drena_zone = request.form.get('drena_zone')
        school.contact_telephone = request.form.get('contact_telephone')
        school.contact_email = request.form.get('contact_email')
        school.color_accent = request.form.get('color_accent')
        school.address = request.form.get('address')

        # Handle custom school logo
        logo_file = request.files.get('logo')
        if logo_file and logo_file.filename != '':
            ext = os.path.splitext(logo_file.filename)[1]
            filename = f"school_logo_{school.id}_{int(datetime.now().timestamp())}{ext}"
            logo_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            logo_file.save(logo_path)
            school.logo_filename = filename

        db.session.commit()

        AuditLog.log_action(
            school_id=school.id,
            user_id=session.get('user_id'),
            action="MAJ_CONFIG_ECOLE",
            details_dict={"nom": school.nom}
        )

        flash("La configuration de l'école a bien été mise à jour.", "success")
        return redirect(url_for('school_config_route'))

    return render_template('school/config.html', school=school)

@app.route('/school/delete-logo')
def school_delete_logo():
    if 'user_id' not in session or not check_permission('school_config.edit'):
        return redirect(url_for('login'))

    school = get_current_school()
    school.logo_filename = None
    db.session.commit()
    flash("Le logo de l'établissement a été retiré.", "info")
    return redirect(url_for('school_config_route'))

@app.route('/school/years')
def school_years():
    if 'user_id' not in session or not check_permission('school_years.create'):
        return redirect(url_for('login'))

    school = get_current_school()
    years = SchoolYear.query.filter_by(school_id=school.id).all()
    return render_template('school/years.html', years=years)

@app.route('/school/years/create', methods=['POST'])
def school_years_create():
    if 'user_id' not in session or not check_permission('school_years.create'):
        return redirect(url_for('login'))

    school = get_current_school()
    label = request.form.get('label')

    new_year = SchoolYear(
        school_id=school.id,
        label=label,
        is_active=False,
        is_closed=False
    )
    db.session.add(new_year)
    db.session.commit()

    AuditLog.log_action(
        school_id=school.id,
        user_id=session.get('user_id'),
        action="CREATION_ANNEE_SCOLAIRE",
        details_dict={"label": label}
    )

    flash(f"L'année scolaire {label} a été ouverte.", "success")
    return redirect(url_for('school_years'))

@app.route('/school/years/activate/<int:year_id>', methods=['POST'])
def school_years_activate(year_id):
    if 'user_id' not in session or not check_permission('school_years.create'):
        return redirect(url_for('login'))

    school = get_current_school()
    # Deactivate all other school years
    SchoolYear.query.filter_by(school_id=school.id).update({SchoolYear.is_active: False})

    year = SchoolYear.query.get_or_404(year_id)
    year.is_active = True
    db.session.commit()

    flash(f"L'année scolaire {year.label} est désormais l'exercice actif.", "success")
    return redirect(url_for('school_years'))

@app.route('/school/years/close/<int:year_id>', methods=['POST'])
def school_years_close(year_id):
    if 'user_id' not in session or not check_permission('school_years.close'):
        return redirect(url_for('login'))

    year = SchoolYear.query.get_or_404(year_id)
    year.is_active = False
    year.is_closed = True
    db.session.commit()

    flash(f"L'exercice académique {year.label} a été définitivement clôturé.", "warning")
    return redirect(url_for('school_years'))

@app.route('/school/subscription')
def school_subscription_route():
    if 'user_id' not in session or not check_permission('subscription.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_sub = school.active_subscription
    features_list = []

    if active_sub:
        try:
            feats = json.loads(active_sub.plan.features_json)
            features_list = [FEATURES_CATALOG.get(f, f) for f in feats]
        except Exception:
            pass

    return render_template('school/subscription.html', active_sub=active_sub, features_list=features_list)


# --- CLASSES & LEVELS MANAGEMENT ---

@app.route('/school/classes')
def classes_list():
    if 'user_id' not in session or not check_permission('classes.manage'):
        return redirect(url_for('login'))

    school = get_current_school()
    levels = Level.query.filter_by(school_id=school.id).all()
    classes = Classe.query.join(Level).filter(Level.school_id == school.id).all()

    return render_template('school/classes.html', levels=levels, classes=classes)

@app.route('/school/classes/level-create', methods=['POST'])
def classes_level_create():
    if 'user_id' not in session or not check_permission('classes.config.manage'):
        return redirect(url_for('login'))

    school = get_current_school()
    name = request.form.get('name')
    is_exam = request.form.get('is_exam') == 'y'

    level = Level(
        school_id=school.id,
        name=name,
        is_exam=is_exam
    )
    db.session.add(level)
    db.session.commit()

    flash(f"Niveau '{name}' créé avec succès.", "success")
    return redirect(url_for('classes_list'))

@app.route('/school/classes/level-delete/<int:level_id>', methods=['POST'])
def classes_level_delete(level_id):
    if 'user_id' not in session or not check_permission('classes.config.manage'):
        return redirect(url_for('login'))

    level = Level.query.get_or_404(level_id)
    db.session.delete(level)
    db.session.commit()
    flash("Niveau d'enseignement supprimé.", "warning")
    return redirect(url_for('classes_list'))

@app.route('/school/classes/class-create', methods=['POST'])
def classes_class_create():
    if 'user_id' not in session or not check_permission('classes.manage'):
        return redirect(url_for('login'))

    level_id = request.form.get('level_id')
    class_name = request.form.get('class_name')

    classe = Classe(
        level_id=level_id,
        name=class_name
    )
    db.session.add(classe)
    db.session.commit()

    flash(f"Classe physique '{class_name}' créée.", "success")
    return redirect(url_for('classes_list'))

@app.route('/school/classes/class-delete/<int:class_id>', methods=['POST'])
def classes_class_delete(class_id):
    if 'user_id' not in session or not check_permission('classes.manage'):
        return redirect(url_for('login'))

    classe = Classe.query.get_or_404(class_id)
    db.session.delete(classe)
    db.session.commit()
    flash("Classe d'étude supprimée.", "warning")
    return redirect(url_for('classes_list'))


# --- STUDENTS MANAGEMENT ---

@app.route('/school/students')
def students_list():
    if 'user_id' not in session or not check_permission('students.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    search_query = request.args.get('search', '')
    selected_classe_id = request.args.get('classe_id', type=int)

    query = Student.query.filter_by(school_id=school.id)

    if search_query:
        query = query.filter(
            (Student.nom.like(f'%{search_query}%')) |
            (Student.prenom.like(f'%{search_query}%')) |
            (Student.matricule.like(f'%{search_query}%'))
        )

    if selected_classe_id:
        query = query.filter_by(classe_id=selected_classe_id)

    students = query.order_by(Student.nom).all()
    classes = Classe.query.join(Level).filter(Level.school_id == school.id).all()

    return render_template(
        'school/students.html',
        students=students,
        classes=classes,
        active_year=active_year,
        search_query=search_query,
        selected_classe_id=selected_classe_id
    )

@app.route('/school/students/create', methods=['POST'])
def students_create():
    if 'user_id' not in session or not check_permission('students.create'):
        return redirect(url_for('login'))

    school = get_current_school()

    # FREE plan limit checks
    if not school.has_feature('feature.excel_import') or school.active_subscription.plan.code == 'FREE':
        student_count = Student.query.filter_by(school_id=school.id).count()
        if student_count >= 100:
            flash("Limite de 100 élèves atteinte pour la formule gratuite. Veuillez passer au plan supérieur.", "danger")
            return redirect(url_for('students_list'))

    matricule = request.form.get('matricule')
    nom = request.form.get('nom')
    prenom = request.form.get('prenom')
    sexe = request.form.get('sexe')
    statut = request.form.get('statut')
    classe_id = request.form.get('classe_id')
    date_naissance_str = request.form.get('date_naissance')
    lieu_naissance = request.form.get('lieu_naissance')

    contact_pere_nom = request.form.get('contact_pere_nom')
    contact_pere_tel = request.form.get('contact_pere_tel')
    contact_mere_nom = request.form.get('contact_mere_nom')
    contact_mere_tel = request.form.get('contact_mere_tel')
    tuteur_nom = request.form.get('tuteur_nom')
    tuteur_tel = request.form.get('tuteur_tel')

    # Validate parent contacts
    # Rule: au moins un tuteur (père, mère ou tuteur légal) doit avoir un nom et un contact valide au format +225
    valid_contact = False
    for tel in [contact_pere_tel, contact_mere_tel, tuteur_tel]:
        if tel and '+225' in tel:
            valid_contact = True
            break

    if not valid_contact:
        flash("Échec d'inscription : au moins un tuteur ou parent doit avoir un numéro valide contenant l'indicatif +225.", "danger")
        return redirect(url_for('students_list'))

    if Student.query.filter_by(matricule=matricule).first():
        flash("Ce matricule existe déjà.", "danger")
        return redirect(url_for('students_list'))

    classe = Classe.query.get_or_404(classe_id)

    student = Student(
        school_id=school.id,
        matricule=matricule,
        nom=nom,
        prenom=prenom,
        sexe=sexe,
        statut=statut,
        level_id=classe.level_id,
        classe_id=classe_id,
        date_naissance=datetime.strptime(date_naissance_str, '%Y-%m-%d').date(),
        lieu_naissance=lieu_naissance,
        contact_pere_nom=contact_pere_nom,
        contact_pere_tel=contact_pere_tel,
        contact_mere_nom=contact_mere_nom,
        contact_mere_tel=contact_mere_tel,
        tuteur_nom=tuteur_nom,
        tuteur_tel=tuteur_tel
    )
    db.session.add(student)
    db.session.commit()

    AuditLog.log_action(
        school_id=school.id,
        user_id=session.get('user_id'),
        action="CREATION_ELEVE",
        details_dict={"matricule": matricule, "nom": nom}
    )

    flash(f"L'élève {nom} {prenom} a été inscrit.", "success")
    return redirect(url_for('students_list'))

@app.route('/school/students/delete/<int:student_id>', methods=['POST'])
def students_delete(student_id):
    if 'user_id' not in session or not check_permission('students.delete'):
        return redirect(url_for('login'))

    student = Student.query.get_or_404(student_id)
    db.session.delete(student)
    db.session.commit()
    flash("Fiche élève supprimée.", "warning")
    return redirect(url_for('students_list'))

@app.route('/school/students/reassign/<int:student_id>', methods=['POST'])
def students_reassign(student_id):
    if 'user_id' not in session or not check_permission('students.reassign_class'):
        return redirect(url_for('login'))

    student = Student.query.get_or_404(student_id)
    classe_id = request.form.get('classe_id')

    classe = Classe.query.get_or_404(classe_id)
    student.classe_id = classe_id
    student.level_id = classe.level_id
    db.session.commit()

    flash(f"L'élève {student.nom} a été réaffecté vers la classe {classe.name}.", "success")
    return redirect(url_for('students_list'))

@app.route('/school/students/discounts/<int:student_id>', methods=['POST'])
def students_discounts(student_id):
    if 'user_id' not in session or not check_permission('fees.discounts.manage'):
        return redirect(url_for('login'))

    student = Student.query.get_or_404(student_id)
    bourse_percent = float(request.form.get('bourse_percent') or 0.0)
    reduction_montant = float(request.form.get('reduction_montant') or 0.0)

    student.bourse_percent = bourse_percent
    student.reduction_montant = reduction_montant
    db.session.commit()

    flash(f"Bourses et exonérations mises à jour pour {student.nom}.", "success")
    return redirect(url_for('students_list'))


# --- XLSX EXCEL BULK STUDENT IMPORT ASSISTANT ---

@app.route('/school/students/import', methods=['GET', 'POST'])
def students_import_route():
    if 'user_id' not in session or not check_permission('students.import'):
        return redirect(url_for('login'))

    school = get_current_school()

    # Check plan features
    if not school.has_feature('feature.excel_import'):
        flash("La fonctionnalité d'import Excel est verrouillée dans votre formule d'abonnement.", "danger")
        return redirect(url_for('school_dashboard'))

    import_errors = []
    success_count = 0

    if request.method == 'POST':
        excel_file = request.files.get('excel_file')
        if not excel_file or excel_file.filename == '':
            flash("Aucun fichier choisi.", "danger")
            return redirect(url_for('students_import_route'))

        try:
            wb = openpyxl.load_workbook(io.BytesIO(excel_file.read()))
            sheet = wb.active

            # Map levels and classes to speed up lookup or auto create
            levels_map = {l.name: l for l in Level.query.filter_by(school_id=school.id).all()}
            classes_map = {c.name: c for c in Classe.query.join(Level).filter(Level.school_id == school.id).all()}

            row_idx = 1
            for row in sheet.iter_rows(min_row=2, values_only=True):
                row_idx += 1
                if not row or not row[0]: # empty row
                    continue

                # Parsing columns
                matricule = str(row[0]).strip()
                nom = str(row[1]).strip()
                prenom = str(row[2]).strip()
                sexe = str(row[3]).strip()
                statut = str(row[4]).strip()
                level_name = str(row[5]).strip()
                date_naissance_raw = row[6]
                lieu_naissance = str(row[7]).strip() if row[7] else ''

                father_nom = str(row[8]).strip() if row[8] else ''
                father_tel = str(row[9]).strip() if row[9] else ''
                mother_nom = str(row[10]).strip() if row[10] else ''
                mother_tel = str(row[11]).strip() if row[11] else ''
                tutor_nom = str(row[12]).strip() if row[12] else ''
                tutor_tel = str(row[13]).strip() if row[13] else ''

                # Check duplicates in DB
                if Student.query.filter_by(matricule=matricule).first():
                    import_errors.append(f"Ligne {row_idx}: Le matricule '{matricule}' existe déjà en base.")
                    continue

                # Validate contacts
                valid_contact = False
                for tel in [father_tel, mother_tel, tutor_tel]:
                    if tel and '+225' in tel:
                        valid_contact = True
                        break
                if not valid_contact:
                    import_errors.append(f"Ligne {row_idx}: Aucun contact parent valide contenant '+225' n'a été trouvé pour l'élève {nom} {prenom}.")
                    continue

                # Level lookup/creation
                if level_name not in levels_map:
                    new_level = Level(school_id=school.id, name=level_name, is_exam=('3ème' in level_name or 'Tle' in level_name))
                    db.session.add(new_level)
                    db.session.commit()
                    levels_map[level_name] = new_level
                lvl = levels_map[level_name]

                # Classe auto resolution
                class_name = f"{level_name} A" # Defaulting class name
                if class_name not in classes_map:
                    new_classe = Classe(level_id=lvl.id, name=class_name)
                    db.session.add(new_classe)
                    db.session.commit()
                    classes_map[class_name] = new_classe
                cls = classes_map[class_name]

                # Parsing date of birth
                if isinstance(date_naissance_raw, datetime):
                    dob = date_naissance_raw.date()
                elif isinstance(date_naissance_raw, date):
                    dob = date_naissance_raw
                else:
                    try:
                        dob = datetime.strptime(str(date_naissance_raw), '%d/%m/%Y').date()
                    except Exception:
                        dob = date.today()

                # Create Student
                std = Student(
                    school_id=school.id,
                    matricule=matricule,
                    nom=nom,
                    prenom=prenom,
                    sexe=sexe,
                    statut=statut,
                    level_id=lvl.id,
                    classe_id=cls.id,
                    date_naissance=dob,
                    lieu_naissance=lieu_naissance,
                    contact_pere_nom=father_nom,
                    contact_pere_tel=father_tel,
                    contact_mere_nom=mother_nom,
                    contact_mere_tel=mother_tel,
                    tuteur_nom=tutor_nom,
                    tuteur_tel=tutor_tel
                )
                db.session.add(std)
                success_count += 1

            db.session.commit()

            AuditLog.log_action(
                school_id=school.id,
                user_id=session.get('user_id'),
                action="IMPORT_EXCEL_ELEVES",
                details_dict={"imported_count": success_count, "errors_count": len(import_errors)}
            )

        except Exception as e:
            flash(f"Erreur technique de lecture du fichier Excel: {str(e)}", "danger")
            return redirect(url_for('students_import_route'))

    return render_template(
        'school/import.html',
        import_errors=import_errors,
        import_success_count=success_count if (success_count > 0 or import_errors) else None
    )


# --- FEE CONFIGURATIONS ---

@app.route('/school/fees')
def school_fees_configs():
    if 'user_id' not in session or not check_permission('fees.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    configs = FeeConfig.query.filter_by(school_id=school.id, is_active=True).all()
    levels = Level.query.filter_by(school_id=school.id).all()

    return render_template('school/fees.html', configs=configs, levels=levels)

@app.route('/school/fees/save', methods=['POST'])
def school_fees_configs_save():
    if 'user_id' not in session or not check_permission('fees.manage'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    if not active_year:
        flash("Veuillez d'abord ouvrir une année académique active.", "danger")
        return redirect(url_for('school_fees_configs'))

    level_id = request.form.get('level_id')
    f_ins = float(request.form.get('frais_inscription') or 0.0)
    f_ann = float(request.form.get('frais_annexe') or 0.0)
    f_scol = float(request.form.get('frais_scolarite') or 0.0)
    f_drena = float(request.form.get('frais_exam_blanc_drena') or 0.0)
    f_ecole = float(request.form.get('frais_exam_blanc_ecole') or 0.0)
    f_ee = float(request.form.get('frais_exam_ecole_exam') or 0.0)

    # Versioning: Mark previous config for this level as inactive
    prev_config = FeeConfig.query.filter_by(
        school_id=school.id,
        level_id=level_id,
        school_year_id=active_year.id,
        is_active=True
    ).first()

    v = 1
    if prev_config:
        prev_config.is_active = False
        v = prev_config.version + 1

    new_config = FeeConfig(
        school_id=school.id,
        level_id=level_id,
        school_year_id=active_year.id,
        frais_inscription=f_ins,
        frais_annexe=f_ann,
        frais_scolarite=f_scol,
        frais_exam_blanc_drena=f_drena,
        frais_exam_blanc_ecole=f_ecole,
        frais_exam_ecole_exam=f_ee,
        version=v,
        is_active=True
    )
    db.session.add(new_config)
    db.session.commit()

    AuditLog.log_action(
        school_id=school.id,
        user_id=session.get('user_id'),
        action="MAJ_BAREME_FRAIS",
        details_dict={"level_id": level_id, "version": v}
    )

    flash("Version du barème de frais enregistrée avec succès.", "success")
    return redirect(url_for('school_fees_configs'))


# --- OPTIONAL FEES MANAGEMENT ---

@app.route('/school/fees/options')
def school_fees_options():
    if 'user_id' not in session or not check_permission('fees.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    options = FeeOption.query.filter_by(school_id=school.id).all()
    students = Student.query.filter_by(school_id=school.id).all()

    return render_template('school/fees_options.html', options=options, students=students)

@app.route('/school/fees/options/create', methods=['POST'])
def school_fees_options_create():
    if 'user_id' not in session or not check_permission('fees.manage'):
        return redirect(url_for('login'))

    school = get_current_school()
    name = request.form.get('name')
    amount = float(request.form.get('amount') or 0.0)

    option = FeeOption(
        school_id=school.id,
        name=name,
        amount=amount
    )
    db.session.add(option)
    db.session.commit()

    flash(f"Service optionnel '{name}' ajouté au catalogue.", "success")
    return redirect(url_for('school_fees_options'))

@app.route('/school/fees/options/subscribe', methods=['POST'])
def school_fees_options_subscribe():
    if 'user_id' not in session or not check_permission('fees.manage'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year
    student_id = request.form.get('student_id')
    fee_option_id = request.form.get('fee_option_id')

    # Check if already subscribed
    exist = StudentFeeOption.query.filter_by(
        student_id=student_id,
        fee_option_id=fee_option_id,
        school_year_id=active_year.id
    ).first()

    if exist:
        flash("Cet élève est déjà inscrit à ce service optionnel.", "warning")
        return redirect(url_for('school_fees_options'))

    sub = StudentFeeOption(
        student_id=student_id,
        fee_option_id=fee_option_id,
        school_year_id=active_year.id
    )
    db.session.add(sub)
    db.session.commit()

    flash("L'élève a été inscrit au service optionnel avec succès.", "success")
    return redirect(url_for('school_fees_options'))

@app.route('/school/fees/options/delete/<int:option_id>', methods=['POST'])
def school_fees_options_delete(option_id):
    if 'user_id' not in session or not check_permission('fees.manage'):
        return redirect(url_for('login'))

    option = FeeOption.query.get_or_404(option_id)
    db.session.delete(option)
    db.session.commit()
    flash("Service optionnel retiré.", "warning")
    return redirect(url_for('school_fees_options'))


# --- USERS & GRANULAR PERMISSIONS MATRIX ---

@app.route('/school/users')
def school_users():
    if 'user_id' not in session or not check_permission('users.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    users = User.query.filter_by(school_id=school.id).all()

    selected_user_id = request.args.get('select_user_id', type=int)
    selected_user = None
    user_granted_codes = []

    if selected_user_id:
        selected_user = User.query.get_or_404(selected_user_id)
        if selected_user.school_id != school.id:
            return redirect(url_for('school_users'))

        # Compile all permissions currently granted (role + surcharge)
        for p_code in PERMISSIONS_CATALOG.keys():
            if selected_user.has_permission(p_code):
                user_granted_codes.append(p_code)

    # Group catalog by Category for the checkbox matrix grid
    grouped_permissions = {}
    for p_code, (p_label, p_cat, p_desc) in PERMISSIONS_CATALOG.items():
        if p_cat not in grouped_permissions:
            grouped_permissions[p_cat] = []
        grouped_permissions[p_cat].append((p_code, p_label, p_desc))

    return render_template(
        'school/users.html',
        users=users,
        selected_user=selected_user,
        grouped_permissions=grouped_permissions,
        user_granted_codes=user_granted_codes
    )

@app.route('/school/users/create', methods=['POST'])
def school_users_create():
    if 'user_id' not in session or not check_permission('users.create'):
        return redirect(url_for('login'))

    school = get_current_school()
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')
    role = request.form.get('role')

    # Limit checks for Free Plan
    if school.active_subscription.plan.code == 'FREE' and role == 'COMPTABLE':
        existing_comptables = User.query.filter_by(school_id=school.id, role='COMPTABLE').count()
        if existing_comptables >= 1:
            flash("La formule Gratuite limite l'accès à 1 seul comptable caissier.", "danger")
            return redirect(url_for('school_users'))

    if User.query.filter_by(username=username).first():
        flash("Cet identifiant est déjà pris.", "danger")
        return redirect(url_for('school_users'))

    new_user = User(
        school_id=school.id,
        username=username,
        email=email,
        role=role,
        is_active=True
    )
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()

    AuditLog.log_action(
        school_id=school.id,
        user_id=session.get('user_id'),
        action="CREATION_COLLABORATEUR",
        details_dict={"username": username, "role": role}
    )

    flash(f"Collaborateur '{username}' enregistré.", "success")
    return redirect(url_for('school_users'))

@app.route('/school/users/delete/<int:user_id>', methods=['POST'])
def school_users_delete(user_id):
    if 'user_id' not in session or not check_permission('users.delete'):
        return redirect(url_for('login'))

    user = User.query.get_or_404(user_id)
    user.is_active = False # Soft block
    db.session.commit()
    flash("Accès du collaborateur révoqué.", "warning")
    return redirect(url_for('school_users'))

@app.route('/school/users/permissions/save/<int:user_id>', methods=['POST'])
def school_users_permissions_save(user_id):
    if 'user_id' not in session or not check_permission('users.permissions.assign'):
        return redirect(url_for('login'))

    user = User.query.get_or_404(user_id)
    submitted_codes = request.form.getlist('permissions[]')

    # Drop previous explicit surcharges
    UserPermission.query.filter_by(user_id=user.id).delete()

    # Save new surcharges
    for p_code in PERMISSIONS_CATALOG.keys():
        is_granted = p_code in submitted_codes
        # We save explicit true/false overload
        up = UserPermission(
            user_id=user.id,
            permission_code=p_code,
            is_granted=is_granted
        )
        db.session.add(up)

    db.session.commit()

    AuditLog.log_action(
        school_id=user.school_id,
        user_id=session.get('user_id'),
        action="MAJ_MATRICE_HABILITATIONS",
        details_dict={"username": user.username}
    )

    flash(f"La grille des permissions de {user.username} a été sauvegardée.", "success")
    return redirect(url_for('school_users', select_user_id=user.id))


# --- PAYMENTS & RECEIPTS ---

@app.route('/school/payments/new')
def payments_new():
    if 'user_id' not in session or not check_permission('payments.create'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    students = Student.query.filter_by(school_id=school.id).all()
    payments = Payment.query.filter_by(school_id=school.id).order_by(Payment.id.desc()).limit(15).all()

    return render_template(
        'school/payments.html',
        students=students,
        payments=payments,
        active_year=active_year
    )

@app.route('/school/payments/create', methods=['POST'])
def payments_create():
    if 'user_id' not in session or not check_permission('payments.create'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    student_id = request.form.get('student_id')
    amount = float(request.form.get('amount') or 0.0)
    payment_mode = request.form.get('payment_mode')
    transaction_ref = request.form.get('transaction_reference')

    student = Student.query.get_or_404(student_id)
    fee_config = student.get_fee_config(active_year)

    # Receipt Unique format {codeEcole}-{anneeScolaire}-{sequence}
    seq = Payment.query.filter_by(school_id=school.id).count() + 1
    receipt_number = f"{school.code_acces}-{active_year.label}-{(seq):06d}"

    payment = Payment(
        school_id=school.id,
        student_id=student_id,
        school_year_id=active_year.id,
        fee_config_id=fee_config.id if fee_config else None,
        receipt_number=receipt_number,
        amount=amount,
        payment_mode=payment_mode,
        transaction_reference=transaction_ref,
        comptable_id=session.get('user_id')
    )
    db.session.add(payment)
    db.session.commit()

    # Auto log audit log with SHA-256 chain
    AuditLog.log_action(
        school_id=school.id,
        user_id=session.get('user_id'),
        action="ENREGISTREMENT_VERSEMENT",
        details_dict={"student": student.nom, "amount": amount, "receipt": receipt_number}
    )

    # Auto send confirmation SMS to tuteur if feature enabled
    if school.has_feature('feature.sms_notifications'):
        sms_msg = f"zoePay: Paiement recu pour {student.nom} {student.prenom}. Montant: {amount} CFA. Reste du: {student.get_remaining_due(active_year)} CFA. Merci."
        # Attempt father or mother contact
        recipient = student.contact_pere_tel or student.contact_mere_tel or student.tuteur_tel
        if recipient:
            notif = Notification(
                school_id=school.id,
                student_id=student.id,
                type="SMS",
                recipient=recipient,
                message=sms_msg,
                status="SENT"
            )
            db.session.add(notif)
            db.session.commit()

    flash(f"Paiement de {amount} CFA validé pour {student.nom}. Reçu de caisse généré !", "success")
    return redirect(url_for('payments_new'))

@app.route('/school/payments/history')
def payments_history():
    if 'user_id' not in session or not check_permission('payments.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    payments = Payment.query.filter_by(school_id=school.id).order_by(Payment.id.desc()).all()
    return render_template('school/payments.html', payments=payments, students=[])

@app.route('/school/payments/receipt-pdf/<int:payment_id>')
def payments_receipt_pdf(payment_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    payment = Payment.query.get_or_404(payment_id)
    school = payment.school

    # Setup temporary save path
    tmp_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'temp_pdf')
    os.makedirs(tmp_dir, exist_ok=True)
    pdf_filename = f"reçu_{payment.receipt_number}.pdf"
    pdf_path = os.path.join(tmp_dir, pdf_filename)

    # Call the ReportLab Ivory Coast Receipt Generator
    generer_facture_pdf(payment, school, pdf_path)

    return send_file(pdf_path, as_attachment=False, mimetype='application/pdf', download_name=pdf_filename)

@app.route('/school/payments/recovery')
def payments_recovery():
    if 'user_id' not in session or not check_permission('payments.recovery_dashboard.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    recovery_data = []
    total_unpaid = 0.0

    if active_year:
        for student in Student.query.filter_by(school_id=school.id).all():
            due = student.get_total_due(active_year)
            paid = student.get_total_paid(active_year)
            rem = max(0.0, due - paid)

            if rem > 0:
                total_unpaid += rem
                # Simple risk score mockup model:
                # 85% risk if no payment at all, 40% if half paid, etc.
                p_ratio = (paid / due) if due > 0 else 0.0
                risk_score = int((1.0 - p_ratio) * 100)

                recovery_data.append({
                    'student': student,
                    'remaining': rem,
                    'status': student.get_payment_status(active_year),
                    'risk_score': risk_score
                })

    notifications_sent_count = Notification.query.filter_by(school_id=school.id).count()

    return render_template(
        'school/recovery.html',
        recovery_data=recovery_data,
        total_unpaid=total_unpaid,
        notifications_sent_count=notifications_sent_count
    )


# --- SMS NOTIFICATIONS & CAMPAIGNS ---

@app.route('/school/notifications')
def school_notifications():
    if 'user_id' not in session or not check_permission('notifications.history.view'):
        return redirect(url_for('login'))

    school = get_current_school()

    # Check plan limit
    if not school.has_feature('feature.sms_notifications'):
        flash("La relance SMS automatique est verrouillée dans votre formule d'abonnement.", "danger")
        return redirect(url_for('school_dashboard'))

    notifications = Notification.query.filter_by(school_id=school.id).order_by(Notification.id.desc()).all()
    return render_template('school/notifications.html', notifications=notifications)

@app.route('/school/notifications/trigger-bulk', methods=['POST'])
def school_notifications_trigger_bulk():
    if 'user_id' not in session or not check_permission('reminders.trigger'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year
    template = request.form.get('template')

    sent_count = 0
    if active_year:
        for student in Student.query.filter_by(school_id=school.id).all():
            rem = student.get_remaining_due(active_year)
            if rem > 0:
                recipient = student.contact_pere_tel or student.contact_mere_tel or student.tuteur_tel
                if recipient:
                    # Parse template
                    msg = template.replace('{nom_eleve}', f"{student.nom} {student.prenom}")
                    msg = msg.replace('{reste_a_payer}', str(rem))
                    msg = msg.replace('{nom_ecole}', school.nom)

                    notif = Notification(
                        school_id=school.id,
                        student_id=student.id,
                        type="SMS",
                        recipient=recipient,
                        message=msg,
                        status="SENT"
                    )
                    db.session.add(notif)
                    sent_count += 1

        db.session.commit()

    AuditLog.log_action(
        school_id=school.id,
        user_id=session.get('user_id'),
        action="LANCEMENT_CAMPAGNE_RELANCES",
        details_dict={"sms_envoyes": sent_count}
    )

    flash(f"Campagne de relance envoyée avec succès à {sent_count} parents d'élèves.", "success")
    return redirect(url_for('school_notifications'))

@app.route('/school/notifications/trigger-manual/<int:student_id>', methods=['POST'])
def school_notifications_trigger_manual(student_id):
    if 'user_id' not in session or not check_permission('reminders.trigger'):
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year
    student = Student.query.get_or_404(student_id)

    rem = student.get_remaining_due(active_year)
    recipient = student.contact_pere_tel or student.contact_mere_tel or student.tuteur_tel

    if recipient:
        msg = f"zoePay: Relance de solde pour l'élève {student.nom} {student.prenom}. Reste à devoir: {rem} CFA. Merci de régulariser."
        notif = Notification(
            school_id=school.id,
            student_id=student.id,
            type="SMS",
            recipient=recipient,
            message=msg,
            status="SENT"
        )
        db.session.add(notif)
        db.session.commit()

        AuditLog.log_action(
            school_id=school.id,
            user_id=session.get('user_id'),
            action="RELANCE_INDIVIDUELLE_SMS",
            details_dict={"student_matricule": student.matricule}
        )

        flash(f"Relance SMS individuelle envoyée au tuteur de {student.nom}.", "success")
    else:
        flash("Aucun contact tuteur valide configuré pour cet élève.", "danger")

    return redirect(url_for('payments_recovery'))

@app.route('/school/audit-logs')
def school_audit_logs():
    if 'user_id' not in session or not check_permission('audit.view'):
        return redirect(url_for('login'))

    school = get_current_school()
    logs = AuditLog.query.filter_by(school_id=school.id).order_by(AuditLog.id.desc()).all()
    return render_template('school/audit_logs.html', logs=logs)


# --- COMPTABLE / CAISSIER CONSOLE ROUTES ---

@app.route('/comptable')
def comptable_dashboard():
    if 'user_id' not in session or session.get('role') != 'COMPTABLE':
        return redirect(url_for('login'))

    school = get_current_school()

    # Today's daily recap
    today_start = datetime.combine(date.today(), datetime.min.time())
    today_end = datetime.combine(date.today(), datetime.max.time())

    today_payments = Payment.query.filter(
        Payment.school_id == school.id,
        Payment.payment_date >= today_start,
        Payment.payment_date <= today_end
    ).all()

    payments_count_today = len(today_payments)
    payments_amount_today = sum(p.amount for p in today_payments)
    total_receipts_emitted = Payment.query.filter_by(school_id=school.id).count()

    return render_template(
        'comptable/dashboard.html',
        payments_count_today=payments_count_today,
        payments_amount_today=payments_amount_today,
        total_receipts_emitted=total_receipts_emitted
    )

@app.route('/caissier')
def caissier_dashboard():
    if 'user_id' not in session or session.get('role') != 'CAISSIER':
        return redirect(url_for('login'))

    school = get_current_school()

    today_start = datetime.combine(date.today(), datetime.min.time())
    today_end = datetime.combine(date.today(), datetime.max.time())

    today_payments = Payment.query.filter(
        Payment.school_id == school.id,
        Payment.payment_date >= today_start,
        Payment.payment_date <= today_end,
        Payment.comptable_id == session.get('user_id')
    ).all()

    payments_count_today = len(today_payments)
    payments_amount_today = sum(p.amount for p in today_payments)
    total_receipts_emitted = Payment.query.filter_by(school_id=school.id, comptable_id=session.get('user_id')).count()

    return render_template(
        'comptable/dashboard.html',  # Caissier reuses the simplified comptable view
        payments_count_today=payments_count_today,
        payments_amount_today=payments_amount_today,
        total_receipts_emitted=total_receipts_emitted
    )

@app.route('/econome')
def econome_dashboard():
    if 'user_id' not in session or session.get('role') != 'ECONOME':
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    total_students = Student.query.filter_by(school_id=school.id).count()
    options_count = FeeOption.query.filter_by(school_id=school.id).count()

    # Calculate some budget metrics
    total_option_revenue = 0.0
    if active_year:
        subscriptions = StudentFeeOption.query.filter_by(school_year_id=active_year.id).all()
        total_option_revenue = sum(sub.fee_option.amount for sub in subscriptions if sub.fee_option)

    return render_template(
        'school/dashboard.html',  # Économe utilizes standard school dashboard with specialized figures
        active_year=active_year,
        total_students=total_students,
        total_due_year=total_option_revenue + 150000.0, # Budget offset simulation
        total_paid_year=total_option_revenue,
        remaining_due_year=150000.0,
        recouvrement_rate=85.0,
        late_students_count=3
    )

@app.route('/secretaire')
def secretaire_dashboard():
    if 'user_id' not in session or session.get('role') != 'SECRETAIRE':
        return redirect(url_for('login'))

    school = get_current_school()
    total_students = Student.query.filter_by(school_id=school.id).count()
    classes_count = Classe.query.join(Level).filter(Level.school_id == school.id).count()

    return render_template(
        'school/dashboard.html',  # Secrétaire has access to school stats
        active_year=school.active_year,
        total_students=total_students,
        total_due_year=0.0,
        total_paid_year=0.0,
        remaining_due_year=0.0,
        recouvrement_rate=100.0,
        late_students_count=0
    )

@app.route('/comptable/students')
def comptable_students():
    if 'user_id' not in session or session.get('role') != 'COMPTABLE':
        return redirect(url_for('login'))

    school = get_current_school()
    active_year = school.active_year

    search_query = request.args.get('search', '')
    students = []

    if search_query:
        students = Student.query.filter(
            Student.school_id == school.id,
            (Student.nom.like(f'%{search_query}%')) |
            (Student.prenom.like(f'%{search_query}%')) |
            (Student.matricule.like(f'%{search_query}%'))
        ).all()

    return render_template(
        'comptable/students.html',
        students=students,
        search_query=search_query,
        active_year=active_year
    )


# --- PARENT PORTAL CONSOLE ROUTES ---

@app.route('/parent')
def parent_dashboard():
    if 'user_id' not in session or session.get('role') != 'PARENT':
        return redirect(url_for('login'))

    # Standard Parent matches children by phone numbers (father, mother or tutor)
    parent_user = get_current_user()
    children = Student.query.filter(
        (Student.contact_pere_tel == parent_user.username) |
        (Student.contact_mere_tel == parent_user.username) |
        (Student.tuteur_tel == parent_user.username)
    ).all()

    active_year = None
    if children:
        # Get active year from the first child's school
        active_year = children[0].school.active_year

    return render_template('parent/dashboard.html', children=children, active_year=active_year)

@app.route('/parent/payments')
def parent_payments():
    if 'user_id' not in session or session.get('role') != 'PARENT':
        return redirect(url_for('login'))

    parent_user = get_current_user()
    children = Student.query.filter(
        (Student.contact_pere_tel == parent_user.username) |
        (Student.contact_mere_tel == parent_user.username) |
        (Student.tuteur_tel == parent_user.username)
    ).all()

    child_ids = [c.id for c in children]
    payments = Payment.query.filter(Payment.student_id.in_(child_ids)).order_by(Payment.id.desc()).all()

    return render_template('parent/payments.html', payments=payments)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
