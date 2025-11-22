<template>
  <div class="dashboard">
    <!-- 页面标题 -->
    <div class="page-header">
      <h1>控制台概览</h1>
      <el-button type="primary" icon="el-icon-refresh" @click="refreshDashboard">刷新数据</el-button>
    </div>
    
    <!-- 统计卡片 -->
    <div class="stats-cards">
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-info">
            <p class="stat-label">活跃视频流</p>
            <h3 class="stat-value">{{ activeStreamsCount }}</h3>
          </div>
          <div class="stat-icon active-stream-icon">
            <el-icon><el-icon-video-camera /></el-icon>
          </div>
        </div>
        <div class="stat-footer">
          <span class="stat-change" :class="{ 'increase': streamChange > 0, 'decrease': streamChange < 0 }">
            <el-icon v-if="streamChange > 0"><el-icon-caret-top /></el-icon>
            <el-icon v-else-if="streamChange < 0"><el-icon-caret-bottom /></el-icon>
            <span>{{ Math.abs(streamChange) }}%</span>
          </span>
          <span class="stat-desc">较昨日</span>
        </div>
      </el-card>
      
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-info">
            <p class="stat-label">运行中任务</p>
            <h3 class="stat-value">{{ runningTasksCount }}</h3>
          </div>
          <div class="stat-icon running-task-icon">
            <el-icon><el-icon-document /></el-icon>
          </div>
        </div>
        <div class="stat-footer">
          <span class="stat-change" :class="{ 'increase': taskChange > 0, 'decrease': taskChange < 0 }">
            <el-icon v-if="taskChange > 0"><el-icon-caret-top /></el-icon>
            <el-icon v-else-if="taskChange < 0"><el-icon-caret-bottom /></el-icon>
            <span>{{ Math.abs(taskChange) }}%</span>
          </span>
          <span class="stat-desc">较昨日</span>
        </div>
      </el-card>
      
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-info">
            <p class="stat-label">已部署模型</p>
            <h3 class="stat-value">{{ deployedModelsCount }}</h3>
          </div>
          <div class="stat-icon model-icon">
            <el-icon><el-icon-s-operation /></el-icon>
          </div>
        </div>
        <div class="stat-footer">
          <span class="stat-change" :class="{ 'increase': modelChange > 0, 'decrease': modelChange < 0 }">
            <el-icon v-if="modelChange > 0"><el-icon-caret-top /></el-icon>
            <el-icon v-else-if="modelChange < 0"><el-icon-caret-bottom /></el-icon>
            <span>{{ Math.abs(modelChange) }}%</span>
          </span>
          <span class="stat-desc">较昨日</span>
        </div>
      </el-card>
      
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-info">
            <p class="stat-label">未处理告警</p>
            <h3 class="stat-value">{{ unhandledAlertsCount }}</h3>
          </div>
          <div class="stat-icon alert-icon">
            <el-icon><el-icon-warning /></el-icon>
          </div>
        </div>
        <div class="stat-footer">
          <span class="stat-change" :class="{ 'increase': alertChange > 0, 'decrease': alertChange < 0 }">
            <el-icon v-if="alertChange > 0"><el-icon-caret-top /></el-icon>
            <el-icon v-else-if="alertChange < 0"><el-icon-caret-bottom /></el-icon>
            <span>{{ Math.abs(alertChange) }}%</span>
          </span>
          <span class="stat-desc">较昨日</span>
        </div>
      </el-card>
    </div>
    
    <!-- 图表区域 -->
    <div class="charts-container">
      <!-- 任务完成趋势图 -->
      <el-card class="chart-card">
        <template #header>
          <div class="card-header">
            <span>任务完成趋势</span>
            <el-select v-model="chartTimeRange" size="small" @change="updateCharts">
              <el-option label="近7天" value="7d" />
              <el-option label="近30天" value="30d" />
              <el-option label="近90天" value="90d" />
            </el-select>
          </div>
        </template>
        <div class="chart-content">
          <v-chart :option="taskTrendOption" autoresize />
        </div>
      </el-card>
      
      <!-- 系统资源使用率 -->
      <el-card class="chart-card">
        <template #header>
          <div class="card-header">
            <span>系统资源使用率</span>
            <el-button type="text" size="small" @click="refreshSystemMetrics">刷新</el-button>
          </div>
        </template>
        <div class="chart-content">
          <v-chart :option="resourceUsageOption" autoresize />
        </div>
      </el-card>
    </div>
    
    <!-- 最近活动 -->
    <div class="recent-activities">
      <el-card>
        <template #header>
          <div class="card-header">
            <span>最近活动</span>
            <el-button type="text" size="small" @click="viewAllActivities">查看全部</el-button>
          </div>
        </template>
        <el-timeline>
          <el-timeline-item
            v-for="activity in recentActivities"
            :key="activity.id"
            :timestamp="formatTime(activity.time)"
            :type="getActivityType(activity.type)"
            :icon="getActivityIcon(activity.type)"
          >
            <div class="activity-content">
              <h4 class="activity-title">{{ activity.title }}</h4>
              <p class="activity-desc">{{ activity.description }}</p>
              <div class="activity-meta">
                <el-tag size="small" :type="getActivityType(activity.type)">{{ activity.category }}</el-tag>
                <span class="activity-user">{{ activity.user }} 操作</span>
              </div>
            </div>
          </el-timeline-item>
        </el-timeline>
      </el-card>
    </div>
  </div>
