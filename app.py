"""
乡师技术共育平台 - Flask 后端
Python 3.10+ | Flask | SQLite
"""

from flask import Flask, render_template, request, jsonify, session
import sqlite3
import os
import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config['DATABASE'] = 'rural_teacher.db'
app.config['JSON_AS_ASCII'] = False

# ==================== 数据库工具 ====================

def get_db():
    """获取数据库连接（请求级）"""
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化数据库"""
    if not os.path.exists(app.config['DATABASE']):
        conn = get_db()
        with open('schema.sql', 'r', encoding='utf-8') as f:
            conn.executescript(f.read())
        conn.commit()
        conn.close()
        print('✅ 数据库初始化完成')

def make_dict(row):
    """Row转dict"""
    return dict(zip(row.keys(), row))

# ==================== 认证装饰器 ====================

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'ok': False, 'error': '请先登录'}), 401
        return f(*args, **kwargs)
    return decorated

# ==================== 页面路由 ====================

@app.route('/')
def index():
    """主页面"""
    return render_template('index.html')

# ==================== 认证 API ====================

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    """登录"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'ok': False, 'error': '用户名和密码不能为空'})

    # 简单哈希（生产环境用 bcrypt）
    pwd_hash = hashlib.sha256(password.encode()).hexdigest()

    conn = get_db()
    user = conn.execute(
        'SELECT * FROM users WHERE username = ? AND password = ?',
        (username, pwd_hash)
    ).fetchone()
    conn.close()

    if not user:
        return jsonify({'ok': False, 'error': '用户名或密码错误'})

    # 更新最后登录
    conn = get_db()
    conn.execute('UPDATE users SET last_login = ? WHERE id = ?',
                 (datetime.now(), user['id']))
    conn.commit()
    conn.close()

    session['user_id'] = user['id']
    session['username'] = user['username']
    session['real_name'] = user['real_name'] or user['username']

    return jsonify({
        'ok': True,
        'user': {
            'id': user['id'],
            'username': user['username'],
            'real_name': user['real_name'] or user['username'],
            'school': user['school'],
            'title': user['title'],
            'role': user['role'],
        }
    })

@app.route('/api/auth/logout', methods=['POST'])
def api_logout():
    """退出登录"""
    session.clear()
    return jsonify({'ok': True})

@app.route('/api/auth/me')
def api_me():
    """获取当前用户信息"""
    if 'user_id' not in session:
        return jsonify({'ok': False, 'user': None})

    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?',
                       (session['user_id'],)).fetchone()
    conn.close()

    if not user:
        session.clear()
        return jsonify({'ok': False, 'user': None})

    return jsonify({
        'ok': True,
        'user': make_dict(user)
    })

# ==================== 用户 API ====================

@app.route('/api/profile')
@login_required
def api_profile():
    """个人发展数据"""
    uid = session['user_id']

    conn = get_db()

    # 用户信息
    user = conn.execute('SELECT * FROM users WHERE id = ?', (uid,)).fetchone()

    # 已修课程数
    courses = conn.execute(
        'SELECT COUNT(*) as c FROM learning_progress WHERE user_id = ? AND completed = 1',
        (uid,)
    ).fetchone()['c']

    # 平均掌握度（技能分数平均）
    avg_mastery = conn.execute(
        'SELECT AVG(score) as avg FROM skills WHERE user_id = ?',
        (uid,)
    ).fetchone()['avg'] or 0

    # 收藏数
    favorites = conn.execute(
        'SELECT COUNT(*) as c FROM favorites WHERE user_id = ?',
        (uid,)
    ).fetchone()['c']

    # 学习时长（分钟）
    stats = conn.execute(
        'SELECT SUM(study_minutes) as mins FROM learning_stats WHERE user_id = ?',
        (uid,)
    ).fetchone()['mins'] or 0
    hours = round(stats / 60, 1)

    # 技能标签
    skills = [
        make_dict(row) for row in
        conn.execute('SELECT * FROM skills WHERE user_id = ?', (uid,)).fetchall()
    ]

    # 测试成绩
    recent_tests = conn.execute(
        'SELECT skill_name, score FROM skills WHERE user_id = ? ORDER BY updated_at DESC LIMIT 5',
        (uid,)
    ).fetchall()

    # 证书
    certs = [
        make_dict(row) for row in
        conn.execute('SELECT * FROM certificates WHERE user_id = ?', (uid,)).fetchall()
    ]

    # 学习档案
    archives = [
        make_dict(row) for row in
        conn.execute('''
            SELECT r.title, lp.completed, lp.updated_at
            FROM learning_progress lp
            JOIN resources r ON lp.resource_id = r.id
            WHERE lp.user_id = ?
            ORDER BY lp.updated_at DESC LIMIT 10
        ''', (uid,)).fetchall()
    ]

    conn.close()

    return jsonify({
        'ok': True,
        'profile': {
            'user': make_dict(user),
            'stats': {
                'courses': courses,
                'avg_mastery': round(avg_mastery, 1),
                'favorites': favorites,
                'hours': hours,
            },
            'skills': skills,
            'recent_tests': [make_dict(r) for r in recent_tests],
            'certificates': certs,
            'archives': archives,
        }
    })

