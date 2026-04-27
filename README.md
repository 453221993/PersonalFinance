# 个人理财实时监控

一个前后端分离的基金持仓监控工具，支持多用户注册登录、手动录入基金持仓、交易日实时估值展示、日终自动结算收益，以及日历视图的历史收益统计。

## 技术栈

- **前端**：Vue 3 + Vite + Element Plus + Pinia
- **后端**：Python + FastAPI + SQLAlchemy + SQLite
- **定时任务**：APScheduler（内嵌）
- **认证**：JWT

## 项目结构

```
PersonalFinance/
├── backend/          # FastAPI 后端
│   ├── app/
│   │   ├── main.py              # 应用入口、定时任务
│   │   ├── routers/             # API 路由
│   │   ├── services/            # 业务逻辑（基金抓取、结算）
│   │   └── ...
│   └── requirements.txt
└── frontend/         # Vue 3 前端
    ├── src/
    │   ├── views/     # 页面组件
    │   ├── api/       # 接口封装
    │   └── stores/    # Pinia 状态
    └── package.json
```

## 快速启动

### 1. 启动后端

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端启动后会自动创建 SQLite 数据库，并初始化管理员账号：
- 用户名：`admin`
- 密码：`admin123`

API 文档地址：http://127.0.0.1:8000/docs

### 2. 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端默认运行在 http://localhost:5173，开发服务器已配置代理，API 请求会自动转发到后端。

## 主要功能

### 持仓管理
- 搜索基金代码并添加持仓
- 支持修改份额和成本净值
- 实时展示估算涨跌幅和当日预估收益

### 收益统计
- **收益日历**：按月查看每日收益金额，红涨绿跌
- **汇总统计**：按年、按月汇总收益金额

### 后台管理
- 管理员可查看所有注册用户列表（用户名、手机号、注册时间）

## 基金数据来源

- **主源**：天天基金（`fundgz.1234567.com.cn`）
- **备源**：东方财富（自动 fallback）

## 定时任务

- **日终结算**：每天 20:00 自动抓取当日确认净值，计算并记录每位用户的日收益
- **实时估值**：持仓列表页每次加载时自动获取最新估值数据

## 注意事项

- 首次使用时注册一个普通账号即可开始使用
- 今天是周日（非交易日），实时估值数据可能不更新，建议在工作日 9:30-15:00 查看实时估算
- 日终结算需要交易日晚上基金净值更新后（通常 20:00 左右）才会生成当日收益记录

## 部署到 VPS（Docker + Nginx + Let's Encrypt）

适用于已备案域名的国内 Ubuntu/Debian 云主机。整套部署只跑两个容器：`app`（FastAPI 同时托管前端 `dist/`）+ `nginx`（TLS 终止与反向代理）。证书由 Let's Encrypt 通过 webroot 模式签发。

### 前置条件

- 一台 Ubuntu 22.04+ 的 VPS，安全组开放 80/443
- 域名 A 记录指向 VPS 公网 IP，已完成 ICP 备案
- 安装 Docker（`curl -fsSL https://get.docker.com | sh`）

### Docker Registry 镜像加速

国内直连 `registry-1.docker.io` 经常超时。在拉镜像前先配置加速器，否则首次 `docker compose build` 会卡在 `node:20-alpine` / `python:3.12-slim` 的拉取上反复重试：

```bash
sudo mkdir -p /etc/docker
sudo tee /etc/docker/daemon.json >/dev/null <<'JSON'
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://docker.mirrors.ustc.edu.cn"
  ]
}
JSON
sudo systemctl restart docker
```

> Dockerfile 内部的 `npm ci` 已用 `registry.npmmirror.com`，`pip install` 已用 `pypi.tuna.tsinghua.edu.cn`，加上以上 daemon 镜像后整套构建就不再依赖墙外网络。

### 一次性部署步骤

```bash
# 1. 拉代码
git clone <repo> /opt/personalfinance && cd /opt/personalfinance

# 2. 准备环境与持久化目录
cp .env.example .env
vim .env                                  # 必填 SECRET_KEY、ADMIN_PASSWORD
mkdir -p data && sudo chown 1000:1000 data
mkdir -p certbot/conf certbot/www

# 3. 一键签证书 + 切到生产 nginx 配置
DOMAIN=your.domain.com EMAIL=you@example.com bash scripts/init-letsencrypt.sh

# 4. 验证
curl -fsS https://your.domain.com/health
```

`scripts/init-letsencrypt.sh` 会按顺序：
1. 用 `nginx/templates/bootstrap.conf` 渲染出仅 HTTP 的 nginx 配置；
2. `docker compose up -d --build` 拉起 app + nginx；
3. `docker compose run --rm certbot certonly --webroot` 签证书；
4. 切换为 `nginx/templates/production.conf`（HTTP 重定向 + HTTPS 反代）；
5. `nginx -s reload`。

### 日常运维

证书续期（host crontab，每周一凌晨 3 点）：
```cron
0 3 * * 1 cd /opt/personalfinance && docker compose run --rm certbot renew --quiet && docker compose exec nginx nginx -s reload
```

数据库备份（host crontab，每天凌晨 2:30，保留 30 天）：
```cron
30 2 * * * cd /opt/personalfinance && bash scripts/backup-db.sh
```

更新代码：
```bash
git pull
docker compose up -d --build app    # nginx 不需要重建
```

查看日志：
```bash
docker compose logs -f app          # 后端 + APScheduler
docker compose logs -f nginx
```

### 安全提醒

- `.env` 中的 `SECRET_KEY` 必须改掉默认值，否则 `APP_ENV=production` 时会拒绝启动
- `ADMIN_PASSWORD` 必填；管理员账号仅在数据库为空时初始化一次
- 同源部署可保留 `ALLOWED_ORIGINS` 为空（不挂 CORS 中间件）
- APScheduler 内嵌于 FastAPI 进程，`WEB_CONCURRENCY` 必须保持 1，多 worker 会重复触发结算

