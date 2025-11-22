import { api } from '@/api'

const state = {
  users: [],
  currentUser: null,
  loading: false,
  error: null,
  pagination: {
    currentPage: 1,
    pageSize: 10,
    total: 0
  },
  apiKeys: [],
  permissions: [],
  rolePermissions: {}
}

const mutations = {
  SET_USERS(state, users) {
    state.users = users
  },
  SET_CURRENT_USER(state, user) {
    state.currentUser = user
  },
  SET_LOADING(state, loading) {
    state.loading = loading
  },
  SET_ERROR(state, error) {
    state.error = error
  },
  SET_PAGINATION(state, pagination) {
    state.pagination = { ...state.pagination, ...pagination }
  },
  ADD_USER(state, user) {
    state.users.push(user)
  },
  UPDATE_USER(state, updatedUser) {
    const index = state.users.findIndex(user => user.id === updatedUser.id)
    if (index !== -1) {
      state.users[index] = updatedUser
    }
    // 如果更新的是当前用户，也更新currentUser
    if (state.currentUser && state.currentUser.id === updatedUser.id) {
      state.currentUser = updatedUser
    }
  },
  DELETE_USER(state, userId) {
    state.users = state.users.filter(user => user.id !== userId)
  },
  SET_API_KEYS(state, apiKeys) {
    state.apiKeys = apiKeys
  },
  ADD_API_KEY(state, apiKey) {
    state.apiKeys.push(apiKey)
  },
  UPDATE_API_KEY(state, updatedApiKey) {
    const index = state.apiKeys.findIndex(key => key.id === updatedApiKey.id)
    if (index !== -1) {
      state.apiKeys[index] = updatedApiKey
    }
  },
  DELETE_API_KEY(state, apiKeyId) {
    state.apiKeys = state.apiKeys.filter(key => key.id !== apiKeyId)
  },
  SET_PERMISSIONS(state, permissions) {
    state.permissions = permissions
  },
  SET_ROLE_PERMISSIONS(state, rolePermissions) {
    state.rolePermissions = rolePermissions
  }
}