@app.route('/api/profile/edit', methods=['POST'])
@login_required
def api_profile_edit():
    """编辑个人资料"""
    uid = session['user_id']
    data = request.get_json()

    conn = get_db()
    conn.execute('''
        UPDATE users SET
            real_name = COALESCE(?, real_name),
            school = COALESCE(?, school),
            email = COALESCE(?, email),
            phone = COALESCE(?, phone)
        WHERE id = ?
    ''', (data.get('real_name'), data.get('school'),
          data.get('email'), data.get('phone'), uid))
    conn.commit()
    conn.close()

    return jsonify({'ok': True, 'message': '资料已保存'})

@app.route('/api/profile/skills', methods=['POST'])
@login_required
def api_update_skills():
    """更新技能标签"""
    uid = session['user_id']
    data = request.get_json()
    skills = data.get('skills', [])

    conn = get_db()

    # 删除旧的，插入新的
    conn.execute('DELETE FROM skills WHERE user_id = ?', (uid,))
    for s in skills:
        conn.execute(
            'INSERT INTO skills (user_id, skill_name, level, score) VALUES (?, ?, ?, ?)',
            (uid, s.get('name'), s.get('level'), s.get('score', 0))
        )
    conn.commit()
    conn.close()

    return jsonify({'ok': True})

# ==================== 资源广场 API ====================

@app.route('/api/resources')
def api_resources():
    """资源广场数据"""
    conn = get_db()

    categories = [
        make_dict(row) for row in
        conn.execute('SELECT * FROM resource_categories ORDER BY id').fetchall()
    ]

    videos = [
        make_dict(row) for row in
        conn.execute('SELECT * FROM resources ORDER BY is_hot DESC, learner_count DESC').fetchall()
    ]

    conn.close()

    return jsonify({
        'ok': True,
        'categories': categories,
        'videos': videos,
    })

@app.route('/api/resources/category/<int:cat_id>')
def api_category(cat_id):
    """某个分类下的资源"""
    conn = get_db()
    resources = [
        make_dict(row) for row in
        conn.execute(
            'SELECT * FROM resources WHERE category_id = ? ORDER BY id',
            (cat_id,)
        ).fetchall()
    ]
    conn.close()
    return jsonify({'ok': True, 'resources': resources})

@app.route('/api/resources/search')
def api_search():
    """搜索资源"""
    keyword = request.args.get('q', '').strip()
    if not keyword:
        return jsonify({'ok': True, 'results': []})

    conn = get_db()
    results = [
        make_dict(row) for row in
        conn.execute(
            "SELECT * FROM resources WHERE title LIKE ? OR instructor LIKE ? ORDER BY learner_count DESC",
            (f'%{keyword}%', f'%{keyword}%')
        ).fetchall()
    ]
    conn.close()
    return jsonify({'ok': True, 'results': results, 'keyword': keyword})

# ==================== 私信 API ====================

@app.route('/api/messages')
@login_required
def api_messages():
    """私信列表"""
    uid = session['user_id']

    conn = get_db()
    sessions = conn.execute('''
        SELECT cs.*,
               u1.real_name as user1_name, u1.username as user1_username,
               u2.real_name as user2_name, u2.username as user2_username,
               CASE WHEN cs.user1_id = ? THEN u2.id ELSE u1.id END as other_id,
               CASE WHEN cs.user1_id = ? THEN u2.real_name ELSE u1.real_name END as other_name,
               CASE WHEN cs.user1_id = ? THEN u2.title ELSE u1.title END as other_title
        FROM chat_sessions cs
        JOIN users u1 ON cs.user1_id = u1.id
        JOIN users u2 ON cs.user2_id = u2.id
        WHERE cs.user1_id = ? OR cs.user2_id = ?
        ORDER BY cs.last_message_at DESC
    ''', (uid, uid, uid, uid, uid)).fetchall()

    result = []
    for s in sessions:
        item = make_dict(s)
        item['other_name'] = s['other_name'] or s['other_username']
        item['other_title'] = s['other_title'] or ''
        result.append(item)

    conn.close()
    return jsonify({'ok': True, 'sessions': result})

