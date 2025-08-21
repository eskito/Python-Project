from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from geopy.geocoders import Nominatim
import folium

app = Flask(__name__)
app.secret_key = 'supersecretkey'  # Substitua por uma chave segura em produção
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Configuração de e-mail (exemplo com Gmail)
EMAIL_ADDRESS = 'seu_email@gmail.com'
EMAIL_PASSWORD = 'sua_senha'

# Classe de utilizador para Flask-Login
class User(UserMixin):
    def __init__(self, id, nome, email, tipo):
        self.id = id
        self.nome = nome
        self.email = email
        self.tipo = tipo

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect('clinica.db')
    c = conn.cursor()
    c.execute("SELECT id, nome, email, tipo FROM utilizadores WHERE id = ?", (user_id,))
    user_data = c.fetchone()
    conn.close()
    if user_data:
        return User(user_data[0], user_data[1], user_data[2], user_data[3])
    return None

# Conexão com a base de dados
def get_db_connection():
    conn = sqlite3.connect('clinica.db')
    conn.row_factory = sqlite3.Row
    return conn

# Função para enviar e-mail
def send_email(to_email, subject, body):
    msg = MIMEMultipart()
    msg['From'] = EMAIL_ADDRESS
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))
    
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.sendmail(EMAIL_ADDRESS, to_email, msg.as_string())
        server.quit()
        print("E-mail enviado com sucesso!")
    except Exception as e:
        print(f"Erro ao enviar e-mail: {e}")

# Página inicial
@app.route('/')
def index():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT id, nome FROM utilizadores WHERE tipo = 'medico' LIMIT 3")
    medicos = c.fetchall()
    conn.close()
    return render_template('index.html', medicos=medicos)