const actions = {
  // 获取用户列表
  async fetchUsers({ commit, state }, params = {}) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const queryParams = {
        page: params.page || state.pagination.currentPage,
        size: params.size || state.pagination.pageSize,
        ...params
      }
      
      // 过滤掉null或undefined值
      Object.keys(queryParams).forEach(key => {
        if (queryParams[key] === null || queryParams[key] === undefined || queryParams[key] === '') {
          delete queryParams[key]
        }
      })
      
      const response = await api.users.getUsers(queryParams)
      
      commit('SET_USERS', response.data.users || [])
      commit('SET_PAGINATION', {
        total: response.data.total || 0,
        currentPage: queryParams.page,
        pageSize: queryParams.size
      })
      
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取用户列表失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 获取当前用户信息
  async fetchCurrentUser({ commit }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.auth.getCurrentUser()
      commit('SET_CURRENT_USER', response.data)
      // 保存到本地存储
      localStorage.setItem('userInfo', JSON.stringify(response.data))
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取当前用户信息失败')
      // 清除本地存储中的用户信息
      localStorage.removeItem('userInfo')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 创建用户
  async createUser({ commit, dispatch }, userData) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.createUser(userData)
      commit('ADD_USER', response.data)
      // 刷新用户列表
      await dispatch('fetchUsers')
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '创建用户失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 更新用户
  async updateUser({ commit }, { userId, userData }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.updateUser(userId, userData)
      commit('UPDATE_USER', response.data)
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '更新用户失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 删除用户
  async deleteUser({ commit }, userId) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      await api.users.deleteUser(userId)
      commit('DELETE_USER', userId)
    } catch (error) {
      commit('SET_ERROR', error.message || '删除用户失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 切换用户状态
  async toggleUserStatus({ commit }, { userId, isActive }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.updateUser(userId, { isActive })
      commit('UPDATE_USER', response.data)
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '更新用户状态失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 获取用户的API密钥列表
  async fetchApiKeys({ commit }, userId) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.getApiKeys(userId)
      commit('SET_API_KEYS', response.data || [])
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取API密钥列表失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 创建API密钥
  async createApiKey({ commit, dispatch }, { userId, apiKeyData }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.createApiKey(userId, apiKeyData)
      // 刷新API密钥列表
      await dispatch('fetchApiKeys', userId)
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '创建API密钥失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 删除API密钥
  async deleteApiKey({ commit, dispatch }, { userId, apiKeyId }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      await api.users.deleteApiKey(userId, apiKeyId)
      commit('DELETE_API_KEY', apiKeyId)
      // 刷新API密钥列表
      await dispatch('fetchApiKeys', userId)
    } catch (error) {
      commit('SET_ERROR', error.message || '删除API密钥失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 切换API密钥状态
  async toggleApiKeyStatus({ commit, dispatch }, { userId, apiKeyId, isActive }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      await api.users.toggleApiKeyActive(userId, apiKeyId, { isActive })
      // 刷新API密钥列表
      await dispatch('fetchApiKeys', userId)
    } catch (error) {
      commit('SET_ERROR', error.message || '更新API密钥状态失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 获取权限列表
  async fetchPermissions({ commit }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.getPermissions()
      commit('SET_PERMISSIONS', response.data || [])
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取权限列表失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 获取角色权限配置
  async fetchRolePermissions({ commit }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.getRolePermissions()
      commit('SET_ROLE_PERMISSIONS', response.data || {})
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取角色权限配置失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 更新角色权限配置
  async updateRolePermissions({ commit }, { role, permissions }) {
    commit('SET_LOADING', true)
    commit('SET_ERROR', null)
    
    try {
      const response = await api.users.updateRolePermissions(role, { permissions })
      // 更新本地角色权限配置
      commit('SET_ROLE_PERMISSIONS', {
        ...state.rolePermissions,
        [role]: response.data
      })
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '更新角色权限配置失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },
  
  // 登出
  logout({ commit }) {
    // 清除本地存储
    localStorage.removeItem('token')
    localStorage.removeItem('userInfo')
    // 清除状态
    commit('SET_CURRENT_USER', null)
    commit('SET_USERS', [])
    commit('SET_API_KEYS', [])
  }
}

const getters = {
  // 获取所有用户
  allUsers: (state) => state.users,
  
  // 获取当前用户
  currentUser: (state) => state.currentUser,
  
  // 获取加载状态
  loading: (state) => state.loading,
  
  // 获取错误信息
  error: (state) => state.error,
  
  // 获取分页信息
  pagination: (state) => state.pagination,
  
  // 根据ID获取用户
  getUserById: (state) => (userId) => {
    return state.users.find(user => user.id === userId)
  },
  
  // 检查用户是否有权限
  hasPermission: (state) => (permission) => {
    if (!state.currentUser) return false
    // 超级管理员拥有所有权限
    if (state.currentUser.role === 'super_admin') return true
    
    const rolePermissions = state.rolePermissions[state.currentUser.role] || []
    return rolePermissions.includes(permission)
  },
  
  // 检查用户是否为管理员
  isAdmin: (state) => {
    return state.currentUser && 
      (state.currentUser.role === 'super_admin' || state.currentUser.role === 'admin')
  },
  
  // 检查用户是否为超级管理员
  isSuperAdmin: (state) => {
    return state.currentUser && state.currentUser.role === 'super_admin'
  },
  
  // 获取API密钥列表
  apiKeys: (state) => state.apiKeys,
  
  // 获取权限列表
  permissions: (state) => state.permissions,
  
  // 获取角色权限配置
  rolePermissions: (state) => state.rolePermissions
}

export default {
  namespaced: true,
  state,
  mutations,
  actions,
  getters
}