@app.route('/api/messages/<int:session_id>')
@login_required
def api_chat_history(session_id):
    """聊天历史"""
    uid = session['user_id']

    conn = get_db()
    messages = [
        make_dict(row) for row in
        conn.execute('''
            SELECT cm.*, u.real_name as sender_name
            FROM chat_messages cm
            JOIN users u ON cm.sender_id = u.id
            WHERE cm.session_id = ?
            ORDER BY cm.sent_at ASC
        ''', (session_id,)).fetchall()
    ]
    conn.close()
    return jsonify({'ok': True, 'messages': messages})

@app.route('/api/messages/send', methods=['POST'])
@login_required
def api_send_message():
    """发送消息"""
    uid = session['user_id']
    data = request.get_json()
    session_id = data.get('session_id')
    content = data.get('content', '').strip()

    if not content or not session_id:
        return jsonify({'ok': False, 'error': '参数不完整'})

    conn = get_db()

    # 插入消息
    conn.execute(
        'INSERT INTO chat_messages (session_id, sender_id, content) VALUES (?, ?, ?)',
        (session_id, uid, content)
    )

    # 更新会话最后消息
    conn.execute(
        'UPDATE chat_sessions SET last_message = ?, last_message_at = ?, unread_count = unread_count + 1 WHERE id = ?',
        (content, datetime.now(), session_id)
    )

    conn.commit()
    msg_id = conn.execute('SELECT last_insert_rowid() as id').fetchone()['id']
    conn.close()

    return jsonify({'ok': True, 'message_id': msg_id})

@app.route('/api/messages/new-session', methods=['POST'])
@login_required
def api_new_session():
    """发起新会话"""
    uid = session['user_id']
    data = request.get_json()
    other_id = data.get('other_user_id')

    if not other_id or other_id == uid:
        return jsonify({'ok': False, 'error': '无效的用户'})

    conn = get_db()

    # 检查是否已存在会话
    existing = conn.execute('''
        SELECT id FROM chat_sessions
        WHERE (user1_id = ? AND user2_id = ?) OR (user1_id = ? AND user2_id = ?)
    ''', (uid, other_id, other_id, uid)).fetchone()

    if existing:
        conn.close()
        return jsonify({'ok': True, 'session_id': existing['id']})

    # 创建新会话
    conn.execute(
        'INSERT INTO chat_sessions (user1_id, user2_id) VALUES (?, ?)',
        (uid, other_id)
    )
    conn.commit()
    session_id = conn.execute('SELECT last_insert_rowid() as id').fetchone()['id']
    conn.close()

    return jsonify({'ok': True, 'session_id': session_id})

@app.route('/api/users/search')
@login_required
def api_search_users():
    """搜索用户（添加好友）"""
    keyword = request.args.get('q', '').strip()
    uid = session['user_id']

    conn = get_db()
    users = [
        make_dict(row) for row in
        conn.execute(
            "SELECT id, username, real_name, school, title FROM users WHERE username != ? AND (username LIKE ? OR real_name LIKE ?) LIMIT 10",
            (uid, f'%{keyword}%', f'%{keyword}%')
        ).fetchall()
    ]
    conn.close()
    return jsonify({'ok': True, 'users': users})

# ==================== 研训 API ====================

@app.route('/api/training/events')
def api_training_events():
    """研训活动列表"""
    conn = get_db()
    events = [
        make_dict(row) for row in
        conn.execute('SELECT * FROM training_events ORDER BY event_date ASC').fetchall()
    ]
    conn.close()
    return jsonify({'ok': True, 'events': events})

@app.route('/api/training/register', methods=['POST'])
@login_required
def api_register_training():
    """报名研训活动"""
    uid = session['user_id']
    data = request.get_json()
    event_id = data.get('event_id')

    conn = get_db()

    # 检查是否已报名
    existing = conn.execute(
        'SELECT id FROM training_registrations WHERE event_id = ? AND user_id = ?',
        (event_id, uid)
    ).fetchone()

    if existing:
        conn.close()
        return jsonify({'ok': False, 'error': '您已报名此活动'})

    # 报名
    conn.execute(
        'INSERT INTO training_registrations (event_id, user_id) VALUES (?, ?)',
        (event_id, uid)
    )

    # 更新活动报名人数
    conn.execute(
        'UPDATE training_events SET registered_count = registered_count + 1 WHERE id = ?',
        (event_id,)
    )

    conn.commit()
    conn.close()

    return jsonify({'ok': True, 'message': '报名成功'})

# ==================== 数据分析 API ====================

