import os

# 定义要创建的目录结构
dirs = [
    'backend/api',
    'backend/routes', 
    'backend/models',
    'backend/schemas',
    'backend/services',
    'backend/utils',
    'backend/core',
    'backend/config',
    'backend/tests',
    'frontend/src/assets',
    'frontend/src/components',
    'frontend/src/views',
    'frontend/src/router',
    'frontend/src/store',
    'frontend/src/utils',
    'frontend/public',
    'docker',
    'kubernetes',
    'docs'
]

# 创建目录
for dir_path in dirs:
    os.makedirs(dir_path, exist_ok=True)
    print(f'Created directory: {dir_path}')

print('All directories created successfully!')