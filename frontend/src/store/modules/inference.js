import axios from '@/axios'

const state = {
  // 推理结果列表
  results: [],
  // 正在加载
  loading: false,
  // 错误信息
  error: null,
  // 分页信息
  pagination: {
    currentPage: 1,
    pageSize: 10,
    total: 0
  },
  // 推理结果详情
  currentResult: null,
  // 统计数据
  statistics: {
    totalResults: 0,
    objectDetectionRate: 0,
    avgObjectsPerInference: 0,
    avgConfidence: 0
  },
  // 聚合数据
  aggregations: [],
  // 可视化数据
  visualizations: []
}

const mutations = {
  // 设置加载状态
  SET_LOADING(state, loading) {
    state.loading = loading
  },

  // 设置错误信息
  SET_ERROR(state, error) {
    state.error = error
  },

  // 设置推理结果列表
  SET_RESULTS(state, results) {
    state.results = results
  },

  // 设置分页信息
  SET_PAGINATION(state, pagination) {
    state.pagination = { ...state.pagination, ...pagination }
  },

  // 设置当前推理结果详情
  SET_CURRENT_RESULT(state, result) {
    state.currentResult = result
  },

  // 设置统计数据
  SET_STATISTICS(state, statistics) {
    state.statistics = statistics
  },

  // 设置聚合数据
  SET_AGGREGATIONS(state, aggregations) {
    state.aggregations = aggregations
  },

  // 设置可视化数据
  SET_VISUALIZATIONS(state, visualizations) {
    state.visualizations = visualizations
  },

  // 添加推理结果
  ADD_RESULT(state, result) {
    state.results.unshift(result)
    state.statistics.totalResults++
  },

  // 清空推理结果
  CLEAR_RESULTS(state) {
    state.results = []
    state.currentResult = null
    state.visualizations = []
    state.error = null
  }
}

const actions = {
  // 获取推理结果列表
  async fetchInferenceResults({ commit, state }, params = {}) {
    try {
      commit('SET_LOADING', true)
      commit('SET_ERROR', null)
      
      const requestParams = {
        skip: ((params.currentPage || state.pagination.currentPage) - 1) * (params.pageSize || state.pagination.pageSize),
        limit: params.pageSize || state.pagination.pageSize,
        ...params
      }

      const response = await axios.get('/api/inference-results', { params: requestParams })
      
      commit('SET_RESULTS', response.data.data)
      commit('SET_PAGINATION', {
        currentPage: params.currentPage || 1,
        pageSize: params.pageSize || state.pagination.pageSize,
        total: response.data.total
      })
      
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取推理结果失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },

  // 搜索推理结果
  async searchInferenceResults({ dispatch }, searchParams = {}) {
    return dispatch('fetchInferenceResults', searchParams)
  },

  // 获取推理结果详情
  async fetchInferenceResultDetail({ commit }, resultId) {
    try {
      commit('SET_LOADING', true)
      commit('SET_ERROR', null)
      
      const response = await axios.get(`/api/inference-results/${resultId}`)
      const result = response.data
      
      commit('SET_CURRENT_RESULT', result.result)
      commit('SET_VISUALIZATIONS', result.visualizations || [])
      
      return result
    } catch (error) {
      commit('SET_ERROR', error.message || '获取推理结果详情失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },

  // 获取任务统计信息
  async fetchTaskStatistics({ commit }, taskId = null) {
    try {
      commit('SET_LOADING', true)
      commit('SET_ERROR', null)
      
      const params = taskId ? { task_id: taskId } : {}
      const response = await axios.get('/api/inference-results/statistics', { params })
      
      commit('SET_STATISTICS', response.data)
      
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取任务统计失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },

  // 获取聚合数据
  async fetchAggregations({ commit }, params = {}) {
    try {
      commit('SET_LOADING', true)
      commit('SET_ERROR', null)
      
      const response = await axios.get('/api/inference-results/aggregations', { params })
      
      commit('SET_AGGREGATIONS', response.data)
      
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '获取聚合数据失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },

  // 清理过期结果
  async cleanOldResults({ commit }, days = 7) {
    try {
      commit('SET_LOADING', true)
      commit('SET_ERROR', null)
      
      const response = await axios.delete('/api/inference-results/clean', {
        params: { days }
      })
      
      return response.data
    } catch (error) {
      commit('SET_ERROR', error.message || '清理过期结果失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },

  // 清空所有推理结果
  async clearAllResults({ commit }) {
    try {
      commit('SET_LOADING', true)
      commit('SET_ERROR', null)
      
      await axios.delete('/api/inference-results')
      commit('CLEAR_RESULTS')
      
      return { success: true }
    } catch (error) {
      commit('SET_ERROR', error.message || '清空结果失败')
      throw error
    } finally {
      commit('SET_LOADING', false)
    }
  },

  // 实时更新推理结果（用于WebSocket或轮询）
  updateRealtimeResult({ commit }, result) {
    commit('ADD_RESULT', result)
  }
}

const getters = {
  // 获取结果列表
  resultsList: state => state.results,
  
  // 获取加载状态
  isLoading: state => state.loading,
  
  // 获取错误信息
  error: state => state.error,
  
  // 获取分页信息
  pagination: state => state.pagination,
  
  // 获取当前结果
  currentResult: state => state.currentResult,
  
  // 获取统计数据
  statistics: state => state.statistics,
  
  // 获取聚合数据
  aggregations: state => state.aggregations,
  
  // 获取可视化数据
  visualizations: state => state.visualizations,
  
  // 获取特定任务的结果数量
  taskResultsCount: state => taskId => {
    return state.results.filter(result => result.task_id === taskId).length
  },
  
  // 获取特定流的结果数量
  streamResultsCount: state => streamId => {
    return state.results.filter(result => result.stream_id === streamId).length
  },
  
  // 获取最新的推理结果
  latestResult: state => {
    return state.results.length > 0 ? state.results[0] : null
  },
  
  // 获取高置信度结果（> 0.8）
  highConfidenceResults: state => {
    return state.results.filter(result => result.confidence_score > 0.8)
  },
  
  // 获取按置信度排序的结果
  resultsByConfidence: state => {
    return [...state.results].sort((a, b) => {
      return (b.confidence_score || 0) - (a.confidence_score || 0)
    })
  }
}

export default {
  namespaced: true,
  state,
  mutations,
  actions,
  getters
}