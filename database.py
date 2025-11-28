import sqlite3
from datetime import datetime, timedelta
import hashlib
import secrets

def get_db_connection():
    """Создает соединение с базой данных"""
    conn = sqlite3.connect('shagomer.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Инициализирует базу данных"""
    conn = get_db_connection()
    c = conn.cursor()
    
    # Таблица пользователей
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Таблица шагов (теперь с user_id)
    c.execute('''
        CREATE TABLE IF NOT EXISTS steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            steps INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            UNIQUE(user_id, date)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ База данных инициализирована!")

def hash_password(password):
    """Хеширует пароль"""
    return hashlib.sha256(password.encode()).hexdigest()

def create_user(username, email, password):
    """Создает нового пользователя"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        password_hash = hash_password(password)
        c.execute('''
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        ''', (username, email, password_hash))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def verify_user(username, password):
    """Проверяет пользователя"""
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('SELECT id, password_hash FROM users WHERE username = ?', (username,))
    user = c.fetchone()
    conn.close()
    
    if user and user['password_hash'] == hash_password(password):
        return user['id']
    return None

def get_user_by_id(user_id):
    """Получает пользователя по ID"""
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('SELECT id, username, email, created_at FROM users WHERE id = ?', (user_id,))
    user = c.fetchone()
    conn.close()
    
    return dict(user) if user else None

def update_steps(user_id, steps_to_add):
    """Добавляет шаги к сегодняшней дате для конкретного пользователя"""
    today = datetime.now().strftime('%Y-%m-%d')
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # Проверяем, есть ли запись на сегодня
        c.execute('SELECT id, steps FROM steps WHERE user_id = ? AND date = ?', (user_id, today))
        result = c.fetchone()
        
        if result:
            # Обновляем существующую запись
            new_steps = result['steps'] + steps_to_add
            c.execute('''
                UPDATE steps 
                SET steps = ?, updated_at = CURRENT_TIMESTAMP 
                WHERE id = ?
            ''', (new_steps, result['id']))
        else:
            # Создаем новую запись
            c.execute('''
                INSERT INTO steps (user_id, date, steps) 
                VALUES (?, ?, ?)
            ''', (user_id, today, steps_to_add))
        
        conn.commit()
        return get_today_steps(user_id)
    except Exception as e:
        print(f"❌ Ошибка при обновлении шагов: {e}")
        conn.rollback()
        return 0
    finally:
        conn.close()

def get_today_steps(user_id):
    """Получает количество шагов за сегодня для пользователя"""
    today = datetime.now().strftime('%Y-%m-%d')
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute('SELECT steps FROM steps WHERE user_id = ? AND date = ?', (user_id, today))
        result = c.fetchone()
        return result['steps'] if result else 0
    except Exception as e:
        print(f"❌ Ошибка при получении шагов: {e}")
        return 0
    finally:
        conn.close()

def reset_steps(user_id):
    """Сбрасывает шаги на сегодня для пользователя"""
    today = datetime.now().strftime('%Y-%m-%d')
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute('DELETE FROM steps WHERE user_id = ? AND date = ?', (user_id, today))
        conn.commit()
        return 0
    except Exception as e:
        print(f"❌ Ошибка при сбросе шагов: {e}")
        conn.rollback()
        return get_today_steps(user_id)
    finally:
        conn.close()

def get_weekly_stats(user_id):
    """Получает статистику за последние 7 дней"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute('''
            SELECT date, steps FROM steps 
            WHERE user_id = ? AND date >= date('now', '-7 days') 
            ORDER BY date DESC
        ''', (user_id,))
        results = c.fetchall()
        
        stats = [{'date': row['date'], 'steps': row['steps']} for row in results]
        return stats
    except Exception as e:
        print(f"❌ Ошибка при получении статистики: {e}")
        return []
    finally:
        conn.close()

def get_week_average(user_id, week_offset=0):
    """Среднее за неделю (0 - текущая неделя, 1 - предыдущая и т.д.)"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        start_date = (datetime.now() - timedelta(weeks=week_offset)).strftime('%Y-%m-%d')
        c.execute('''
            SELECT AVG(steps) as avg_steps FROM steps 
            WHERE user_id = ? AND date >= date(?, '-' || ? || ' weeks') 
            AND date < date(?, '-' || ? || ' weeks')
        ''', (user_id, start_date, week_offset, start_date, week_offset-1))
        
        result = c.fetchone()
        return round(result['avg_steps'] or 0, 1)
    except Exception as e:
        print(f"❌ Ошибка при получении среднего за неделю: {e}")
        return 0
    finally:
        conn.close()

def get_month_average(user_id, month_offset=0):
    """Среднее за месяц"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute('''
            SELECT AVG(steps) as avg_steps FROM steps 
            WHERE user_id = ? AND strftime('%Y-%m', date) = strftime('%Y-%m', date('now', '-' || ? || ' months'))
        ''', (user_id, month_offset))
        
        result = c.fetchone()
        return round(result['avg_steps'] or 0, 1)
    except Exception as e:
        print(f"❌ Ошибка при получении среднего за месяц: {e}")
        return 0
    finally:
        conn.close()

def get_quarter_average(user_id, quarter_offset=0):
    """Среднее за квартал"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute('''
            SELECT AVG(steps) as avg_steps FROM steps 
            WHERE user_id = ? AND 
            (strftime('%Y', date) || '-' || ((strftime('%m', date) - 1) / 3 + 1)) = 
            (strftime('%Y', date('now', '-' || ? || ' months')) || '-' || ((strftime('%m', date('now', '-' || ? || ' months')) - 1) / 3 + 1))
        ''', (user_id, quarter_offset * 3, quarter_offset * 3))
        
        result = c.fetchone()
        return round(result['avg_steps'] or 0, 1)
    except Exception as e:
        print(f"❌ Ошибка при получении среднего за квартал: {e}")
        return 0
    finally:
        conn.close()

def get_year_average(user_id, year_offset=0):
    """Среднее за год"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute('''
            SELECT AVG(steps) as avg_steps FROM steps 
            WHERE user_id = ? AND strftime('%Y', date) = strftime('%Y', date('now', '-' || ? || ' years'))
        ''', (user_id, year_offset))
        
        result = c.fetchone()
        return round(result['avg_steps'] or 0, 1)
    except Exception as e:
        print(f"❌ Ошибка при получении среднего за год: {e}")
        return 0
    finally:
        conn.close()