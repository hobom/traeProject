import axios from 'axios'
import { Message, Loading } from 'element-ui'

// 创建axios实例
const service = axios.create({
  baseURL: '/api',
  timeout: 15000
})

// 请求拦截器
service.interceptors.request.use(
  config => {
    // 设置token
    const token = localStorage.getItem('token')
    if (token) {
      config.headers['Authorization'] = `Bearer ${token}`
    }
    return config
  },
  error => {
    console.error('请求错误:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
service.interceptors.response.use(
  response => {
    return response
  },
  error => {
    if (error.response) {
      switch (error.response.status) {
        case 401:
          // 未授权，清除token并跳转登录页
          localStorage.removeItem('token')
          localStorage.removeItem('userInfo')
          window.location.href = '/login'
          break
        case 403:
          Message.error('没有权限执行此操作')
          break
        case 404:
          Message.error('请求的资源不存在')
          break
        case 500:
          Message.error('服务器错误')
          break
        default:
          Message.error(error.response.data?.detail || '请求失败')
      }
    } else {
      Message.error('网络错误，请检查网络连接')
    }
    return Promise.reject(error)
  }
)

// API接口定义
export const api = {
  // 认证相关
  auth: {
    login: (data) => service.post('/auth/login', data),
    logout: () => service.post('/auth/logout'),
    refreshToken: () => service.post('/auth/refresh'),
    getCurrentUser: () => service.get('/auth/me')
  },
  
  // 用户管理
  users: {
    getUsers: (params) => service.get('/users', { params }),
    getUser: (id) => service.get(`/users/${id}`),
    createUser: (data) => service.post('/users', data),
    updateUser: (id, data) => service.put(`/users/${id}`, data),
    deleteUser: (id) => service.delete(`/users/${id}`),
    // API密钥管理
    getApiKeys: (userId) => service.get(`/users/${userId}/api-keys`),
    createApiKey: (userId, data) => service.post(`/users/${userId}/api-keys`, data),
    deleteApiKey: (userId, keyId) => service.delete(`/users/${userId}/api-keys/${keyId}`),
    toggleApiKeyActive: (userId, keyId, data) => service.patch(`/users/${userId}/api-keys/${keyId}/active`, data),
    // 权限管理
    getPermissions: () => service.get('/users/permissions'),
    getRolePermissions: () => service.get('/users/role-permissions'),
    updateRolePermissions: (role, data) => service.put(`/users/role-permissions/${role}`, data)
  },
  
  // 模型管理
  models: {
    list: (params) => service.get('/models', { params }),
    create: (data) => service.post('/models', data),
    update: (id, data) => service.put(`/models/${id}`, data),
    delete: (id) => service.delete(`/models/${id}`),
    get: (id) => service.get(`/models/${id}`),
    activate: (id) => service.post(`/models/${id}/activate`),
    deactivate: (id) => service.post(`/models/${id}/deactivate`)
  },
  
  // 视频流管理
  streams: {
    list: (params) => service.get('/streams', { params }),
    create: (data) => service.post('/streams', data),
    update: (id, data) => service.put(`/streams/${id}`, data),
    delete: (id) => service.delete(`/streams/${id}`),
    get: (id) => service.get(`/streams/${id}`),
    start: (id) => service.post(`/streams/${id}/start`),
    stop: (id) => service.post(`/streams/${id}/stop`)
  },
  
  // 任务管理
  tasks: {
    list: (params) => service.get('/tasks/list', { params }),
    create: (data) => service.post('/tasks', data),
    update: (id, data) => service.put(`/tasks/${id}`, data),
    delete: (id) => service.delete(`/tasks/${id}`),
    get: (id) => service.get(`/tasks/${id}`),
    start: (id) => service.post(`/tasks/${id}/start`),
    stop: (id) => service.post(`/tasks/${id}/stop`),
    pause: (id) => service.post(`/tasks/${id}/pause`),
    resume: (id) => service.post(`/tasks/${id}/resume`)
  },
  
  // 推理结果
  inference: {
    results: (params) => service.get('/inference/results', { params }),
    getResult: (id) => service.get(`/inference/results/${id}`),
    getStats: (params) => service.get('/inference/stats', { params })
  },
  
  // 告警管理
  alerts: {
    list: (params) => service.get('/alerts', { params }),
    updateStatus: (id, status) => service.patch(`/alerts/${id}/status`, { status }),
    delete: (id) => service.delete(`/alerts/${id}`),
    rules: {
      list: (params) => service.get('/alerts/rules', { params }),
      create: (data) => service.post('/alerts/rules', data),
      update: (id, data) => service.put(`/alerts/rules/${id}`, data),
      delete: (id) => service.delete(`/alerts/rules/${id}`),
      get: (id) => service.get(`/alerts/rules/${id}`),
      test: (id) => service.post(`/alerts/rules/${id}/test`)
    }
  }
}

export default service