@app.route('/api/analytics')
@login_required
def api_analytics():
    """数据分析看板"""
    uid = session['user_id']

    conn = get_db()

    # 近30天学习时长趋势（按周）
    weekly_stats = [
        make_dict(row) for row in
        conn.execute('''
            SELECT strftime('%W', stat_date) as week_num, SUM(study_minutes) as mins
            FROM learning_stats
            WHERE user_id = ? AND stat_date >= date('now', '-30 days')
            GROUP BY strftime('%W', stat_date)
        ''', (uid,)).fetchall()
    ]

    # 技能掌握
    skills = [
        make_dict(row) for row in
        conn.execute('SELECT skill_name, score FROM skills WHERE user_id = ?', (uid,)).fetchall()
    ]

    # 测试成绩趋势
    test_scores = [
        make_dict(row) for row in
        conn.execute('''
            SELECT skill_name as label, score as value, updated_at as date
            FROM skills WHERE user_id = ?
            ORDER BY updated_at DESC LIMIT 5
        ''', (uid,)).fetchall()
    ]

    # 学习资源偏好（按分类统计学习时长）
    preferences = conn.execute('''
        SELECT rc.name, rc.icon, COUNT(lp.id) as count
        FROM learning_progress lp
        JOIN resources r ON lp.resource_id = r.id
        JOIN resource_categories rc ON r.category_id = rc.id
        WHERE lp.user_id = ?
        GROUP BY rc.id
    ''', (uid,)).fetchall()

    # 总时长
    total_mins = conn.execute(
        'SELECT SUM(study_minutes) as total FROM learning_stats WHERE user_id = ?',
        (uid,)
    ).fetchone()['total'] or 0

    conn.close()

    return jsonify({
        'ok': True,
        'analytics': {
            'weekly_stats': [make_dict(r) for r in weekly_stats],
            'skills': skills,
            'test_scores': [make_dict(r) for r in test_scores],
            'preferences': [make_dict(r) for r in preferences],
            'total_hours': round(total_mins / 60, 1),
        }
    })

# ==================== 收藏 API ====================

@app.route('/api/favorites')
@login_required
def api_favorites():
    """我的收藏"""
    uid = session['user_id']

    conn = get_db()
    favs = conn.execute('''
        SELECT f.id, f.created_at, r.*
        FROM favorites f
        JOIN resources r ON f.resource_id = r.id
        WHERE f.user_id = ?
        ORDER BY f.created_at DESC
    ''', (uid,)).fetchall()
    conn.close()

    return jsonify({'ok': True, 'favorites': [make_dict(f) for f in favs]})

@app.route('/api/favorites/toggle', methods=['POST'])
@login_required
def api_toggle_favorite():
    """添加/移除收藏"""
    uid = session['user_id']
    data = request.get_json()
    resource_id = data.get('resource_id')

    conn = get_db()

    existing = conn.execute(
        'SELECT id FROM favorites WHERE user_id = ? AND resource_id = ?',
        (uid, resource_id)
    ).fetchone()

    if existing:
        conn.execute('DELETE FROM favorites WHERE id = ?', (existing['id'],))
        conn.commit()
        conn.close()
        return jsonify({'ok': True, 'action': 'removed'})
    else:
        conn.execute(
            'INSERT INTO favorites (user_id, resource_id) VALUES (?, ?)',
            (uid, resource_id)
        )
        conn.commit()
        conn.close()
        return jsonify({'ok': True, 'action': 'added'})

# ==================== 反馈 API ====================

@app.route('/api/feedback', methods=['POST'])
@login_required
def api_feedback():
    """提交反馈"""
    uid = session['user_id']
    data = request.get_json()

    conn = get_db()
    conn.execute(
        'INSERT INTO feedback (user_id, content, contact) VALUES (?, ?, ?)',
        (uid, data.get('content', ''), data.get('contact', ''))
    )
    conn.commit()
    conn.close()

    return jsonify({'ok': True, 'message': '反馈已提交，感谢您的建议！'})

# ==================== 公告 API ====================

@app.route('/api/announcements')
def api_announcements():
    """获取公告"""
    conn = get_db()
    announcements = [
        make_dict(row) for row in
        conn.execute(
            'SELECT * FROM announcements WHERE is_active = 1 ORDER BY priority DESC, created_at DESC LIMIT 3'
        ).fetchall()
    ]
    conn.close()
    return jsonify({'ok': True, 'announcements': announcements})

# ==================== 启动 ====================

if __name__ == '__main__':
    init_db()
    print('🚀 乡师技术共育平台已启动: http://localhost:5000')
    app.run(host='0.0.0.0', port=5000, debug=True)
