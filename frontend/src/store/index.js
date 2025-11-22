import { createStore } from 'vuex'
import axios from 'axios'
import user from './modules/user'

// 创建store实例
const store = createStore({
  modules: {
    user
  },
  state() {
    return {
      // 用户信息
      userInfo: null,
      // 登录状态
      isLoggedIn: false,
      // 加载状态
      loading: false,
      // 消息提示
      message: {
        show: false,
        type: 'success',
        content: ''
      },
      // 侧边栏状态
      sidebar: {
        collapsed: false
      },
      // 模型列表
      models: [],
      // 视频流列表
      streams: [],
      // 任务列表
      tasks: [],
      // 告警列表
      alerts: [],
      // 推理结果
      inferenceResults: []
    }
  },
  
  mutations: {
    // 设置用户信息
    setUserInfo(state, userInfo) {
      state.userInfo = userInfo
      state.isLoggedIn = !!userInfo
    },
    
    // 登出
    logout(state) {
      state.userInfo = null
      state.isLoggedIn = false
      localStorage.removeItem('token')
      localStorage.removeItem('userInfo')
    },
    
    // 设置加载状态
    setLoading(state, loading) {
      state.loading = loading
    },
    
    // 设置消息提示
    setMessage(state, { show = true, type = 'success', content = '' }) {
      state.message = { show, type, content }
    },
    
    // 切换侧边栏折叠状态
    toggleSidebar(state) {
      state.sidebar.collapsed = !state.sidebar.collapsed
    },
    
    // 设置模型列表
    setModels(state, models) {
      state.models = models
    },
    
    // 添加模型
    addModel(state, model) {
      state.models.push(model)
    },
    
    // 更新模型
    updateModel(state, updatedModel) {
      const index = state.models.findIndex(m => m.id === updatedModel.id)
      if (index !== -1) {
        state.models.splice(index, 1, updatedModel)
      }
    },
    
    // 删除模型
    deleteModel(state, modelId) {
      state.models = state.models.filter(m => m.id !== modelId)
    },
    
    // 设置视频流列表
    setStreams(state, streams) {
      state.streams = streams
    },
    
    // 添加视频流
    addStream(state, stream) {
      state.streams.push(stream)
    },
    
    // 更新视频流
    updateStream(state, updatedStream) {
      const index = state.streams.findIndex(s => s.id === updatedStream.id)
      if (index !== -1) {
        state.streams.splice(index, 1, updatedStream)
      }
    },
    
    // 删除视频流
    deleteStream(state, streamId) {
      state.streams = state.streams.filter(s => s.id !== streamId)
    },
    
    // 设置任务列表
    setTasks(state, tasks) {
      state.tasks = tasks
    },
    
    // 添加任务
    addTask(state, task) {
      state.tasks.push(task)
    },
    
    // 更新任务
    updateTask(state, updatedTask) {
      const index = state.tasks.findIndex(t => t.id === updatedTask.id)
      if (index !== -1) {
        state.tasks.splice(index, 1, updatedTask)
      }
    },
    
    // 删除任务
    deleteTask(state, taskId) {
      state.tasks = state.tasks.filter(t => t.id !== taskId)
    },
    
    // 设置告警列表
    setAlerts(state, alerts) {
      state.alerts = alerts
    },
    
    // 设置推理结果列表
    setInferenceResults(state, results) {
      state.inferenceResults = results
    },
    
    // 添加推理结果
    addInferenceResult(state, result) {
      state.inferenceResults.push(result)
    },
    
    // 清空推理结果
    clearInferenceResults(state) {
      state.inferenceResults = []
    }
  },
  
  actions: {
    // 获取推理结果列表
    async fetchInferenceResults({ commit }, params = {}) {
      try {
        const response = await axios.get('/api/inference/results', { params })
        commit('setInferenceResults', response.data)
        return response.data
      } catch (error) {
        commit('setMessage', {
          type: 'error',
          content: '获取推理结果失败'
        })
        return []
      }
    },
    
    // 登录
    async login({ commit }, { username, password }) {
      try {
        commit('setLoading', true)
        const response = await axios.post('/api/auth/login', { username, password })
        const { access_token, user } = response.data
        
        // 存储token和用户信息
        localStorage.setItem('token', access_token)
        localStorage.setItem('userInfo', JSON.stringify(user))
        
        // 更新store状态
        commit('setUserInfo', user)
        commit('setMessage', {
          type: 'success',
          content: '登录成功'
        })
        
        return { success: true }
      } catch (error) {
        commit('setMessage', {
          type: 'error',
          content: error.response?.data?.detail || '登录失败，请检查用户名和密码'
        })
        return { success: false, error: error.message }
      } finally {
        commit('setLoading', false)
      }
    },
    
    // 登出
    async logout({ commit }) {
      try {
        // 调用后端登出接口
        await axios.post('/api/auth/logout')
      } catch (error) {
        console.error('登出失败:', error)
      } finally {
        commit('logout')
        commit('setMessage', {
          type: 'success',
          content: '已成功登出'
        })
      }
    },
    
    // 获取模型列表
    async fetchModels({ commit }) {
      try {
        const response = await axios.get('/api/models')
        commit('setModels', response.data)
        return response.data
      } catch (error) {
        commit('setMessage', {
          type: 'error',
          content: '获取模型列表失败'
        })
        return []
      }
    },
    
    // 获取视频流列表
    async fetchStreams({ commit }) {
      try {
        const response = await axios.get('/api/streams')
        commit('setStreams', response.data)
        return response.data
      } catch (error) {
        commit('setMessage', {
          type: 'error',
          content: '获取视频流列表失败'
        })
        return []
      }
    },
    
    // 获取任务列表
    async fetchTasks({ commit }, params = {}) {
      try {
        const response = await axios.get('/api/tasks/list', { params })
        commit('setTasks', response.data.items)
        return response.data
      } catch (error) {
        commit('setMessage', {
          type: 'error',
          content: '获取任务列表失败'
        })
        return { items: [], total: 0 }
      }
    },
    
    // 获取告警列表
    async fetchAlerts({ commit }, params = {}) {
      try {
        const response = await axios.get('/api/alerts', { params })
        commit('setAlerts', response.data)
        return response.data
      } catch (error) {
        commit('setMessage', {
          type: 'error',
          content: '获取告警列表失败'
        })
        return []
      }
    }
  },
  
  getters: {
    // 获取用户权限
    userPermissions(state) {
      return state.userInfo?.permissions || []
    },
    
    // 检查是否为管理员
    isAdmin(state) {
      return state.userInfo?.is_admin || false
    },
    
    // 获取正在运行的任务数
    runningTasksCount(state) {
      return state.tasks.filter(task => task.status === 'running').length
    },
    
    // 获取活跃的视频流数
    activeStreamsCount(state) {
      return state.streams.filter(stream => stream.status === 'active').length
    },
    
    // 获取最新的推理结果
    latestInferenceResult(state) {
      return state.inferenceResults.length > 0 
        ? state.inferenceResults[state.inferenceResults.length - 1] 
        : null
    },
    
    // 获取特定视频流的推理结果数
    streamInferenceResultsCount: (state) => (streamId) => {
      return state.inferenceResults.filter(result => result.streamId === streamId).length
    }
  }
})

export default store