</template>

<script>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { useStore } from 'vuex'
import { useRouter } from 'vue-router'
import { VChart } from 'vue-echarts'
import * as echarts from 'echarts'

export default {
  name: 'Dashboard',
  components: {
    VChart
  },
  setup() {
    const router = useRouter()
    const store = useStore()
    const chartTimeRange = ref('7d')
    let metricsInterval = null
    
    // 统计数据
    const activeStreamsCount = ref(5)
    const runningTasksCount = ref(3)
    const deployedModelsCount = ref(8)
    const unhandledAlertsCount = ref(2)
    
    // 变化百分比
    const streamChange = ref(12)
    const taskChange = ref(-5)
    const modelChange = ref(20)
    const alertChange = ref(5)
    
    // 最近活动
    const recentActivities = ref([
      {
        id: 1,
        title: '模型部署成功',
        description: 'YOLOv8 目标检测模型已成功部署并可用',
        type: 'success',
        category: '模型',
        user: 'admin',
        time: new Date(Date.now() - 1000 * 60 * 30).toISOString()
      },
      {
        id: 2,
        title: '视频流异常',
        description: '摄像头 #001 连接断开，请检查设备状态',
        type: 'danger',
        category: '告警',
        user: 'system',
        time: new Date(Date.now() - 1000 * 60 * 60 * 2).toISOString()
      },
      {
        id: 3,
        title: '任务完成',
        description: '批量推理任务 ID-2024 已成功完成',
        type: 'info',
        category: '任务',
        user: 'system',
        time: new Date(Date.now() - 1000 * 60 * 60 * 5).toISOString()
      },
      {
        id: 4,
        title: '新用户登录',
        description: '用户 user123 首次登录系统',
        type: 'warning',
        category: '安全',
        user: 'user123',
        time: new Date(Date.now() - 1000 * 60 * 60 * 8).toISOString()
      }
    ])
    
    // 任务趋势图配置
    const taskTrendOption = reactive({
      tooltip: {
        trigger: 'axis',
        axisPointer: {
          type: 'shadow'
        }
      },
      legend: {
        data: ['成功', '失败', '运行中']
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: ['1月', '2月', '3月', '4月', '5月', '6月', '7月']
      },
      yAxis: {
        type: 'value'
      },
      series: [
        {
          name: '成功',
          type: 'bar',
          stack: 'total',
          itemStyle: {
            color: '#67c23a'
          },
          emphasis: {
            focus: 'series'
          },
          data: [120, 132, 101, 134, 90, 230, 210]
        },
        {
          name: '失败',
          type: 'bar',
          stack: 'total',
          itemStyle: {
            color: '#f56c6c'
          },
          emphasis: {
            focus: 'series'
          },
          data: [20, 32, 21, 14, 10, 30, 20]
        },
        {
          name: '运行中',
          type: 'bar',
          stack: 'total',
          itemStyle: {
            color: '#409eff'
          },
          emphasis: {
            focus: 'series'
          },
          data: [10, 20, 15, 30, 25, 15, 25]
        }
      ]
    })
    
    // 资源使用率图表配置
    const resourceUsageOption = reactive({
      tooltip: {
        trigger: 'item'
      },
      legend: {
        orient: 'vertical',
        left: 'left',
        top: 'center'
      },
      series: [
        {
          name: 'CPU使用率',
          type: 'gauge',
          radius: '45%',
          center: ['50%', '30%'],
          detail: {
            formatter: '{value}%'
          },
          data: [{ value: 65 }],
          axisLine: {
            lineStyle: {
              width: 20,
              color: [
                [0.3, '#67c23a'],
                [0.7, '#e6a23c'],
                [1, '#f56c6c']
              ]
            }
          }
        },
        {
          name: '内存使用率',
          type: 'gauge',
          radius: '45%',
          center: ['50%', '80%'],
          detail: {
            formatter: '{value}%'
          },
          data: [{ value: 80 }],
          axisLine: {
            lineStyle: {
              width: 20,
              color: [
                [0.3, '#67c23a'],
                [0.7, '#e6a23c'],
                [1, '#f56c6c']
              ]
            }
          }
        }
      ]
    })
    
    // 获取活动类型对应的颜色
    const getActivityType = (type) => {
      const typeMap = {
        success: 'success',
        danger: 'danger',
        info: 'info',
        warning: 'warning'
      }
      return typeMap[type] || 'info'
    }
    
    // 获取活动图标
    const getActivityIcon = (type) => {
      const iconMap = {
        success: 'el-icon-check',
        danger: 'el-icon-close',
        info: 'el-icon-info',
        warning: 'el-icon-warning'
      }
      return iconMap[type] || 'el-icon-info'
    }
    
    // 格式化时间
    const formatTime = (timeStr) => {
      const date = new Date(timeStr)
      const now = new Date()
      const diff = now - date
      
      if (diff < 60000) {
        return '刚刚'
      } else if (diff < 3600000) {
        return Math.floor(diff / 60000) + '分钟前'
      } else if (diff < 86400000) {
        return Math.floor(diff / 3600000) + '小时前'
      } else {
        return date.toLocaleDateString()
      }
    }
    
    // 刷新仪表盘数据
    const refreshDashboard = async () => {
      try {
        // 获取模型列表
        await store.dispatch('fetchModels')
        // 获取视频流列表
        await store.dispatch('fetchStreams')
        // 获取任务列表
        await store.dispatch('fetchTasks')
        // 获取告警列表
        await store.dispatch('fetchAlerts')
        
        // 更新统计数据
        updateStats()
      } catch (error) {
        console.error('刷新仪表盘失败:', error)
      }
    }
    
    // 更新统计数据
    const updateStats = () => {
      // 这里可以根据实际获取的数据更新统计信息
      // 目前使用模拟数据
    }
    
    // 更新图表
    const updateCharts = () => {
      // 根据时间范围更新图表数据
      console.log('更新图表时间范围:', chartTimeRange.value)
      // 这里可以实现根据时间范围更新图表数据的逻辑
    }
    
    // 刷新系统指标
    const refreshSystemMetrics = () => {
      // 模拟更新系统资源使用率
      resourceUsageOption.series[0].data[0].value = Math.floor(Math.random() * 100)
      resourceUsageOption.series[1].data[0].value = Math.floor(Math.random() * 100)
    }
    
    // 查看所有活动
    const viewAllActivities = () => {
      // 实现查看所有活动的逻辑
      console.log('查看所有活动')
    }
    
    // 定期更新系统指标
    const startMetricsUpdate = () => {
      metricsInterval = setInterval(() => {
        refreshSystemMetrics()
      }, 30000) // 每30秒更新一次
    }
    
    // 组件挂载时
    onMounted(() => {
      refreshDashboard()
      startMetricsUpdate()
    })
    
    // 组件卸载时
    onUnmounted(() => {
      if (metricsInterval) {
        clearInterval(metricsInterval)
      }
    })
    
    return {
      chartTimeRange,
      activeStreamsCount,
      runningTasksCount,
      deployedModelsCount,
      unhandledAlertsCount,
      streamChange,
      taskChange,
      modelChange,
      alertChange,
      recentActivities,
      taskTrendOption,
      resourceUsageOption,
      getActivityType,
      getActivityIcon,
      formatTime,
      refreshDashboard,
      updateCharts,
      refreshSystemMetrics,
      viewAllActivities
    }
  }
}
</script>

