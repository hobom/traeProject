# Docker Desktop for Windows 安装指南

## 1. 系统要求

在安装Docker Desktop之前，请确保您的Windows系统满足以下要求：

- **Windows 11 64位**: 专业版、企业版或教育版 (Build 22000+) 或 Home 版 (Build 22000+ 且已安装WSL 2)
- **Windows 10 64位**: 专业版、企业版或教育版 (Build 1903+) 或 Home 版 (Build 1903+ 且已安装WSL 2)
- **CPU**: 支持虚拟化的64位处理器
- **内存**: 至少4GB RAM
- **存储**: 至少20GB可用空间
- **BIOS设置**: 启用虚拟化技术

## 2. 安装前准备

### 2.1 启用Windows功能

1. 按 `Win + R` 打开运行窗口
2. 输入 `appwiz.cpl` 并回车
3. 点击左侧的「打开或关闭Windows功能」
4. 确保勾选以下选项：
   - 适用于Linux的Windows子系统 (WSL)
   - 虚拟机平台
5. 点击「确定」，等待安装完成并重启电脑

### 2.2 更新WSL 2

1. 打开PowerShell（管理员权限）
2. 运行以下命令：
   ```powershell
   wsl --update
   wsl --set-default-version 2
   ```

## 3. 下载并安装Docker Desktop

1. 访问 [Docker Desktop官网](https://www.docker.com/products/docker-desktop)
2. 点击「Download for Windows」按钮下载安装包
3. 下载完成后，双击安装包开始安装
4. 在安装向导中，确保勾选：
   - Use WSL 2 instead of Hyper-V（推荐）
   - Add shortcut to desktop
5. 点击「OK」继续安装
6. 安装完成后，点击「Close and restart」重启电脑

## 4. 首次启动配置

1. 重启后，Docker Desktop会自动启动
2. 接受许可协议
3. 完成初始化设置，包括：
   - 登录Docker账号（可选）
   - 配置资源限制（CPU、内存）
4. 等待Docker Desktop完全启动

## 5. 验证安装

1. 打开PowerShell
2. 运行以下命令验证Docker安装：
   ```powershell
   docker --version
   docker-compose --version
   docker run hello-world
   ```

如果一切正常，您将看到Docker版本信息和hello-world容器的运行输出。

## 6. 配置WSL集成

1. 在Docker Desktop中点击设置（齿轮图标）
2. 选择「Resources > WSL Integration」
3. 确保已启用「Enable integration with my default WSL distro」
4. 如果需要，也可以启用其他WSL发行版的集成
5. 点击「Apply & Restart」应用更改

## 7. 调整资源限制（可选）

1. 在Docker Desktop设置中选择「Resources」
2. 根据您的系统配置调整：
   - CPU: 建议至少2个核心
   - 内存: 建议至少4GB
   - 交换空间: 建议至少2GB
   - 磁盘镜像大小: 建议至少50GB
3. 点击「Apply & Restart」应用更改

## 8. 故障排除

### 8.1 常见问题

1. **虚拟化未启用**: 进入BIOS设置，找到虚拟化选项（VT-x/AMD-V）并启用

2. **WSL 2安装失败**: 确保已安装所有Windows更新，然后重新安装WSL

3. **Docker Desktop无法启动**: 尝试以管理员身份运行，或检查Windows事件查看器中的错误信息

4. **端口冲突**: 如果80、443、8000、8080等端口已被占用，需要修改配置或停止冲突的服务

### 8.2 重置Docker Desktop

如果遇到问题，可以尝试重置Docker Desktop：

1. 打开Docker Desktop设置
2. 选择「Troubleshoot」
3. 点击「Reset to factory defaults」

## 9. 在项目中使用Docker

完成安装后，您可以在项目目录中运行：

```powershell
cd d:\code\traeProject
docker-compose up -d
```

这将启动所有必要的服务，包括后端、前端、数据库和Redis。