# Registo
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nome = request.form['nome']
        email = request.form['email']
        senha = generate_password_hash(request.form['senha'])
        tipo = request.form['tipo']
        
        conn = get_db_connection()
        c = conn.cursor()
        try:
            c.execute("INSERT INTO utilizadores (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
                      (nome, email, senha, tipo))
            conn.commit()
            flash('Registo concluído com sucesso! Faça login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('O email já está registado.', 'danger')
        finally:
            conn.close()
    return render_template('register.html')

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']
        
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM utilizadores WHERE email = ?", (email,))
        user_data = c.fetchone()
        conn.close()
        
        if user_data and check_password_hash(user_data['senha'], senha):
            user = User(user_data['id'], user_data['nome'], user_data['email'], user_data['tipo'])
            login_user(user)
            return redirect(url_for('index'))
        flash('Credenciais inválidas.', 'danger')
    return render_template('login.html')

# Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# Marcar consulta
@app.route('/marcar_consulta', methods=['GET', 'POST'])
@login_required
def marcar_consulta():
    if current_user.tipo != 'paciente':
        flash('Apenas pacientes podem marcar consultas.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT id, nome FROM utilizadores WHERE tipo = 'medico'")
    medicos = c.fetchall()
    
    if request.method == 'POST':
        medico_id = request.form['medico_id']
        data = request.form['data']
        hora_inicio = request.form['hora_inicio']
        
        # Calcular hora de fim (30 minutos após o início)
        hora_fim = (datetime.strptime(hora_inicio, "%H:%M") + timedelta(minutes=30)).strftime("%H:%M")
        
        # Verificar se o horário está disponível
        c.execute("SELECT * FROM consultas WHERE medico_id = ? AND data = ? AND hora_inicio = ?",
                  (medico_id, data, hora_inicio))
        if c.fetchone():
            flash('Horário indisponível.', 'danger')
        else:
            c.execute("INSERT INTO consultas (medico_id, paciente_id, data, hora_inicio, hora_fim) VALUES (?, ?, ?, ?, ?)",
                      (medico_id, current_user.id, data, hora_inicio, hora_fim))
            conn.commit()
            
            # Enviar e-mail de confirmação
            medico = c.execute("SELECT nome, email FROM utilizadores WHERE id = ?", (medico_id,)).fetchone()
            paciente = c.execute("SELECT nome, email FROM utilizadores WHERE id = ?", (current_user.id,)).fetchone()
            subject = "Confirmação de Consulta"
            body = f"Consulta marcada com {medico['nome']} em {data} às {hora_inicio}."
            send_email(paciente['email'], subject, body)
            send_email(medico['email'], subject, f"Nova consulta com {paciente['nome']} em {data} às {hora_inicio}.")
            
            flash('Consulta marcada com sucesso!', 'success')
            return redirect(url_for('index'))
    
    conn.close()
    return render_template('marcar_consulta.html', medicos=medicos)

# Gestão de horários (para médicos)
@app.route('/gerir_horarios', methods=['GET', 'POST'])
@login_required
def gerir_horarios():
    if current_user.tipo != 'medico':
        flash('Apenas médicos podem gerir horários.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    c = conn.cursor()
    
    if request.method == 'POST':
        dia_semana = request.form['dia_semana']
        hora_inicio = request.form['hora_inicio']
        hora_fim = request.form['hora_fim']
        
        c.execute("INSERT INTO disponibilidade (medico_id, dia_semana, hora_inicio, hora_fim) VALUES (?, ?, ?, ?)",
                  (current_user.id, dia_semana, hora_inicio, hora_fim))
        conn.commit()
        flash('Horário adicionado com sucesso!', 'success')
    
    # Listar horários do médico
    c.execute("SELECT * FROM disponibilidade WHERE medico_id = ?", (current_user.id,))
    horarios = c.fetchall()
    conn.close()
    return render_template('gerir_horarios.html', horarios=horarios)

# Visualizar consultas
@app.route('/ver_consultas')
@login_required
def ver_consultas():
    conn = get_db_connection()
    c = conn.cursor()
    
    if current_user.tipo == 'medico':
        c.execute("""
            SELECT c.id, c.data, c.hora_inicio, c.hora_fim, u.nome as paciente_nome 
            FROM consultas c
            JOIN utilizadores u ON c.paciente_id = u.id
            WHERE c.medico_id = ?
        """, (current_user.id,))
    elif current_user.tipo == 'paciente':
        c.execute("""
            SELECT c.id, c.data, c.hora_inicio, c.hora_fim, u.nome as medico_nome 
            FROM consultas c
            JOIN utilizadores u ON c.medico_id = u.id
            WHERE c.paciente_id = ?
        """, (current_user.id,))
    else:
        flash('Acesso não autorizado.', 'danger')
        return redirect(url_for('index'))
    
    consultas = c.fetchall()
    conn.close()
    return render_template('ver_consultas.html', consultas=consultas)

# Ver detalhes da consulta
@app.route('/consulta/<int:consulta_id>')
@login_required
def ver_consulta(consulta_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("""
        SELECT c.*, u_med.nome as medico_nome, u_pac.nome as paciente_nome
        FROM consultas c
        JOIN utilizadores u_med ON c.medico_id = u_med.id
        JOIN utilizadores u_pac ON c.paciente_id = u_pac.id
        WHERE c.id = ?
    """, (consulta_id,))
    consulta = c.fetchone()
    conn.close()
    if consulta:
        return render_template('detalhes_consulta.html', consulta=consulta)
    else:
        flash('Consulta não encontrada.', 'danger')
        return redirect(url_for('ver_consultas'))

# Cancelar consulta
@app.route('/cancelar_consulta/<int:consulta_id>', methods=['POST'])
@login_required
def cancelar_consulta(consulta_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM consultas WHERE id = ?", (consulta_id,))
    conn.commit()
    conn.close()
    flash('Consulta cancelada com sucesso.', 'success')
    return redirect(url_for('ver_consultas'))

# Mapa com geolocalização
@app.route('/mapa')
def mapa():
    # Exemplo de endereço
    endereco = "Praça da República, Porto, Portugal"
    geolocator = Nominatim(user_agent="clinica_digital")
    location = geolocator.geocode(endereco)
    
    if location:
        mapa = folium.Map(location=[location.latitude, location.longitude], zoom_start=15)
        folium.Marker([location.latitude, location.longitude], popup="Clínica").add_to(mapa)
        mapa_html = mapa._repr_html_()
    else:
        mapa_html = "<p>Endereço não encontrado.</p>"
    
    return render_template('mapa.html', mapa_html=mapa_html)

# Horários disponíveis (API)
@app.route('/get_available_slots')
@login_required
def get_available_slots():
    medico_id = request.args.get('medico_id')
    data = request.args.get('data')
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Obter dia da semana (0=domingo, 1=segunda, ..., 6=sábado)
    dia_semana = datetime.strptime(data, "%Y-%m-%d").weekday() + 1  # Ajuste para 1=segunda, ..., 7=domingo
    
    # Obter disponibilidade do médico para o dia da semana
    c.execute("SELECT hora_inicio, hora_fim FROM disponibilidade WHERE medico_id = ? AND dia_semana = ?",
              (medico_id, dia_semana))
    disponibilidade = c.fetchone()
    
    if not disponibilidade:
        conn.close()
        return jsonify([])
    
    # Gerar slots de 30 minutos
    inicio = datetime.strptime(disponibilidade['hora_inicio'], "%H:%M")
    fim = datetime.strptime(disponibilidade['hora_fim'], "%H:%M")
    slots = []
    while inicio < fim:
        slots.append(inicio.strftime("%H:%M"))
        inicio += timedelta(minutes=30)
    
    # Obter consultas já marcadas
    c.execute("SELECT hora_inicio FROM consultas WHERE medico_id = ? AND data = ?", (medico_id, data))
    consultas = [row['hora_inicio'] for row in c.fetchall()]
    
    # Filtrar slots disponíveis
    slots_disponiveis = [slot for slot in slots if slot not in consultas]
    conn.close()
    return jsonify(slots_disponiveis)

# Notas Médicas
@app.route('/notas_medicas')
@login_required
def notas_medicas():
    if current_user.tipo != 'medico':
        flash('Apenas médicos podem acessar notas médicas.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Obter pacientes do médico (que já tiveram consultas)
    c.execute("""
        SELECT DISTINCT u.id, u.nome 
        FROM utilizadores u
        JOIN consultas c ON u.id = c.paciente_id
        WHERE c.medico_id = ?
        ORDER BY u.nome
    """, (current_user.id,))
    pacientes = c.fetchall()
    
    # Obter paciente selecionado (se houver)
    paciente_id = request.args.get('paciente_id')
    notas = []
    
    if paciente_id:
        # Verificar se o paciente é realmente paciente deste médico
        c.execute("""
            SELECT 1 FROM consultas 
            WHERE medico_id = ? AND paciente_id = ?
            LIMIT 1
        """, (current_user.id, paciente_id))
        if c.fetchone():
            # Obter notas para este paciente
            c.execute("""
                SELECT id, paciente_id, data_criacao, conteudo 
                FROM notas_medicas 
                WHERE medico_id = ? AND paciente_id = ?
                ORDER BY data_criacao DESC
            """, (current_user.id, paciente_id))
            notas = c.fetchall()
    
    conn.close()
    return render_template('notas_medicas.html', pacientes=pacientes, notas=notas, paciente_id=paciente_id)

# Adicionar Nota Médica
@app.route('/adicionar_nota', methods=['POST'])
@login_required
def adicionar_nota():
    if current_user.tipo != 'medico':
        flash('Apenas médicos podem adicionar notas médicas.', 'danger')
        return redirect(url_for('index'))
    
    paciente_id = request.form['paciente_id']
    conteudo = request.form['conteudo']
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Verificar se o paciente é realmente paciente deste médico
    c.execute("""
        SELECT 1 FROM consultas 
        WHERE medico_id = ? AND paciente_id = ?
        LIMIT 1
    """, (current_user.id, paciente_id))
    
    if not c.fetchone():
        conn.close()
        flash('Paciente não encontrado ou não é seu paciente.', 'danger')
        return redirect(url_for('notas_medicas'))
    
    # Inserir nota
    c.execute("""
        INSERT INTO notas_medicas (medico_id, paciente_id, conteudo, data_criacao)
        VALUES (?, ?, ?, datetime('now'))
    """, (current_user.id, paciente_id, conteudo))
    
    conn.commit()
    conn.close()
    flash('Nota médica adicionada com sucesso!', 'success')
    return redirect(url_for('notas_medicas', paciente_id=paciente_id))

# Editar Nota Médica
@app.route('/editar_nota/<int:nota_id>', methods=['GET', 'POST'])
@login_required
def editar_nota(nota_id):
    if current_user.tipo != 'medico':
        flash('Apenas médicos podem editar notas médicas.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    c = conn.cursor()
    
    if request.method == 'POST':
        conteudo = request.form['conteudo']
        
        # Atualizar nota (apenas se pertencer ao médico)
        c.execute("""
            UPDATE notas_medicas 
            SET conteudo = ?
            WHERE id = ? AND medico_id = ?
        """, (conteudo, nota_id, current_user.id))
        
        conn.commit()
        conn.close()
        flash('Nota médica atualizada com sucesso!', 'success')
        return redirect(url_for('notas_medicas', paciente_id=request.form['paciente_id']))
    
    # Obter nota para edição
    c.execute("""
        SELECT id, paciente_id, conteudo 
        FROM notas_medicas 
        WHERE id = ? AND medico_id = ?
    """, (nota_id, current_user.id))
    
    nota = c.fetchone()
    conn.close()
    
    if not nota:
        flash('Nota médica não encontrada ou não tem permissão para editá-la.', 'danger')
        return redirect(url_for('notas_medicas'))
    
    return render_template('editar_nota.html', nota=nota)

# Apagar Nota Médica
@app.route('/apagar_nota/<int:nota_id>', methods=['POST'])
@login_required
def apagar_nota(nota_id):
    if current_user.tipo != 'medico':
        flash('Apenas médicos podem apagar notas médicas.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Obter paciente_id antes de apagar para redirecionar
    c.execute("""
        SELECT paciente_id FROM notas_medicas 
        WHERE id = ? AND medico_id = ?
    """, (nota_id, current_user.id))
    
    nota = c.fetchone()
    
    if nota:
        paciente_id = nota['paciente_id']
        # Apagar nota
        c.execute("""
            DELETE FROM notas_medicas 
            WHERE id = ? AND medico_id = ?
        """, (nota_id, current_user.id))
        
        conn.commit()
        flash('Nota médica apagada com sucesso!', 'success')
    else:
        flash('Nota médica não encontrada ou não tem permissão para apagá-la.', 'danger')
    
    conn.close()
    return redirect(url_for('notas_medicas', paciente_id=paciente_id if nota else None))

if __name__ == '__main__':
    app.run(debug=True)