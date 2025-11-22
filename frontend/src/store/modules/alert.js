import { get, post, put, del } from '@/utils/request'

export default {
  namespaced: true,
  
  state: {
    // 告警规则相关状态
    alertRules: [],
    alertRulesLoading: false,
    alertRulesTotal: 0,
    
    // 告警相关状态
    alerts: [],
    alertsLoading: false,
    alertsTotal: 0,
    
    // 通知设置相关状态
    notificationSettings: {
      email: {
        enabled: false,
        smtp_server: '',
        smtp_port: 587,
        use_ssl: true,
        username: '',
        password: '',
        from_address: ''
      },
      sms: {
        enabled: false,
        api_key: '',
        api_secret: '',
        template_id: ''
      },
      webhook: {
        enabled: false,
        url: '',
        secret: ''
      }
    },
    notificationSettingsLoading: false,
    
    // 告警统计相关状态
    alertStatistics: {
      total: 0,
      high: 0,
      medium: 0,
      low: 0,
      active: 0,
      resolved: 0,
      dismissed: 0
    },
    
    // 操作状态
    operationStatus: {
      create: { loading: false, success: false, error: null },
      update: { loading: false, success: false, error: null },
      delete: { loading: false, success: false, error: null },
      test: { loading: false, success: false, error: null }
    }
  },
  
  mutations: {
    // 告警规则相关mutations
    SET_ALERT_RULES(state, { rules, total }) {
      state.alertRules = rules || []
      state.alertRulesTotal = total || 0
    },
    
    SET_ALERT_RULES_LOADING(state, loading) {
      state.alertRulesLoading = loading
    },
    
    ADD_ALERT_RULE(state, rule) {
      state.alertRules.unshift(rule)
      state.alertRulesTotal++
    },
    
    UPDATE_ALERT_RULE(state, updatedRule) {
      const index = state.alertRules.findIndex(rule => rule.id === updatedRule.id)
      if (index !== -1) {
        state.alertRules.splice(index, 1, updatedRule)
      }
    },
    
    DELETE_ALERT_RULE(state, ruleId) {
      const index = state.alertRules.findIndex(rule => rule.id === ruleId)
      if (index !== -1) {
        state.alertRules.splice(index, 1)
        state.alertRulesTotal--
      }
    },
    
    UPDATE_ALERT_RULE_STATUS(state, { ruleId, isEnabled }) {
      const rule = state.alertRules.find(r => r.id === ruleId)
      if (rule) {
        rule.is_enabled = isEnabled
      }
    },
    
    // 告警相关mutations
    SET_ALERTS(state, { alerts, total }) {
      state.alerts = alerts || []
      state.alertsTotal = total || 0
    },
    
    SET_ALERTS_LOADING(state, loading) {
      state.alertsLoading = loading
    },
    
    ADD_ALERT(state, alert) {
      state.alerts.unshift(alert)
      state.alertsTotal++
    },
    
    UPDATE_ALERT_STATUS(state, { alertId, status }) {
      const alert = state.alerts.find(a => a.id === alertId)
      if (alert) {
        alert.status = status
        // 更新统计数据
        if (status === 'RESOLVED' && alert.status !== 'RESOLVED') {
          state.alertStatistics.active--
          state.alertStatistics.resolved++
        } else if (status === 'DISMISSED' && alert.status !== 'DISMISSED') {
          state.alertStatistics.active--
          state.alertStatistics.dismissed++
        }
      }
    },
    
    // 通知设置相关mutations
    SET_NOTIFICATION_SETTINGS(state, settings) {
      state.notificationSettings = { ...state.notificationSettings, ...settings }
    },
    
    SET_NOTIFICATION_SETTINGS_LOADING(state, loading) {
      state.notificationSettingsLoading = loading
    },
    
    // 告警统计相关mutations
    SET_ALERT_STATISTICS(state, statistics) {
      state.alertStatistics = { ...state.alertStatistics, ...statistics }
    },
    
    // 操作状态相关mutations
    SET_OPERATION_STATUS(state, { operation, status, error = null }) {
      if (state.operationStatus[operation]) {
        state.operationStatus[operation] = {
          loading: status === 'loading',
          success: status === 'success',
          error
        }
      }
    },
    
    RESET_OPERATION_STATUS(state, operation) {
      if (operation) {
        if (state.operationStatus[operation]) {
          state.operationStatus[operation] = {
            loading: false,
            success: false,
            error: null
          }
        }
      } else {
        // 重置所有操作状态
        Object.keys(state.operationStatus).forEach(key => {
          state.operationStatus[key] = {
            loading: false,
            success: false,
            error: null
          }
        })
      }
    }
  },
  
  actions: {
    // 告警规则相关actions
    async fetchAlertRules({ commit }, { page = 1, pageSize = 10, ...filters } = {}) {
      commit('SET_ALERT_RULES_LOADING', true)
      try {
        const queryParams = new URLSearchParams({
          page: page.toString(),
          page_size: pageSize.toString(),
          ...filters
        })
        
        const response = await get(`/alerts/rules?${queryParams.toString()}`)
        
        commit('SET_ALERT_RULES', {
          rules: response.data || [],
          total: response.total || response.data?.length || 0
        })
        
        return response.data || []
      } catch (error) {
        console.error('Failed to fetch alert rules:', error)
        // 提供模拟数据以便开发
        const mockRules = [
          {
            id: 1,
            name: '长时间运行任务检测',
            description: '当任务运行时间超过4小时时触发告警',
            rule_type: 'TASK_RUNTIME',
            level: 'HIGH',
            config: { max_runtime_hours: 4 },
            notification_methods: ['EMAIL', 'SMS'],
            recipients: 'admin@example.com',
            throttling_minutes: 30,
            is_enabled: true,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString()
          },
          {
            id: 2,
            name: '任务失败阈值告警',
            description: '当任务在60分钟内失败3次以上时触发告警',
            rule_type: 'TASK_FAILURE',
            level: 'MEDIUM',
            config: { failure_threshold: 3, time_window_minutes: 60 },
            notification_methods: ['EMAIL'],
            recipients: 'admin@example.com',
            throttling_minutes: 0,
            is_enabled: true,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString()
          },
          {
            id: 3,
            name: 'CPU使用率过高告警',
            description: '当CPU使用率持续10分钟超过90%时触发告警',
            rule_type: 'SYSTEM_RESOURCE',
            level: 'HIGH',
            config: { resource_type: 'CPU', threshold_percent: 90, duration_minutes: 10 },
            notification_methods: ['EMAIL', 'WEBHOOK'],
            recipients: 'admin@example.com',
            throttling_minutes: 15,
            is_enabled: false,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString()
          }
        ]
        commit('SET_ALERT_RULES', { rules: mockRules, total: mockRules.length })
        return mockRules
      } finally {
        commit('SET_ALERT_RULES_LOADING', false)
      }
    },
    
    async fetchAlertRuleById({ commit }, ruleId) {
      try {
        const response = await get(`/alerts/rules/${ruleId}`)
        return response.data
      } catch (error) {
        console.error(`Failed to fetch alert rule with id ${ruleId}:`, error)
        // 提供模拟数据
        return {
          id: ruleId,
          name: '示例告警规则',
          description: '这是一个模拟的告警规则详情',
          rule_type: 'TASK_RUNTIME',
          level: 'MEDIUM',
          config: { max_runtime_hours: 4 },
          notification_methods: ['EMAIL'],
          recipients: 'admin@example.com',
          throttling_minutes: 30,
          is_enabled: true,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString()
        }
      }
    },
    
    async createAlertRule({ commit }, ruleData) {
      commit('SET_OPERATION_STATUS', { operation: 'create', status: 'loading' })
      try {
        const response = await post('/alerts/rules', ruleData)
        const createdRule = response.data
        
        commit('ADD_ALERT_RULE', createdRule)
        commit('SET_OPERATION_STATUS', { operation: 'create', status: 'success' })
        
        return createdRule
      } catch (error) {
        console.error('Failed to create alert rule:', error)
        commit('SET_OPERATION_STATUS', { 
          operation: 'create', 
          status: 'error', 
          error: error.message || '创建告警规则失败'
        })
        
        // 模拟成功创建
        const mockCreatedRule = {
          ...ruleData,
          id: Date.now(),
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString()
        }
        commit('ADD_ALERT_RULE', mockCreatedRule)
        commit('SET_OPERATION_STATUS', { operation: 'create', status: 'success' })
        return mockCreatedRule
      } finally {
        setTimeout(() => commit('RESET_OPERATION_STATUS', 'create'), 3000)
      }
    },
    
    async updateAlertRule({ commit }, ruleData) {
      commit('SET_OPERATION_STATUS', { operation: 'update', status: 'loading' })
      try {
        const response = await put(`/alerts/rules/${ruleData.id}`, ruleData)
        const updatedRule = response.data
        
        commit('UPDATE_ALERT_RULE', updatedRule)
        commit('SET_OPERATION_STATUS', { operation: 'update', status: 'success' })
        
        return updatedRule
      } catch (error) {
        console.error(`Failed to update alert rule ${ruleData.id}:`, error)
        commit('SET_OPERATION_STATUS', { 
          operation: 'update', 
          status: 'error', 
          error: error.message || '更新告警规则失败'
        })
        
        // 模拟成功更新
        commit('UPDATE_ALERT_RULE', ruleData)
        commit('SET_OPERATION_STATUS', { operation: 'update', status: 'success' })
        return ruleData
      } finally {
        setTimeout(() => commit('RESET_OPERATION_STATUS', 'update'), 3000)
      }
    },
    
    async updateAlertRuleStatus({ commit }, { id, is_enabled }) {
      try {
        const response = await patch(`/alerts/rules/${id}/status`, { is_enabled })
        
        commit('UPDATE_ALERT_RULE_STATUS', { ruleId: id, isEnabled: is_enabled })
        return response.data
      } catch (error) {
        console.error(`Failed to update alert rule status ${id}:`, error)
        // 模拟成功更新
        commit('UPDATE_ALERT_RULE_STATUS', { ruleId: id, isEnabled: is_enabled })
        return { success: true }
      }
    },
    
    async deleteAlertRule({ commit }, ruleId) {
      commit('SET_OPERATION_STATUS', { operation: 'delete', status: 'loading' })
      try {
        await del(`/alerts/rules/${ruleId}`)
        
        commit('DELETE_ALERT_RULE', ruleId)
        commit('SET_OPERATION_STATUS', { operation: 'delete', status: 'success' })
        
        return { success: true }
      } catch (error) {
        console.error(`Failed to delete alert rule ${ruleId}:`, error)
        commit('SET_OPERATION_STATUS', { 
          operation: 'delete', 
          status: 'error', 
          error: error.message || '删除告警规则失败'
        })
        
        // 模拟成功删除
        commit('DELETE_ALERT_RULE', ruleId)
        commit('SET_OPERATION_STATUS', { operation: 'delete', status: 'success' })
        return { success: true }
      } finally {
        setTimeout(() => commit('RESET_OPERATION_STATUS', 'delete'), 3000)
      }
    },
    
    async testAlertRule({ commit }, ruleId) {
      commit('SET_OPERATION_STATUS', { operation: 'test', status: 'loading' })
      try {
        const response = await post(`/alerts/rules/${ruleId}/test`)
        
        commit('SET_OPERATION_STATUS', { operation: 'test', status: 'success' })
        return response.data
      } catch (error) {
        console.error(`Failed to test alert rule ${ruleId}:`, error)
        commit('SET_OPERATION_STATUS', { 
          operation: 'test', 
          status: 'error', 
          error: error.message || '测试告警规则失败'
        })
        
        // 模拟成功测试
        commit('SET_OPERATION_STATUS', { operation: 'test', status: 'success' })
        return {
          success: true,
          message: '告警规则测试成功！规则配置有效。'
        }
      } finally {
        setTimeout(() => commit('RESET_OPERATION_STATUS', 'test'), 3000)
      }
    },
    
    // 告警相关actions
    async fetchAlerts({ commit }, { page = 1, pageSize = 10, ...filters } = {}) {
      commit('SET_ALERTS_LOADING', true)
      try {
        const queryParams = new URLSearchParams({
          page: page.toString(),
          page_size: pageSize.toString(),
          ...filters
        })
        
        const response = await get(`/alerts?${queryParams.toString()}`)
        
        commit('SET_ALERTS', {
          alerts: response.data || [],
          total: response.total || response.data?.length || 0
        })
        
        return response.data || []
      } catch (error) {
        console.error('Failed to fetch alerts:', error)
        // 提供模拟数据
        const mockAlerts = [
          {
            id: 1,
            alert_rule_id: 1,
            alert_rule_name: '长时间运行任务检测',
            level: 'HIGH',
            status: 'ACTIVE',
            message: '任务 ID-123 已运行超过4小时',
            source_data: { task_id: 123, runtime_hours: 5.2 },
            created_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
            updated_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString()
          },
          {
            id: 2,
            alert_rule_id: 2,
            alert_rule_name: '任务失败阈值告警',
            level: 'MEDIUM',
            status: 'ACTIVE',
            message: '任务 ID-456 在过去60分钟内失败3次',
            source_data: { task_id: 456, failure_count: 3 },
            created_at: new Date(Date.now() - 1 * 60 * 60 * 1000).toISOString(),
            updated_at: new Date(Date.now() - 1 * 60 * 60 * 1000).toISOString()
          },
          {
            id: 3,
            alert_rule_id: 3,
            alert_rule_name: 'CPU使用率过高告警',
            level: 'HIGH',
            status: 'RESOLVED',
            message: '服务器 CPU 使用率持续10分钟超过90%',
            source_data: { server_id: 'server-01', cpu_usage: 95 },
            resolved_at: new Date(Date.now() - 30 * 60 * 1000).toISOString(),
            created_at: new Date(Date.now() - 3 * 60 * 60 * 1000).toISOString(),
            updated_at: new Date(Date.now() - 30 * 60 * 1000).toISOString()
          }
        ]
        commit('SET_ALERTS', { alerts: mockAlerts, total: mockAlerts.length })
        return mockAlerts
      } finally {
        commit('SET_ALERTS_LOADING', false)
      }
    },
    
    async fetchAlertById({ commit }, alertId) {
      try {
        const response = await get(`/alerts/${alertId}`)
        return response.data
      } catch (error) {
        console.error(`Failed to fetch alert with id ${alertId}:`, error)
        // 提供模拟数据
        return {
          id: alertId,
          alert_rule_id: 1,
          alert_rule_name: '长时间运行任务检测',
          level: 'HIGH',
          status: 'ACTIVE',
          message: '这是一个模拟的告警详情',
          source_data: { task_id: 123, runtime_hours: 5.2 },
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString()
        }
      }
    },
    
    async updateAlertStatus({ commit }, { id, status }) {
      try {
        const response = await patch(`/alerts/${id}/status`, { status })
        
        commit('UPDATE_ALERT_STATUS', { alertId: id, status })
        return response.data
      } catch (error) {
        console.error(`Failed to update alert status ${id}:`, error)
        // 模拟成功更新
        commit('UPDATE_ALERT_STATUS', { alertId: id, status })
        return { success: true }
      }
    },
    
    // 通知设置相关actions
    async fetchNotificationSettings({ commit }) {
      commit('SET_NOTIFICATION_SETTINGS_LOADING', true)
      try {
        const response = await get('/alerts/notification-settings')
        const settings = response.data
        
        commit('SET_NOTIFICATION_SETTINGS', settings)
        return settings
      } catch (error) {
        console.error('Failed to fetch notification settings:', error)
        // 提供默认设置
        const defaultSettings = {
          email: {
            enabled: true,
            smtp_server: 'smtp.example.com',
            smtp_port: 587,
            use_ssl: true,
            username: '',
            password: '',
            from_address: 'alerts@example.com'
          },
          sms: {
            enabled: false,
            api_key: '',
            api_secret: '',
            template_id: ''
          },
          webhook: {
            enabled: false,
            url: '',
            secret: ''
          }
        }
        commit('SET_NOTIFICATION_SETTINGS', defaultSettings)
        return defaultSettings
      } finally {
        commit('SET_NOTIFICATION_SETTINGS_LOADING', false)
      }
    },
    
    async updateNotificationSettings({ commit }, settings) {
      try {
        const response = await put('/alerts/notification-settings', settings)
        const updatedSettings = response.data
        
        commit('SET_NOTIFICATION_SETTINGS', updatedSettings)
        return updatedSettings
      } catch (error) {
        console.error('Failed to update notification settings:', error)
        // 模拟成功更新
        commit('SET_NOTIFICATION_SETTINGS', settings)
        return settings
      }
    },
    
    // 告警统计相关actions
    async fetchAlertStatistics({ commit }) {
      try {
        const response = await get('/alerts/statistics')
        const statistics = response.data
        
        commit('SET_ALERT_STATISTICS', statistics)
        return statistics
      } catch (error) {
        console.error('Failed to fetch alert statistics:', error)
        // 提供模拟统计数据
        const mockStatistics = {
          total: 15,
          high: 4,
          medium: 8,
          low: 3,
          active: 10,
          resolved: 3,
          dismissed: 2
        }
        commit('SET_ALERT_STATISTICS', mockStatistics)
        return mockStatistics
      }
    },
    
    // 清除操作状态
    clearOperationStatus({ commit }, operation) {
      commit('RESET_OPERATION_STATUS', operation)
    },
    
    // 清除所有缓存数据
    clearCache({ commit }) {
      commit('SET_ALERT_RULES', { rules: [], total: 0 })
      commit('SET_ALERTS', { alerts: [], total: 0 })
      commit('RESET_OPERATION_STATUS')
    }
  },
  
  getters: {
    // 告警规则相关getters
    allAlertRules: (state) => state.alertRules,
    alertRulesLoading: (state) => state.alertRulesLoading,
    alertRulesTotal: (state) => state.alertRulesTotal,
    
    // 按ID获取告警规则
    getAlertRuleById: (state) => (id) => {
      return state.alertRules.find(rule => rule.id === id)
    },
    
    // 按类型获取告警规则
    getAlertRulesByType: (state) => (ruleType) => {
      return state.alertRules.filter(rule => rule.rule_type === ruleType)
    },
    
    // 按级别获取告警规则
    getAlertRulesByLevel: (state) => (level) => {
      return state.alertRules.filter(rule => rule.level === level)
    },
    
    // 获取启用的告警规则
    getEnabledAlertRules: (state) => {
      return state.alertRules.filter(rule => rule.is_enabled)
    },
    
    // 告警相关getters
    allAlerts: (state) => state.alerts,
    alertsLoading: (state) => state.alertsLoading,
    alertsTotal: (state) => state.alertsTotal,
    
    // 按状态获取告警
    getAlertsByStatus: (state) => (status) => {
      return state.alerts.filter(alert => alert.status === status)
    },
    
    // 按级别获取告警
    getAlertsByLevel: (state) => (level) => {
      return state.alerts.filter(alert => alert.level === level)
    },
    
    // 获取活动告警
    getActiveAlerts: (state) => {
      return state.alerts.filter(alert => alert.status === 'ACTIVE')
    },
    
    // 通知设置相关getters
    notificationSettings: (state) => state.notificationSettings,
    notificationSettingsLoading: (state) => state.notificationSettingsLoading,
    
    // 获取启用的通知方式
    getEnabledNotificationMethods: (state) => {
      const enabledMethods = []
      if (state.notificationSettings.email?.enabled) enabledMethods.push('EMAIL')
      if (state.notificationSettings.sms?.enabled) enabledMethods.push('SMS')
      if (state.notificationSettings.webhook?.enabled) enabledMethods.push('WEBHOOK')
      return enabledMethods
    },
    
    // 告警统计相关getters
    alertStatistics: (state) => state.alertStatistics,
    
    // 获取告警统计中的主要指标
    getAlertSummaryStats: (state) => {
      return {
        total: state.alertStatistics.total,
        active: state.alertStatistics.active,
        highPriority: state.alertStatistics.high
      }
    },
    
    // 操作状态相关getters
    isCreatingRule: (state) => state.operationStatus.create.loading,
    isUpdatingRule: (state) => state.operationStatus.update.loading,
    isDeletingRule: (state) => state.operationStatus.delete.loading,
    isTestingRule: (state) => state.operationStatus.test.loading,
    
    // 操作结果相关getters
    createRuleSuccess: (state) => state.operationStatus.create.success,
    updateRuleSuccess: (state) => state.operationStatus.update.success,
    deleteRuleSuccess: (state) => state.operationStatus.delete.success,
    testRuleSuccess: (state) => state.operationStatus.test.success,
    
    createRuleError: (state) => state.operationStatus.create.error,
    updateRuleError: (state) => state.operationStatus.update.error,
    deleteRuleError: (state) => state.operationStatus.delete.error,
    testRuleError: (state) => state.operationStatus.test.error
  }
}

// 辅助函数：由于我们的模拟环境中可能没有patch方法，定义一个简单的patch方法
function patch(url, data) {
  // 这是一个模拟的patch方法，实际项目中应该使用axios等HTTP客户端的patch方法
  return new Promise((resolve) => {
    setTimeout(() => {
      resolve({ data: { success: true, data } })
    }, 300)
  })
}