<style scoped>
.dashboard {
  height: 100%;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h1 {
  font-size: 24px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

/* 统计卡片样式 */
.stats-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 20px;
  margin-bottom: 20px;
}

.stat-card {
  transition: transform 0.3s ease;
}

.stat-card:hover {
  transform: translateY(-5px);
}

.stat-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.stat-info {
  flex: 1;
}

.stat-label {
  font-size: 14px;
  color: #606266;
  margin: 0 0 8px 0;
}

.stat-value {
  font-size: 28px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

.stat-icon {
  width: 50px;
  height: 50px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
}

.active-stream-icon {
  background-color: rgba(103, 194, 58, 0.1);
  color: #67c23a;
}

.running-task-icon {
  background-color: rgba(64, 158, 255, 0.1);
  color: #409eff;
}

.model-icon {
  background-color: rgba(230, 162, 60, 0.1);
  color: #e6a23c;
}

.alert-icon {
  background-color: rgba(245, 108, 108, 0.1);
  color: #f56c6c;
}

.stat-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 16px;
  border-top: 1px solid #ebeef5;
}

.stat-change {
  font-size: 12px;
  font-weight: 500;
}

.stat-change.increase {
  color: #67c23a;
}

.stat-change.decrease {
  color: #f56c6c;
}

.stat-desc {
  font-size: 12px;
  color: #909399;
}

/* 图表容器 */
.charts-container {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 20px;
}

.chart-card {
  height: 300px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chart-content {
  height: calc(100% - 50px);
}

/* 最近活动 */
.recent-activities {
  margin-bottom: 20px;
}

.activity-content {
  padding: 10px;
}

.activity-title {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
  margin: 0 0 8px 0;
}

.activity-desc {
  font-size: 13px;
  color: #606266;
  margin: 0 0 12px 0;
}

.activity-meta {
  display: flex;
  align-items: center;
  gap: 10px;
}

.activity-user {
  font-size: 12px;
  color: #909399;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .stats-cards {
    grid-template-columns: 1fr;
  }
  
  .charts-container {
    grid-template-columns: 1fr;
  }
  
  .chart-card {
    height: 250px;
  }
}
</style>