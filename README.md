# 乡师技术共育平台 · 部署指南

## 🚀 快速部署到 Render.com（推荐·免费）

### 第一步：上传代码到 GitHub

1. 注册 [GitHub](https://github.com) 账号
2. 创建新仓库，命名为 `rural-teacher-platform`
3. 把本项目所有文件 push 到仓库

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/你的用户名/rural-teacher-platform.git
git push -u origin main
```

### 第二步：在 Render 部署

1. 访问 [render.com](https://render.com)，用 GitHub 登录
2. 点击 **New → Web Service**
3. 连接你的 GitHub 仓库
4. 配置部署参数：

| 配置项 | 值 |
|--------|-----|
| **Name** | `rural-teacher-platform` |
| **Region** | Singapore（离国内近） |
| **Branch** | `main` |
| **Root Directory** | （留空） |
| **Runtime** | `Python 3` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn app:app --bind 0.0.0.0:$PORT` |

5. 点击 **Create Web Service**
6. 等待构建完成（约1-2分钟），获得公网 URL

### 第三步：初始化数据库

部署后访问 `/init-db` 端点：
```
https://你的服务名.onrender.com/init-db
```

---

## 📦 本地运行

```bash
cd rural-teacher-platform
pip install -r requirements.txt
python3 app.py
# 访问 http://localhost:5000
```

**测试账号：**
- 用户名：`李素梅`，密码：`123456`
- 用户名：`王建国`，密码：`123456`
- 用户名：`赵雪`，密码：`123456`
- 用户名：`张明`，密码：`123456`

---

## 🐳 Docker 部署（可选）

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:5000"]
```

```bash
docker build -t rural-teacher-platform .
docker run -p 5000:5000 rural-teacher-platform
```

---

## 📁 项目结构

```
├── app.py              # Flask 主应用
├── rural_teacher.db    # SQLite 数据库（含种子数据）
├── templates/
│   └── index.html      # 单页前端应用
├── requirements.txt    # Python 依赖
└── README.md           # 本文件
```

---

## ⚠️ 注意事项

1. **数据库写入**：SQLite 在 Render 容器重启后会重置。可选方案：
   - 改用 Render 的 Persistent Disk（收费）
   - 切换到 PostgreSQL（免费 tier）
   - 数据由用户本地管理

2. **生产安全**：当前版本为演示用密码用 SHA256，生产环境请替换为 bcrypt

3. **性能**：SQLite 并发能力有限，量级大时建议迁移到 PostgreSQL
