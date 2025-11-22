<template>
  <div class="inference-results">
    <!-- 页面标题 -->
    <div class="page-header">
      <el-page-header :title="$t('inferenceResults.title')" :subtitle="$t('inferenceResults.subtitle')" />
    </div>

    <!-- 操作栏 -->
    <el-card shadow="never" class="search-card">
      <el-form :inline="true" :model="searchForm" class="search-form">
        <el-form-item :label="$t('inferenceResults.taskId')">
          <el-input v-model="searchForm.taskId" placeholder="请输入任务ID" />
        </el-form-item>
        <el-form-item :label="$t('inferenceResults.timeRange')">
          <el-date-picker
            v-model="searchForm.timeRange"
            type="datetimerange"
            range-separator="至"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item :label="$t('inferenceResults.minConfidence')">
          <el-slider
            v-model="searchForm.minConfidence"
            :min="0"
            :max="1"
            :step="0.01"
            :format-tooltip="(val) => val.toFixed(2)"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">{{ $t('common.search') }}</el-button>
          <el-button @click="resetSearch">{{ $t('common.reset') }}</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stats-cards">
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-label">{{ $t('inferenceResults.totalResults') }}</div>
            <div class="stat-value">{{ totalResults }}</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-label">{{ $t('inferenceResults.objectDetectionRate') }}</div>
            <div class="stat-value">{{ objectDetectionRate }}%</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-label">{{ $t('inferenceResults.avgObjectsPerInference') }}</div>
            <div class="stat-value">{{ avgObjectsPerInference.toFixed(2) }}</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-label">{{ $t('inferenceResults.avgConfidence') }}</div>
            <div class="stat-value">{{ avgConfidence.toFixed(2) }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表区域 -->
    <el-row :gutter="20" class="charts-container">
      <el-col :xs="24" :lg="12">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <div class="card-header">
              <span>{{ $t('inferenceResults.objectTypeDistribution') }}</span>
              <el-select v-model="chartTimeRange" size="small">
                <el-option :label="$t('inferenceResults.lastHour')" :value="'hour'" />
                <el-option :label="$t('inferenceResults.lastDay')" :value="'day'" />
                <el-option :label="$t('inferenceResults.lastWeek')" :value="'week'" />
              </el-select>
            </div>
          </template>
          <div id="objectTypeChart" class="chart"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="12">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <div class="card-header">
              <span>{{ $t('inferenceResults.inferenceTrend') }}</span>
              <el-select v-model="chartTimeRange" size="small">
                <el-option :label="$t('inferenceResults.lastHour')" :value="'hour'" />
                <el-option :label="$t('inferenceResults.lastDay')" :value="'day'" />
                <el-option :label="$t('inferenceResults.lastWeek')" :value="'week'" />
              </el-select>
            </div>
          </template>
          <div id="inferenceTrendChart" class="chart"></div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 推理结果列表 -->
    <el-card shadow="never" class="results-card">
      <template #header>
        <div class="card-header">
          <span>{{ $t('inferenceResults.resultsList') }}</span>
          <el-button type="primary" size="small" @click="showAdvancedSearch = !showAdvancedSearch">
            {{ $t('inferenceResults.advancedSearch') }}
          </el-button>
        </div>
      </template>

      <!-- 高级搜索面板 -->
      <el-collapse v-model="showAdvancedSearch">
        <el-collapse-item>
          <template #title>
            <span>{{ $t('inferenceResults.advancedSearchOptions') }}</span>
          </template>
          <el-form :inline="true" :model="advancedSearchForm" class="advanced-search-form">
            <el-form-item :label="$t('inferenceResults.objectTypes')">
              <el-select
                v-model="advancedSearchForm.objectTypes"
                multiple
                collapse-tags
                placeholder="请选择对象类型"
                style="width: 200px"
              >
                <el-option
                  v-for="type in availableObjectTypes"
                  :key="type"
                  :label="type"
                  :value="type"
                />
              </el-select>
            </el-form-item>
            <el-form-item :label="$t('inferenceResults.confidenceRange')">
              <el-input-number
                v-model="advancedSearchForm.minConfidence"
                :min="0"
                :max="1"
                :step="0.01"
                placeholder="最小值"
                style="width: 120px"
              />
              <span style="margin: 0 10px">-</span>
              <el-input-number
                v-model="advancedSearchForm.maxConfidence"
                :min="0"
                :max="1"
                :step="0.01"
                placeholder="最大值"
                style="width: 120px"
              />
            </el-form-item>
            <el-form-item :label="$t('inferenceResults.objectCountRange')">
              <el-input-number
                v-model="advancedSearchForm.minObjectCount"
                :min="0"
                :step="1"
                placeholder="最小值"
                style="width: 120px"
              />
              <span style="margin: 0 10px">-</span>
              <el-input-number
                v-model="advancedSearchForm.maxObjectCount"
                :min="0"
                :step="1"
                placeholder="最大值"
                style="width: 120px"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="success" @click="handleAdvancedSearch">{{ $t('common.search') }}</el-button>
              <el-button @click="resetAdvancedSearch">{{ $t('common.reset') }}</el-button>
            </el-form-item>
          </el-form>
        </el-collapse-item>
      </el-collapse>

      <!-- 结果列表 -->
      <el-table :data="resultsList" style="width: 100%" @row-click="handleResultClick">
        <el-table-column prop="id" :label="$t('inferenceResults.id')" width="80" />
        <el-table-column prop="task_id" :label="$t('inferenceResults.taskId')" width="100" />
        <el-table-column prop="frame_id" :label="$t('inferenceResults.frameId')" width="100" />
        <el-table-column :label="$t('inferenceResults.timestamp')" width="180">
          <template #default="scope">
            {{ formatTimestamp(scope.row.timestamp) }}
          </template>
        </el-table-column>
        <el-table-column :label="$t('inferenceResults.thumbnail')" width="120">
          <template #default="scope">
            <el-image
              v-if="getThumbnail(scope.row)"
              :src="getThumbnail(scope.row)"
              :preview-src-list="[getThumbnail(scope.row)]"
              style="width: 60px; height: 60px; cursor: pointer"
              fit="cover"
            />
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="object_count" :label="$t('inferenceResults.objectCount')" width="100" />
        <el-table-column :label="$t('inferenceResults.confidenceScore')" width="120">
          <template #default="scope">
            <el-progress
              v-if="scope.row.confidence_score"
              :percentage="(scope.row.confidence_score * 100).toFixed(0)"
              :format="() => scope.row.confidence_score.toFixed(2)"
              :color="getProgressColor(scope.row.confidence_score)"
              size="small"
            />
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="inference_time_ms" :label="$t('inferenceResults.inferenceTime')" width="120">
          <template #default="scope">
            {{ scope.row.inference_time_ms.toFixed(2) }} ms
          </template>
        </el-table-column>
        <el-table-column :label="$t('common.actions')" width="100">
          <template #default="scope">
            <el-button type="primary" size="small" @click.stop="showResultDetail(scope.row)">
              {{ $t('common.view') }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-container">
        <el-pagination
          v-model:current-page="pagination.currentPage"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          :total="pagination.total"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 推理结果详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="$t('inferenceResults.resultDetail')"
      width="90%"
      destroy-on-close
    >
      <div class="result-detail" v-if="currentResult">
        <!-- 基本信息 -->
        <el-descriptions border :column="{ xs: 1, sm: 2, md: 3, lg: 4 }">
          <el-descriptions-item :label="$t('inferenceResults.id')">{{ currentResult.id }}</el-descriptions-item>
          <el-descriptions-item :label="$t('inferenceResults.taskId')">{{ currentResult.task_id }}</el-descriptions-item>
          <el-descriptions-item :label="$t('inferenceResults.frameId')">{{ currentResult.frame_id }}</el-descriptions-item>
          <el-descriptions-item :label="$t('inferenceResults.timestamp')">{{ formatTimestamp(currentResult.timestamp) }}</el-descriptions-item>
          <el-descriptions-item :label="$t('inferenceResults.objectCount')">{{ currentResult.object_count }}</el-descriptions-item>
          <el-descriptions-item :label="$t('inferenceResults.confidenceScore')">{{ currentResult.confidence_score?.toFixed(2) || '-' }}</el-descriptions-item>
          <el-descriptions-item :label="$t('inferenceResults.inferenceTime')">{{ currentResult.inference_time_ms.toFixed(2) }} ms</el-descriptions-item>
        </el-descriptions>

        <!-- 可视化结果 -->
        <div class="visualizations-section">
          <h3>{{ $t('inferenceResults.visualizations') }}</h3>
          <el-tabs v-if="currentResultVisualizations.length > 0">
            <el-tab-pane
              v-for="viz in currentResultVisualizations"
              :key="viz.id"
              :label="getVisualizationTypeLabel(viz.visualization_type)"
            >
              <el-image
                v-if="viz.full_image_path"
                :src="viz.full_image_path"
                :preview-src-list="[viz.full_image_path]"
                style="width: 100%"
                fit="contain"
              />
              <div v-else class="no-visualization">
                {{ $t('inferenceResults.noVisualization') }}
              </div>
            </el-tab-pane>
          </el-tabs>
          <div v-else class="no-visualizations">
            {{ $t('inferenceResults.noVisualizations') }}
          </div>
        </div>

        <!-- 原始数据 -->
        <div class="raw-data-section">
          <h3>{{ $t('inferenceResults.rawData') }}</h3>
          <el-card shadow="never" class="raw-data-card">
            <pre>{{ JSON.stringify(currentResult.result_data, null, 2) }}</pre>
          </el-card>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script>
import { mapState, mapActions } from 'vuex'
import * as echarts from 'echarts'

export default {
  name: 'InferenceResults',
  data() {
    return {
      // 搜索表单
      searchForm: {
        taskId: '',
        timeRange: null,
        minConfidence: 0
      },
      // 高级搜索表单
      advancedSearchForm: {
        objectTypes: [],
        minConfidence: null,
        maxConfidence: null,
        minObjectCount: null,
        maxObjectCount: null
      },
      showAdvancedSearch: false,
      // 分页信息
      pagination: {
        currentPage: 1,
        pageSize: 10,
        total: 0
      },
      // 结果列表
      resultsList: [],
      // 统计数据
      totalResults: 0,
      objectDetectionRate: 0,
      avgObjectsPerInference: 0,
      avgConfidence: 0,
      // 图表相关
      chartTimeRange: 'hour',
      availableObjectTypes: ['person', 'car', 'bike', 'truck', 'bus'],
      objectTypeChart: null,
      inferenceTrendChart: null,
      // 详情对话框
      detailDialogVisible: false,
      currentResult: null,
      currentResultVisualizations: []
    }
  },
  mounted() {
    this.initCharts()
    this.fetchResults()
    this.fetchTaskStatistics()
  },
  beforeUnmount() {
    // 销毁图表实例
    if (this.objectTypeChart) {
      this.objectTypeChart.dispose()
    }
    if (this.inferenceTrendChart) {
      this.inferenceTrendChart.dispose()
    }
  },
  watch: {
    chartTimeRange() {
      this.updateCharts()
    }
  },
  methods: {
    ...mapActions(['fetchInferenceResults', 'fetchInferenceResultDetail', 'fetchTaskStatistics']),
    
    // 初始化图表
    initCharts() {
      // 初始化对象类型分布图表
      this.objectTypeChart = echarts.init(document.getElementById('objectTypeChart'))
      this.objectTypeChart.setOption({
        tooltip: {
          trigger: 'item',
          formatter: '{a} <br/>{b}: {c} ({d}%)'
        },
        legend: {
          orient: 'vertical',
          left: 10,
          data: this.availableObjectTypes
        },
        series: [
          {
            name: this.$t('inferenceResults.objectType'),
            type: 'pie',
            radius: '50%',
            data: [],
            emphasis: {
              itemStyle: {
                shadowBlur: 10,
                shadowOffsetX: 0,
                shadowColor: 'rgba(0, 0, 0, 0.5)'
              }
            }
          }
        ]
      })

      // 初始化推理趋势图表
      this.inferenceTrendChart = echarts.init(document.getElementById('inferenceTrendChart'))
      this.inferenceTrendChart.setOption({
        tooltip: {
          trigger: 'axis'
        },
        xAxis: {
          type: 'category',
          data: []
        },
        yAxis: {
          type: 'value'
        },
        series: [
          {
            name: this.$t('inferenceResults.inferenceCount'),
            type: 'line',
            smooth: true,
            data: []
          },
          {
            name: this.$t('inferenceResults.objectCount'),
            type: 'line',
            smooth: true,
            data: []
          }
        ]
      })

      // 响应窗口大小变化
      window.addEventListener('resize', this.handleResize)
    },

    // 更新图表
    updateCharts() {
      // 这里应该根据时间范围获取不同的数据并更新图表
      // 为了演示，使用模拟数据
      this.updateObjectTypeChart()
      this.updateInferenceTrendChart()
    },

    // 更新对象类型分布图表
    updateObjectTypeChart() {
      const mockData = [
        { value: 335, name: 'person' },
        { value: 310, name: 'car' },
        { value: 234, name: 'bike' },
        { value: 135, name: 'truck' },
        { value: 1548, name: 'bus' }
      ]
      
      this.objectTypeChart.setOption({
        series: [
          {
            data: mockData
          }
        ]
      })
    },

    // 更新推理趋势图表
    updateInferenceTrendChart() {
      const mockTimes = []
      const mockInferenceCounts = []
      const mockObjectCounts = []
      
      // 生成过去12小时的模拟数据
      for (let i = 11; i >= 0; i--) {
        const time = new Date()
        time.setHours(time.getHours() - i)
        mockTimes.push(`${time.getHours()}:00`)
        mockInferenceCounts.push(Math.floor(Math.random() * 50) + 50)
        mockObjectCounts.push(Math.floor(Math.random() * 200) + 100)
      }
      
      this.inferenceTrendChart.setOption({
        xAxis: {
          data: mockTimes
        },
        series: [
          {
            data: mockInferenceCounts
          },
          {
            data: mockObjectCounts
          }
        ]
      })
    },

    // 窗口大小变化处理
    handleResize() {
      if (this.objectTypeChart) {
        this.objectTypeChart.resize()
      }
      if (this.inferenceTrendChart) {
        this.inferenceTrendChart.resize()
      }
    },

    // 获取缩略图
    getThumbnail(result) {
      // 模拟数据，实际应该从visualizations中获取第一个缩略图
      return `https://picsum.photos/200/150?random=${result.id}`
    },

    // 获取进度条颜色
    getProgressColor(confidence) {
      if (confidence >= 0.8) return '#67c23a'
      if (confidence >= 0.6) return '#e6a23c'
      return '#f56c6c'
    },

    // 格式化时间戳
    formatTimestamp(timestamp) {
      const date = new Date(timestamp * 1000)
      return date.toLocaleString()
    },

    // 获取可视化类型标签
    getVisualizationTypeLabel(type) {
      const labels = {
        'bounding_box': this.$t('inferenceResults.boundingBox'),
        'heatmap': this.$t('inferenceResults.heatmap'),
        'trajectory': this.$t('inferenceResults.trajectory')
      }
      return labels[type] || type
    },

    // 搜索
    handleSearch() {
      this.pagination.currentPage = 1
      this.fetchResults()
    },

    // 重置搜索
    resetSearch() {
      this.searchForm = {
        taskId: '',
        timeRange: null,
        minConfidence: 0
      }
      this.fetchResults()
    },

    // 高级搜索
    handleAdvancedSearch() {
      this.pagination.currentPage = 1
      // 这里应该实现高级搜索逻辑
      this.fetchResults()
    },

    // 重置高级搜索
    resetAdvancedSearch() {
      this.advancedSearchForm = {
        objectTypes: [],
        minConfidence: null,
        maxConfidence: null,
        minObjectCount: null,
        maxObjectCount: null
      }
    },

    // 分页大小变化
    handleSizeChange(size) {
      this.pagination.pageSize = size
      this.fetchResults()
    },

    // 当前页变化
    handleCurrentChange(current) {
      this.pagination.currentPage = current
      this.fetchResults()
    },

    // 行点击
    handleResultClick(row) {
      this.showResultDetail(row)
    },

    // 显示结果详情
    async showResultDetail(result) {
      try {
        // 实际应该调用API获取详细信息
        const detail = await this.fetchInferenceResultDetail(result.id)
        this.currentResult = detail.result
        this.currentResultVisualizations = detail.visualizations || []
        this.detailDialogVisible = true
      } catch (error) {
        this.$message.error(this.$t('common.errorFetchingData'))
      }
    },

    // 获取结果列表
    async fetchResults() {
      try {
        const { taskId, timeRange, minConfidence } = this.searchForm
        const params = {
          skip: (this.pagination.currentPage - 1) * this.pagination.pageSize,
          limit: this.pagination.pageSize,
          task_id: taskId || undefined,
          start_timestamp: timeRange ? timeRange[0].getTime() / 1000 : undefined,
          end_timestamp: timeRange ? timeRange[1].getTime() / 1000 : undefined,
          min_confidence: minConfidence || undefined
        }

        // 实际应该调用API
        // const response = await this.fetchInferenceResults(params)
        // this.resultsList = response.data
        // this.pagination.total = response.total

        // 模拟数据
        this.resultsList = this.generateMockResults()
        this.pagination.total = 200
      } catch (error) {
        this.$message.error(this.$t('common.errorFetchingData'))
      }
    },

    // 获取任务统计
    async fetchTaskStatistics() {
      try {
        // 实际应该调用API
        // const stats = await this.fetchTaskStatistics(this.searchForm.taskId)
        
        // 模拟数据
        this.totalResults = 1542
        this.objectDetectionRate = 87.5
        this.avgObjectsPerInference = 2.78
        this.avgConfidence = 0.85
      } catch (error) {
        this.$message.error(this.$t('common.errorFetchingData'))
      }
    },

    // 生成模拟结果数据
    generateMockResults() {
      const results = []
      const startIdx = (this.pagination.currentPage - 1) * this.pagination.pageSize + 1
      
      for (let i = 0; i < this.pagination.pageSize; i++) {
        const id = startIdx + i
        const now = Date.now() / 1000
        const timestamp = now - i * 60 // 每分钟一条记录
        
        // 随机生成检测结果
        const objectCount = Math.floor(Math.random() * 10)
        const detections = []
        const objectTypes = ['person', 'car', 'bike', 'truck', 'bus']
        
        for (let j = 0; j < objectCount; j++) {
          detections.push({
            class_name: objectTypes[Math.floor(Math.random() * objectTypes.length)],
            confidence: Math.random() * 0.5 + 0.5, // 0.5-1.0的置信度
            bbox: [
              Math.random() * 400,
              Math.random() * 300,
              Math.random() * 400 + 100,
              Math.random() * 300 + 100
            ]
          })
        }
        
        // 计算平均置信度
        let avgConfidence = null
        if (detections.length > 0) {
          const sum = detections.reduce((acc, det) => acc + det.confidence, 0)
          avgConfidence = sum / detections.length
        }
        
        results.push({
          id,
          task_id: 1,
          frame_id: id * 30, // 假设30fps
          timestamp,
          result_data: { detections },
          processed_frame_path: null,
          inference_time_ms: Math.random() * 50 + 10, // 10-60ms
          object_count,
          confidence_score: avgConfidence,
          created_at: new Date(timestamp * 1000),
          updated_at: new Date(timestamp * 1000)
        })
      }
      
      return results
    }
  }
}
</script>

<style scoped>
.inference-results {
  padding: 20px;
}

.page-header {
  margin-bottom: 20px;
}

.search-card {
  margin-bottom: 20px;
}

.search-form {
  display: flex;
  align-items: center;
}

.advanced-search-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  padding: 10px 0;
}

.stats-cards {
  margin-bottom: 20px;
}

.stat-card {
  height: 100%;
}

.stat-content {
  text-align: center;
  padding: 20px 0;
}

.stat-label {
  font-size: 14px;
  color: #606266;
  margin-bottom: 10px;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #303133;
}

.charts-container {
  margin-bottom: 20px;
}

.chart-card {
  height: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chart {
  width: 100%;
  height: 300px;
}

.results-card {
  margin-bottom: 20px;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

.result-detail {
  padding: 20px 0;
}

.visualizations-section,
.raw-data-section {
  margin-top: 30px;
}

.visualizations-section h3,
.raw-data-section h3 {
  margin-bottom: 15px;
  font-size: 16px;
  font-weight: 500;
  color: #303133;
}

.no-visualization,
.no-visualizations {
  text-align: center;
  padding: 40px 0;
  color: #909399;
}

.raw-data-card {
  max-height: 400px;
  overflow: auto;
}

.raw-data-card pre {
  margin: 0;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
  color: #303133;
}
</style>