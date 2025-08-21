import sqlite3
from werkzeug.security import generate_password_hash

def init_database():
    conn = sqlite3.connect('clinica.db')
    c = conn.cursor()

    try:
        # Criar tabelas
        c.execute('''CREATE TABLE IF NOT EXISTS utilizadores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('paciente', 'medico', 'admin'))
        )''')

        c.execute('''CREATE TABLE IF NOT EXISTS disponibilidade (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medico_id INTEGER,
            dia_semana INTEGER,
            hora_inicio TEXT,
            hora_fim TEXT,
            FOREIGN KEY (medico_id) REFERENCES utilizadores(id)
        )''')

        c.execute('''CREATE TABLE IF NOT EXISTS consultas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medico_id INTEGER,
            paciente_id INTEGER,
            data TEXT,
            hora_inicio TEXT,
            hora_fim TEXT,
            FOREIGN KEY (medico_id) REFERENCES utilizadores(id),
            FOREIGN KEY (paciente_id) REFERENCES utilizadores(id)
        )''')

        # Criar tabela de notas médicas
        c.execute('''CREATE TABLE IF NOT EXISTS notas_medicas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medico_id INTEGER NOT NULL,
            paciente_id INTEGER NOT NULL,
            conteudo TEXT NOT NULL,
            data_criacao TEXT NOT NULL,
            FOREIGN KEY (medico_id) REFERENCES utilizadores(id),
            FOREIGN KEY (paciente_id) REFERENCES utilizadores(id)
        )''')

        # Inserir dados de teste
        senha_hash = generate_password_hash('senha123')

        # Médicos
        medicos = [
            (1, 'Dr. João', 'joao@clinica.com', senha_hash, 'medico'),
            (2, 'Dra. Maria', 'maria@clinica.com', senha_hash, 'medico'),
            (3, 'Dr. Pedro', 'pedro@clinica.com', senha_hash, 'medico')
        ]
        c.executemany("INSERT OR IGNORE INTO utilizadores (id, nome, email, senha, tipo) VALUES (?, ?, ?, ?, ?)", medicos)

        # Paciente
        c.execute("INSERT OR IGNORE INTO utilizadores (id, nome, email, senha, tipo) VALUES (?, ?, ?, ?, ?)",
                 (4, 'Maria', 'maria_paciente@clinica.com', senha_hash, 'paciente'))

        # Admin
        c.execute("INSERT OR IGNORE INTO utilizadores (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
                 ('Admin', 'admin@clinica.com', generate_password_hash('admin123'), 'admin'))

        # Disponibilidade dos médicos
        disponibilidades = [
            (1, 1, '09:00', '12:00'),  # Dr. João - segunda
            (1, 2, '09:00', '12:00'),    # Dr. João - terça
            (2, 3, '14:00', '17:00'),    # Dra. Maria - quarta
            (3, 5, '10:00', '13:00')     # Dr. Pedro - sexta
        ]
        c.executemany("INSERT OR IGNORE INTO disponibilidade (medico_id, dia_semana, hora_inicio, hora_fim) VALUES (?, ?, ?, ?)", disponibilidades)

        # Consultas de teste
        consultas = [
            (1, 4, '2025-01-15', '10:00', '10:30'),  # Dr. João para Maria
            (2, 4, '2025-01-16', '15:00', '15:30')   # Dra. Maria para Maria
        ]
        c.executemany("INSERT OR IGNORE INTO consultas (medico_id, paciente_id, data, hora_inicio, hora_fim) VALUES (?, ?, ?, ?, ?)", consultas)

        # Notas médicas de teste
        notas = [
            (1, 4, 'Paciente com sintomas de gripe. Receitado paracetamol.', '2025-01-15 10:35:00'),
            (2, 4, 'Paciente relatou dores nas costas. Recomendado fisioterapia.', '2025-01-16 15:35:00')
        ]
        c.executemany("INSERT OR IGNORE INTO notas_medicas (medico_id, paciente_id, conteudo, data_criacao) VALUES (?, ?, ?, ?)", notas)

        conn.commit()
        print("Base de dados inicializada com sucesso!")

    except sqlite3.Error as e:
        print(f"Erro ao inicializar a base de dados: {e}")
    finally:
        conn.close()

if __name__ == '__main__':
    init_database()