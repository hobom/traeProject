# Windows环境下运行项目指南

## 1. 推荐方式：使用Docker Desktop（推荐）

### 1.1 安装Docker Desktop

1. 访问 [Docker Desktop官网](https://www.docker.com/products/docker-desktop)
2. 下载Windows版本的Docker Desktop
3. 安装时确保勾选「启用Hyper-V Windows功能」选项
4. 安装完成后重启电脑
5. 启动Docker Desktop并完成初始化设置

### 1.2 使用Docker Compose运行项目

1. 打开PowerShell命令行工具
2. 切换到项目目录：
   ```powershell
   cd d:\code\traeProject
   ```
3. 运行以下命令启动所有服务：
   ```powershell
   docker-compose up -d
   ```
4. 查看服务启动状态：
   ```powershell
   docker-compose ps
   ```

## 2. 备选方式：单独运行前后端

### 2.1 后端服务运行

#### 2.1.1 安装Python依赖

1. 确保已安装Python 3.9+（当前版本：Python 3.13.0b1）
2. 安装虚拟环境（可选但推荐）：
   ```powershell
   cd d:\code\traeProject\backend
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. 安装依赖包：
   ```powershell
   pip install -r requirements.txt
   ```

#### 2.1.2 准备数据库

由于项目需要PostgreSQL和Redis，在没有Docker的情况下，您需要：

1. 安装PostgreSQL 13+
   - 下载并安装 [PostgreSQL](https://www.postgresql.org/download/windows/)
   - 创建数据库：`example_db`
   - 创建用户：`admin`，密码：`password`
   - 授予用户对数据库的所有权限

2. 安装Redis
   - 下载并安装 [Redis for Windows](https://github.com/MicrosoftArchive/redis)
   - 启动Redis服务

#### 2.1.3 启动后端服务

```powershell
cd d:\code\traeProject\backend
python main.py
```

### 2.2 前端服务运行

#### 2.2.1 安装Node.js依赖

1. 确保已安装Node.js 16+（当前版本：v18.20.8）
2. 安装依赖包：
   ```powershell
   cd d:\code\traeProject\frontend
   npm install
   ```

#### 2.2.2 启动前端服务

```powershell
npm run dev
```

## 3. 访问项目

### 3.1 使用Docker方式

- 前端访问地址：http://localhost:8080
- 后端API地址：http://localhost:8000/api
- Nginx代理地址：http://localhost

### 3.2 使用单独运行方式

- 前端访问地址：http://localhost:3000（或Vite显示的端口）
- 后端API地址：http://localhost:8000/api

## 4. 环境变量配置说明

后端环境变量已在 `backend/.env` 文件中配置，主要包括：

- 数据库连接信息
- Redis连接信息
- 安全配置
- 文件存储路径（Windows路径已配置）

## 5. 常见问题解决

### 5.1 依赖安装问题

- **Python依赖问题**：某些包可能需要特定的系统依赖，如Microsoft Visual C++ Build Tools
  - 下载并安装 [Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
  - 勾选「C++ build tools」选项

- **PyTorch安装问题**：Windows版本可能需要指定CUDA版本
  - 建议访问 [PyTorch官网](https://pytorch.org/) 获取正确的安装命令

### 5.2 数据库连接问题

- 确保PostgreSQL服务已启动
- 检查数据库名称、用户名和密码是否与 `.env` 文件一致
- 检查防火墙设置，确保端口5432和6379开放

### 5.3 权限问题

- 以管理员身份运行PowerShell
- 确保当前用户对项目目录有读写权限