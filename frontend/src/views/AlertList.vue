<template>
  <div class="alert-list-container">
    <el-page-header
      :title="$t('alerts.title')"
      :content="$t('alerts.subtitle')"
      @back="handleBack"
    />

    <el-card class="alert-card">
      <!-- 搜索和筛选区域 -->
      <div class="search-filter-section">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-input
              v-model="searchQuery"
              placeholder="" :clearable="true"
              prefix-icon="el-icon-search"
              @input="handleSearch"
            >
              <template #placeholder>{{ $t('alerts.searchPlaceholder') }}</template>
            </el-input>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="alertLevel"
              placeholder="" :clearable="true"
              @change="handleFilter"
            >
              <template #placeholder>{{ $t('alerts.levelFilter') }}</template>
              <el-option :label="$t('alerts.level.HIGH')" :value="'HIGH'" />
              <el-option :label="$t('alerts.level.MEDIUM')" :value="'MEDIUM'" />
              <el-option :label="$t('alerts.level.LOW')" :value="'LOW'" />
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="alertStatus"
              placeholder="" :clearable="true"
              @change="handleFilter"
            >
              <template #placeholder>{{ $t('alerts.statusFilter') }}</template>
              <el-option :label="$t('alerts.status.ACTIVE')" :value="'ACTIVE'" />
              <el-option :label="$t('alerts.status.RESOLVED')" :value="'RESOLVED'" />
              <el-option :label="$t('alerts.status.SUPPRESSED')" :value="'SUPPRESSED'" />
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-date-picker
              v-model="dateRange"
              type="daterange"
              range-separator="-"
              start-placeholder="" 
              end-placeholder=""
              @change="handleDateRangeChange"
            >
              <template #start-placeholder>{{ $t('alerts.startDate') }}</template>
              <template #end-placeholder>{{ $t('alerts.endDate') }}</template>
            </el-date-picker>
          </el-col>
          <el-col :span="6" class="text-right">
            <el-button 
              type="primary" 
              icon="el-icon-refresh" 
              @click="refreshData"
            >
              {{ $t('common.refresh') }}
            </el-button>
            <el-button 
              type="success" 
              icon="el-icon-document"
              @click="exportAlerts"
            >
              {{ $t('common.export') }}
            </el-button>
          </el-col>
        </el-row>
      </div>

      <!-- 告警统计卡片 -->
      <div class="alert-stats-section">
        <el-row :gutter="20">
          <el-col :xs="12" :sm="12" :md="6">
            <el-card class="stat-card total-alerts">
              <div class="stat-content">
                <div class="stat-value">{{ totalAlerts }}</div>
                <div class="stat-label">{{ $t('alerts.totalAlerts') }}</div>
              </div>
              <div class="stat-icon">
                <i class="el-icon-bell"></i>
              </div>
            </el-card>
          </el-col>
          <el-col :xs="12" :sm="12" :md="6">
            <el-card class="stat-card active-alerts">
              <div class="stat-content">
                <div class="stat-value">{{ activeAlerts }}</div>
                <div class="stat-label">{{ $t('alerts.activeAlerts') }}</div>
              </div>
              <div class="stat-icon">
                <i class="el-icon-warning"></i>
              </div>
            </el-card>
          </el-col>
          <el-col :xs="12" :sm="12" :md="6">
            <el-card class="stat-card high-alerts">
              <div class="stat-content">
                <div class="stat-value">{{ highPriorityAlerts }}</div>
                <div class="stat-label">{{ $t('alerts.highPriority') }}</div>
              </div>
              <div class="stat-icon">
                <i class="el-icon-error"></i>
              </div>
            </el-card>
          </el-col>
          <el-col :xs="12" :sm="12" :md="6">
            <el-card class="stat-card resolved-alerts">
              <div class="stat-content">
                <div class="stat-value">{{ resolvedAlerts }}</div>
                <div class="stat-label">{{ $t('alerts.resolvedAlerts') }}</div>
              </div>
              <div class="stat-icon">
                <i class="el-icon-check"></i>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </div>

      <!-- 告警表格 -->
      <div class="alert-table-section">
        <el-table
          ref="alertTable"
          v-loading="loading"
          :data="filteredAlerts"
          style="width: 100%"
          @selection-change="handleSelectionChange"
        >
          <el-table-column type="selection" width="55" />
          
          <el-table-column prop="id" label="" width="80" align="center">
            <template #label>{{ $t('alerts.table.id') }}</template>
          </el-table-column>
          
          <el-table-column prop="title" label="" min-width="200">
            <template #label>{{ $t('alerts.table.title') }}</template>
            <template #default="{ row }">
              <div class="alert-title" @click="showAlertDetail(row)">
                <el-tag 
                  :type="getAlertLevelType(row.level)"
                  size="mini"
                  class="alert-level-tag"
                >
                  {{ $t(`alerts.level.${row.level}`) }}
                </el-tag>
                <span class="title-text">{{ row.title }}</span>
              </div>
            </template>
          </el-table-column>
          
          <el-table-column prop="message" label="" min-width="300">
            <template #label>{{ $t('alerts.table.message') }}</template>
            <template #default="{ row }">
              <div class="alert-message" @click="showAlertDetail(row)">
                {{ truncateText(row.message, 100) }}
              </div>
            </template>
          </el-table-column>
          
          <el-table-column prop="status" label="" width="120" align="center">
            <template #label>{{ $t('alerts.table.status') }}</template>
            <template #default="{ row }">
              <el-tag 
                :type="getAlertStatusType(row.status)"
                size="small"
              >
                {{ $t(`alerts.status.${row.status}`) }}
              </el-tag>
            </template>
          </el-table-column>
          
          <el-table-column prop="created_at" label="" width="180" align="center">
            <template #label>{{ $t('alerts.table.createdAt') }}</template>
            <template #default="{ row }">
              {{ formatDate(row.created_at) }}
            </template>
          </el-table-column>
          
          <el-table-column prop="updated_at" label="" width="180" align="center">
            <template #label>{{ $t('alerts.table.updatedAt') }}</template>
            <template #default="{ row }">
              {{ formatDate(row.updated_at) || '-' }}
            </template>
          </el-table-column>
          
          <el-table-column label="" width="120" fixed="right">
            <template #label>{{ $t('common.actions') }}</template>
            <template #default="{ row }">
              <el-dropdown trigger="click">
                <span class="el-dropdown-link">
                  {{ $t('common.actions') }}
                  <i class="el-icon-arrow-down el-icon--right"></i>
                </span>
                <el-dropdown-menu slot="dropdown">
                  <el-dropdown-item @click="showAlertDetail(row)">
                    {{ $t('alerts.actions.viewDetails') }}
                  </el-dropdown-item>
                  <el-dropdown-item 
                    v-if="row.status === 'ACTIVE'" 
                    @click="resolveAlert(row)"
                  >
                    {{ $t('alerts.actions.resolve') }}
                  </el-dropdown-item>
                  <el-dropdown-item 
                    v-if="row.status === 'RESOLVED'" 
                    @click="reopenAlert(row)"
                  >
                    {{ $t('alerts.actions.reopen') }}
                  </el-dropdown-item>
                  <el-dropdown-item 
                    v-if="row.status === 'ACTIVE'" 
                    @click="suppressAlert(row)"
                  >
                    {{ $t('alerts.actions.suppress') }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </el-dropdown>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 分页组件 -->
      <div class="pagination-section">
        <el-pagination
          background
          layout="prev, pager, next, jumper, ->, total"
          :total="paginatedAlerts.total"
          :page-size="pageSize"
          :current-page.sync="currentPage"
          @current-change="handleCurrentChange"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <!-- 告警详情对话框 -->
    <el-dialog
      :title="alertDetail.title || $t('alerts.detail.title')"
      :visible.sync="showDetailDialog"
      width="80%"
      :close-on-click-modal="false"
    >
      <div class="alert-detail-content">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.id') }}</template>
            {{ alertDetail.id }}
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.title') }}</template>
            {{ alertDetail.title }}
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.message') }}</template>
            <div class="detail-message">{{ alertDetail.message }}</div>
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.level') }}</template>
            <el-tag :type="getAlertLevelType(alertDetail.level)">
              {{ $t(`alerts.level.${alertDetail.level}`) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.status') }}</template>
            <el-tag :type="getAlertStatusType(alertDetail.status)">
              {{ $t(`alerts.status.${alertDetail.status}`) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.createdAt') }}</template>
            {{ formatDateTime(alertDetail.created_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.updatedAt') }}</template>
            {{ formatDateTime(alertDetail.updated_at) || '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.taskId') }}</template>
            <el-tag v-if="alertDetail.task_id" type="info" @click="navigateToTask(alertDetail.task_id)">
              {{ alertDetail.task_id }}
              <i class="el-icon-arrow-right"></i>
            </el-tag>
            <span v-else>-</span>
          </el-descriptions-item>
          <el-descriptions-item label="">
            <template #label>{{ $t('alerts.detail.sourceData') }}</template>
            <div v-if="alertDetail.source_data" class="source-data">
              <pre>{{ JSON.stringify(alertDetail.source_data, null, 2) }}</pre>
            </div>
            <span v-else>-</span>
          </el-descriptions-item>
        </el-descriptions>

        <!-- 通知历史 -->
        <div v-if="alertNotifications.length > 0" class="notifications-section">
          <h4 class="section-title">{{ $t('alerts.detail.notificationHistory') }}</h4>
          <el-table :data="alertNotifications" style="width: 100%">
            <el-table-column prop="method" label="" width="120">
              <template #label>{{ $t('alerts.detail.method') }}</template>
              <template #default="{ row }">
                <el-tag type="primary" size="small">
                  {{ $t(`alerts.notificationMethods.${row.method}`) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="recipient" label="" width="200">
              <template #label>{{ $t('alerts.detail.recipient') }}</template>
              {{ row.recipient }}
            </el-table-column>
            <el-table-column prop="status" label="" width="100" align="center">
              <template #label>{{ $t('alerts.detail.status') }}</template>
              <template #default="{ row }">
                <el-tag :type="row.status === 'SUCCESS' ? 'success' : 'danger'" size="small">
                  {{ $t(`alerts.notificationStatus.${row.status}`) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="" width="180">
              <template #label>{{ $t('alerts.detail.sentAt') }}</template>
              {{ formatDateTime(row.created_at) }}
            </el-table-column>
            <el-table-column prop="message" label="">
              <template #label>{{ $t('alerts.detail.content') }}</template>
              <template #default="{ row }">
                <div class="notification-message">{{ truncateText(row.message, 150) }}</div>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showDetailDialog = false">{{ $t('common.cancel') }}</el-button>
          <el-button 
            v-if="alertDetail.status === 'ACTIVE'" 
            type="primary" 
            @click="resolveAlert(alertDetail)"
          >
            {{ $t('alerts.actions.resolve') }}
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script>
export default {
  name: 'AlertList',
  data() {
    return {
      loading: false,
      alerts: [],
      searchQuery: '',
      alertLevel: '',
      alertStatus: '',
      dateRange: [],
      currentPage: 1,
      pageSize: 10,
      selectedAlerts: [],
      showDetailDialog: false,
      alertDetail: {},
      alertNotifications: []
    }
  },
  computed: {
    // 过滤后的告警列表
    filteredAlerts() {
      let filtered = [...this.alerts]
      
      // 搜索过滤
      if (this.searchQuery) {
        const query = this.searchQuery.toLowerCase()
        filtered = filtered.filter(alert => 
          alert.title.toLowerCase().includes(query) ||
          alert.message.toLowerCase().includes(query) ||
          alert.id.toString().includes(query)
        )
      }
      
      // 级别过滤
      if (this.alertLevel) {
        filtered = filtered.filter(alert => alert.level === this.alertLevel)
      }
      
      // 状态过滤
      if (this.alertStatus) {
        filtered = filtered.filter(alert => alert.status === this.alertStatus)
      }
      
      // 日期范围过滤
      if (this.dateRange && this.dateRange.length === 2) {
        const startDate = new Date(this.dateRange[0])
        const endDate = new Date(this.dateRange[1])
        endDate.setHours(23, 59, 59, 999)
        
        filtered = filtered.filter(alert => {
          const alertDate = new Date(alert.created_at)
          return alertDate >= startDate && alertDate <= endDate
        })
      }
      
      return filtered
    },
    
    // 分页后的告警列表
    paginatedAlerts() {
      const total = this.filteredAlerts.length
      const startIndex = (this.currentPage - 1) * this.pageSize
      const endIndex = startIndex + this.pageSize
      const items = this.filteredAlerts.slice(startIndex, endIndex)
      
      return { total, items }
    },
    
    // 统计数据
    totalAlerts() {
      return this.alerts.length
    },
    
    activeAlerts() {
      return this.alerts.filter(alert => alert.status === 'ACTIVE').length
    },
    
    highPriorityAlerts() {
      return this.alerts.filter(alert => alert.level === 'HIGH').length
    },
    
    resolvedAlerts() {
      return this.alerts.filter(alert => alert.status === 'RESOLVED').length
    }
  },
  created() {
    this.fetchAlerts()
  },
  methods: {
    // 获取告警列表
    async fetchAlerts() {
      this.loading = true
      try {
        // 在实际项目中，这里应该调用API获取告警数据
        // 这里使用模拟数据
        const response = await this.$store.dispatch('alert/fetchAlerts')
        this.alerts = response || []
      } catch (error) {
        this.$message.error(this.$t('common.error.fetchFailed'))
        console.error('Failed to fetch alerts:', error)
      } finally {
        this.loading = false
      }
    },
    
    // 刷新数据
    refreshData() {
      this.currentPage = 1
      this.fetchAlerts()
    },
    
    // 搜索处理
    handleSearch() {
      this.currentPage = 1
    },
    
    // 筛选处理
    handleFilter() {
      this.currentPage = 1
    },
    
    // 日期范围变化
    handleDateRangeChange() {
      this.currentPage = 1
    },
    
    // 分页处理
    handleCurrentChange(currentPage) {
      this.currentPage = currentPage
    },
    
    handleSizeChange(pageSize) {
      this.pageSize = pageSize
      this.currentPage = 1
    },
    
    // 选择告警
    handleSelectionChange(selection) {
      this.selectedAlerts = selection
    },
    
    // 显示告警详情
    async showAlertDetail(alert) {
      this.alertDetail = { ...alert }
      this.showDetailDialog = true
      
      // 获取告警的通知历史
      try {
        // 在实际项目中，这里应该调用API获取通知历史
        // 这里使用模拟数据
        const notifications = await this.$store.dispatch('alert/fetchAlertNotifications', alert.id)
        this.alertNotifications = notifications || []
      } catch (error) {
        console.error('Failed to fetch alert notifications:', error)
        this.alertNotifications = []
      }
    },
    
    // 解决告警
    async resolveAlert(alert) {
      this.$confirm(this.$t('alerts.confirm.resolve'), this.$t('common.confirm'), {
        confirmButtonText: this.$t('common.confirm'),
        cancelButtonText: this.$t('common.cancel'),
        type: 'warning'
      }).then(async () => {
        try {
          // 在实际项目中，这里应该调用API更新告警状态
          await this.$store.dispatch('alert/updateAlertStatus', {
            id: alert.id,
            status: 'RESOLVED'
          })
          
          // 更新本地数据
          const index = this.alerts.findIndex(item => item.id === alert.id)
          if (index !== -1) {
            this.alerts[index].status = 'RESOLVED'
            this.alerts[index].updated_at = new Date().toISOString()
          }
          
          if (this.alertDetail.id === alert.id) {
            this.alertDetail.status = 'RESOLVED'
            this.alertDetail.updated_at = new Date().toISOString()
          }
          
          this.$message.success(this.$t('alerts.messages.resolvedSuccess'))
        } catch (error) {
          this.$message.error(this.$t('common.error.operationFailed'))
          console.error('Failed to resolve alert:', error)
        }
      }).catch(() => {
        // 取消操作
      })
    },
    
    // 重新打开告警
    async reopenAlert(alert) {
      try {
        // 在实际项目中，这里应该调用API更新告警状态
        await this.$store.dispatch('alert/updateAlertStatus', {
          id: alert.id,
          status: 'ACTIVE'
        })
        
        // 更新本地数据
        const index = this.alerts.findIndex(item => item.id === alert.id)
        if (index !== -1) {
          this.alerts[index].status = 'ACTIVE'
          this.alerts[index].updated_at = new Date().toISOString()
        }
        
        this.$message.success(this.$t('alerts.messages.reopenedSuccess'))
      } catch (error) {
        this.$message.error(this.$t('common.error.operationFailed'))
        console.error('Failed to reopen alert:', error)
      }
    },
    
    // 抑制告警
    async suppressAlert(alert) {
      try {
        // 在实际项目中，这里应该调用API更新告警状态
        await this.$store.dispatch('alert/updateAlertStatus', {
          id: alert.id,
          status: 'SUPPRESSED'
        })
        
        // 更新本地数据
        const index = this.alerts.findIndex(item => item.id === alert.id)
        if (index !== -1) {
          this.alerts[index].status = 'SUPPRESSED'
          this.alerts[index].updated_at = new Date().toISOString()
        }
        
        this.$message.success(this.$t('alerts.messages.suppressedSuccess'))
      } catch (error) {
        this.$message.error(this.$t('common.error.operationFailed'))
        console.error('Failed to suppress alert:', error)
      }
    },
    
    // 导出告警
    exportAlerts() {
      // 实现导出功能
      this.$message.info(this.$t('alerts.messages.exporting'))
    },
    
    // 返回上一页
    handleBack() {
      this.$router.back()
    },
    
    // 导航到任务详情
    navigateToTask(taskId) {
      this.$router.push(`/tasks/${taskId}`)
    },
    
    // 辅助方法
    getAlertLevelType(level) {
      switch (level) {
        case 'HIGH':
          return 'danger'
        case 'MEDIUM':
          return 'warning'
        case 'LOW':
          return 'info'
        default:
          return 'info'
      }
    },
    
    getAlertStatusType(status) {
      switch (status) {
        case 'ACTIVE':
          return 'danger'
        case 'RESOLVED':
          return 'success'
        case 'SUPPRESSED':
          return 'info'
        default:
          return 'info'
      }
    },
    
    formatDate(dateString) {
      if (!dateString) return ''
      const date = new Date(dateString)
      return this.$formatDateTime(date, 'YYYY-MM-DD')
    },
    
    formatDateTime(dateString) {
      if (!dateString) return ''
      const date = new Date(dateString)
      return this.$formatDateTime(date, 'YYYY-MM-DD HH:mm:ss')
    },
    
    truncateText(text, maxLength) {
      if (!text || text.length <= maxLength) return text
      return text.substring(0, maxLength) + '...'
    }
  }
}
</script>

<style scoped>
.alert-list-container {
  padding: 20px;
}

.alert-card {
  margin-top: 20px;
}

.search-filter-section {
  margin-bottom: 20px;
}

.alert-stats-section {
  margin-bottom: 20px;
}

.stat-card {
  position: relative;
  overflow: hidden;
}

.stat-content {
  display: inline-block;
}

.stat-value {
  font-size: 24px;
  font-weight: bold;
  line-height: 1;
}

.stat-label {
  font-size: 14px;
  color: #606266;
  margin-top: 5px;
}

.stat-icon {
  position: absolute;
  right: 15px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 32px;
  opacity: 0.2;
}

.total-alerts .stat-value {
  color: #606266;
}

.active-alerts .stat-value {
  color: #f56c6c;
}

.high-alerts .stat-value {
  color: #e6a23c;
}

.resolved-alerts .stat-value {
  color: #67c23a;
}

.alert-table-section {
  margin-bottom: 20px;
}

.alert-title {
  cursor: pointer;
}

.alert-level-tag {
  margin-right: 8px;
}

.title-text {
  font-weight: 500;
}

.alert-message {
  color: #606266;
  cursor: pointer;
  line-height: 1.5;
}

.pagination-section {
  text-align: right;
}

.alert-detail-content {
  max-height: 600px;
  overflow-y: auto;
}

.detail-message {
  line-height: 1.6;
  white-space: pre-wrap;
}

.source-data pre {
  background-color: #f5f7fa;
  padding: 10px;
  border-radius: 4px;
  overflow-x: auto;
  font-size: 12px;
}

.notifications-section {
  margin-top: 30px;
}

.section-title {
  font-size: 16px;
  font-weight: 500;
  margin-bottom: 15px;
}

.notification-message {
  color: #606266;
  line-height: 1.5;
}
</style>