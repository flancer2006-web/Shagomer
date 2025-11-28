from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from database import (
    init_db, create_user, verify_user, get_user_by_id, 
    update_steps, get_today_steps, reset_steps, get_weekly_stats,
    get_week_average, get_month_average, get_quarter_average, get_year_average
)
import os
import socket
from functools import wraps

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Инициализируем базу данных
init_db()

def login_required(f):
    """Декоратор для проверки авторизации"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def get_current_user():
    """Получает текущего пользователя"""
    if 'user_id' in session:
        return get_user_by_id(session['user_id'])
    return None

# Главная страница (редирект в зависимости от авторизации)
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

# Страницы аутентификации
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if create_user(username, email, password):
            return redirect(url_for('login'))
        else:
            return render_template('register.html', error='Пользователь уже существует')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user_id = verify_user(username, password)
        if user_id:
            session['user_id'] = user_id
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Неверные данные')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

# Защищенные маршруты
@app.route('/dashboard')
@login_required
def dashboard():
    """Главная страница после входа"""
    today_steps = get_today_steps(session['user_id'])
    weekly_stats = get_weekly_stats(session['user_id'])
    user = get_current_user()
    
    return render_template('index.html', 
                         steps=today_steps, 
                         weekly_stats=weekly_stats,
                         user=user)

@app.route('/add_step', methods=['POST'])
@login_required
def add_step():
    """Добавляет один шаг"""
    try:
        new_steps = update_steps(session['user_id'], 1)  # ← важно передать user_id
        return jsonify({
            'steps': new_steps,
            'message': 'Шаг добавлен!'
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'message': 'Ошибка при добавлении шага'
        }), 500

@app.route('/add_steps', methods=['POST'])
@login_required
def add_steps():
    """Добавляет несколько шагов"""
    try:
        data = request.get_json()
        steps_to_add = data.get('steps', 1)
        
        new_steps = update_steps(session['user_id'], steps_to_add)  # ← важно передать user_id
        return jsonify({
            'steps': new_steps,
            'message': f'Добавлено {steps_to_add} шагов!'
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'message': 'Ошибка при добавлении шагов'
        }), 500

@app.route('/reset_steps', methods=['POST'])
@login_required
def reset_steps_route():
    """Сбрасывает счетчик шагов"""
    try:
        reset_steps(session['user_id'])
        return jsonify({
            'steps': 0,
            'message': 'Счетчик сброшен!'
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'message': 'Ошибка при сбросе счетчика'
        }), 500

@app.route('/get_stats')
@login_required
def get_stats():
    """Возвращает статистику в JSON формате"""
    try:
        today_steps = get_today_steps(session['user_id'])
        weekly_stats = get_weekly_stats(session['user_id'])
        
        return jsonify({
            'today': today_steps,
            'weekly': weekly_stats
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'message': 'Ошибка при получении статистики'
        }), 500

# Профиль пользователя
@app.route('/me')
@login_required
def user_profile():
    """Информация о пользователе"""
    user = get_current_user()
    today_steps = get_today_steps(session['user_id'])
    
    return render_template('profile.html',
                         user=user,
                         today_steps=today_steps)

# Статистика
@app.route('/me/week')
@login_required
def week_stats():
    """Среднее за текущую неделю"""
    avg_steps = get_week_average(session['user_id'], 0)
    user = get_current_user()
    
    return render_template('stats.html',
                         period='неделю',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='week',
                         offset=0)

@app.route('/me/week/<int:n>')
@login_required
def week_stats_n(n):
    """Среднее за указанную неделю"""
    avg_steps = get_week_average(session['user_id'], n)
    user = get_current_user()
    
    return render_template('stats.html',
                         period=f'{n} неделю назад',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='week',
                         offset=n)

@app.route('/me/month')
@login_required
def month_stats():
    """Среднее за текущий месяц"""
    avg_steps = get_month_average(session['user_id'], 0)
    user = get_current_user()
    
    return render_template('stats.html',
                         period='месяц',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='month',
                         offset=0)

@app.route('/me/month/<int:n>')
@login_required
def month_stats_n(n):
    """Среднее за указанный месяц"""
    avg_steps = get_month_average(session['user_id'], n)
    user = get_current_user()
    
    return render_template('stats.html',
                         period=f'{n} месяц назад',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='month',
                         offset=n)

@app.route('/me/quarter')
@login_required
def quarter_stats():
    """Среднее за текущий квартал"""
    avg_steps = get_quarter_average(session['user_id'], 0)
    user = get_current_user()
    
    return render_template('stats.html',
                         period='квартал',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='quarter',
                         offset=0)

@app.route('/me/quarter/<int:n>')
@login_required
def quarter_stats_n(n):
    """Среднее за указанный квартал"""
    avg_steps = get_quarter_average(session['user_id'], n)
    user = get_current_user()
    
    return render_template('stats.html',
                         period=f'{n} квартал назад',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='quarter',
                         offset=n)

@app.route('/me/year')
@login_required
def year_stats():
    """Среднее за текущий год"""
    avg_steps = get_year_average(session['user_id'], 0)
    user = get_current_user()
    
    return render_template('stats.html',
                         period='год',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='year',
                         offset=0)

@app.route('/me/year/<int:n>')
@login_required
def year_stats_n(n):
    """Среднее за указанный год"""
    avg_steps = get_year_average(session['user_id'], n)
    user = get_current_user()
    
    return render_template('stats.html',
                         period=f'{n} год назад',
                         avg_steps=avg_steps,
                         user=user,
                         period_type='year',
                         offset=n)

@app.route('/history')
@login_required
def history():
    """Страница с историей шагов"""
    weekly_stats = get_weekly_stats(session['user_id'])
    total_steps = sum(day['steps'] for day in weekly_stats)
    
    return render_template('history.html',
                         weekly_stats=weekly_stats,
                         total_steps=total_steps)

@app.route('/achievements')
@login_required
def achievements():
    """Страница с достижениями"""
    today_steps = get_today_steps(session['user_id'])
    weekly_stats = get_weekly_stats(session['user_id'])
    
    # Расчет достижений
    achievements_list = []
    
    if today_steps >= 10000:
        achievements_list.append({'name': 'Мастер ходьбы', 'description': '10,000 шагов за день!'})
    elif today_steps >= 5000:
        achievements_list.append({'name': 'Активный день', 'description': '5,000 шагов за день!'})
    elif today_steps >= 1000:
        achievements_list.append({'name': 'Начало пути', 'description': '1,000 шагов за день!'})
    
    if len(weekly_stats) >= 3:
        achievements_list.append({'name': 'Постоянство', 'description': 'Активность 3 дня подряд!'})
    
    return render_template('achievements.html',
                         achievements=achievements_list,
                         today_steps=today_steps)

def find_available_port(start_port=5000, max_attempts=10):
    """Находит свободный порт"""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('', port))
                return port
        except OSError:
            continue
    return start_port

if __name__ == '__main__':
    port = find_available_port(5000)
    
    print("Запуск шагомера...")
    print(f"Откройте в браузере: http://localhost:{port}")
    print("Для остановки нажмите Ctrl+C")
    print("-" * 50)
    
    try:
        app.run(host='localhost', port=port, debug=True)
    except KeyboardInterrupt:
        print('Сервер остановлен')