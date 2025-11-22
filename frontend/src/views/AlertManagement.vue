<template>
  <div class="alert-management">
    <el-page-header :title="'告警管理'" :subtitle="'查看和处理系统产生的告警'" />
    
    <!-- 操作栏 -->
    <el-card class="mb-4">
      <el-row :gutter="20" class="align-items-center">
        <el-col :xs="24" :sm="24" :md="8" :lg="8" :xl="8">
          <el-input
            v-model="searchQuery"
            placeholder="搜索告警ID或描述"
            prefix-icon="el-icon-search"
            clearable
          />
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="alertTypeFilter" placeholder="按类型筛选" clearable>
            <el-option label="目标检测" value="object_detection" />
            <el-option label="行为识别" value="action_recognition" />
            <el-option label="异常检测" value="anomaly_detection" />
            <el-option label="系统异常" value="system_error" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="statusFilter" placeholder="按状态筛选" clearable>
            <el-option label="未处理" value="unprocessed" />
            <el-option label="已处理" value="processed" />
            <el-option label="已确认" value="confirmed" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="24" :md="4" :lg="6" :xl="6" class="text-right">
          <el-button type="primary" @click="batchProcess">
            <i class="el-icon-check"></i> 批量处理
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 告警统计卡片 -->
    <el-row :gutter="20" class="mb-4">
      <el-col :xs="24" :sm="12" :md="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-number">{{ totalAlerts }}</div>
            <div class="stat-label">总告警数</div>
          </div>
          <div class="stat-icon el-icon-bell"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :md="6">
        <el-card class="stat-card stat-danger">
          <div class="stat-content">
            <div class="stat-number">{{ unprocessedCount }}</div>
            <div class="stat-label">未处理告警</div>
          </div>
          <div class="stat-icon el-icon-warning"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :md="6">
        <el-card class="stat-card stat-success">
          <div class="stat-content">
            <div class="stat-number">{{ processedCount }}</div>
            <div class="stat-label">已处理告警</div>
          </div>
          <div class="stat-icon el-icon-check"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :md="6">
        <el-card class="stat-card stat-info">
          <div class="stat-content">
            <div class="stat-number">{{ confirmedCount }}</div>
            <div class="stat-label">已确认告警</div>
          </div>
          <div class="stat-icon el-icon-document"></div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 告警列表 -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>告警列表</span>
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="yyyy-MM-dd"
            @change="handleDateRangeChange"
          />
        </div>
      </template>
      
      <el-table
        v-loading="loading"
        :data="filteredAlerts"
        style="width: 100%"
        border
        @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" width="55" />
        <el-table-column prop="id" label="告警ID" width="180" align="center" />
        <el-table-column prop="level" label="告警级别" width="100" align="center">
          <template #default="scope">
            <el-tag :type="getLevelTag(scope.row.level)">
              {{ getLevelName(scope.row.level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="type" label="告警类型" width="120" align="center">
          <template #default="scope">
            <el-tag :type="getAlertTypeTag(scope.row.type)">
              {{ getAlertTypeName(scope.row.type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="告警描述" min-width="300">
          <template #default="scope">
            <div class="alert-description" :class="{ 'unprocessed': scope.row.status === 'unprocessed' }">
              {{ scope.row.description }}
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="task_id" label="关联任务ID" width="180" align="center" />
        <el-table-column prop="video_stream_id" label="视频流ID" width="180" align="center" />
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="scope">
            <el-tag :type="getStatusTag(scope.row.status)">
              {{ getStatusName(scope.row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" align="center">
          <template #default="scope">
            {{ formatDateTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="processed_at" label="处理时间" width="180" align="center">
          <template #default="scope">
            {{ scope.row.processed_at ? formatDateTime(scope.row.processed_at) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right" align="center">
          <template #default="scope">
            <el-button 
              v-if="scope.row.status === 'unprocessed'" 
              size="small" 
              @click="processAlert(scope.row)"
              type="primary"
            >
              处理
            </el-button>
            <el-button 
              v-else-if="scope.row.status === 'processed'" 
              size="small" 
              @click="confirmAlert(scope.row)"
              type="success"
            >
              确认
            </el-button>
            <el-button size="small" @click="viewAlertDetails(scope.row)">详情</el-button>
            <el-button size="small" @click="deleteAlert(scope.row)" type="text" style="color: #f56c6c">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-container">
        <el-pagination
          background
          layout="prev, pager, next, jumper"
          :total="filteredAlerts.length"
          :page-size="pageSize"
          v-model="currentPage"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 告警详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="`告警详情 - ID: ${currentAlert?.id || ''}`"
      width="800px"
      :close-on-click-modal="false"
    >
      <div v-if="currentAlert" class="alert-details">
        <!-- 基本信息 -->
        <el-card class="mb-4">
          <template #header>
            <div class="card-header-title">基本信息</div>
          </template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="告警ID">{{ currentAlert.id }}</el-descriptions-item>
            <el-descriptions-item label="告警级别">
              <el-tag :type="getLevelTag(currentAlert.level)">{{ getLevelName(currentAlert.level) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="告警类型">
              <el-tag :type="getAlertTypeTag(currentAlert.type)">{{ getAlertTypeName(currentAlert.type) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="getStatusTag(currentAlert.status)">{{ getStatusName(currentAlert.status) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="关联任务ID">{{ currentAlert.task_id || '-' }}</el-descriptions-item>
            <el-descriptions-item label="视频流ID">{{ currentAlert.video_stream_id || '-' }}</el-descriptions-item>
            <el-descriptions-item label="创建时间" :span="2">{{ formatDateTime(currentAlert.created_at) }}</el-descriptions-item>
            <el-descriptions-item label="处理时间" :span="2">{{ currentAlert.processed_at ? formatDateTime(currentAlert.processed_at) : '-' }}</el-descriptions-item>
            <el-descriptions-item label="处理人" :span="2">{{ currentAlert.processed_by || '-' }}</el-descriptions-item>
            <el-descriptions-item label="告警描述" :span="2">{{ currentAlert.description }}</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- 告警内容 -->
        <el-card v-if="currentAlert.details" class="mb-4">
          <template #header>
            <div class="card-header-title">告警内容</div>
          </template>
          <div class="alert-content">
            <div v-if="currentAlert.type !== 'system_error'" class="detection-details">
              <h4>检测详情:</h4>
              <div class="detection-objects">
                <el-tag 
                  v-for="(obj, index) in currentAlert.details.objects" 
                  :key="index" 
                  class="mr-1 mb-1"
                  :type="getObjectTypeTag(obj.type)"
                >
                  {{ obj.type }} ({{ (obj.confidence * 100).toFixed(2) }}%)
                </el-tag>
              </div>
              
              <!-- 检测截图 -->
              <div v-if="currentAlert.details.snapshot_url" class="snapshot-container">
                <h4>检测截图:</h4>
                <el-image
                  :src="currentAlert.details.snapshot_url"
                  fit="contain"
                  :preview-src-list="[currentAlert.details.snapshot_url]"
                  style="max-height: 400px; width: 100%"
                >
                  <div slot="error" class="image-slot">
                    <i class="el-icon-picture-outline"></i>
                  </div>
                </el-image>
              </div>
            </div>
            
            <!-- 系统错误详情 -->
            <div v-else-if="currentAlert.type === 'system_error'" class="system-error-details">
              <h4>错误详情:</h4>
              <pre>{{ JSON.stringify(currentAlert.details, null, 2) }}</pre>
            </div>
          </div>
        </el-card>

        <!-- 处理记录 -->
        <el-card v-if="currentAlert.processing_logs && currentAlert.processing_logs.length > 0">
          <template #header>
            <div class="card-header-title">处理记录</div>
          </template>
          <el-timeline>
            <el-timeline-item
              v-for="(log, index) in currentAlert.processing_logs"
              :key="index"
              :timestamp="formatDateTime(log.timestamp)"
              :type="log.type === 'process' ? 'primary' : 'success'"
              :icon="log.type === 'process' ? 'el-icon-check' : 'el-icon-circle-check'"
            >
              <div class="log-content">
                <div class="log-title">{{ getLogTitle(log.type) }}</div>
                <div class="log-operator">操作人: {{ log.operator || '系统' }}</div>
                <div v-if="log.comment" class="log-comment">备注: {{ log.comment }}</div>
              </div>
            </el-timeline-item>
          </el-timeline>
        </el-card>

        <!-- 处理告警表单 -->
        <el-card v-if="currentAlert.status === 'unprocessed'" class="mt-4">
          <template #header>
            <div class="card-header-title">处理告警</div>
          </template>
          <el-form :model="processForm" :rules="processRules" ref="processFormRef" label-width="100px">
            <el-form-item label="处理备注" prop="comment">
              <el-input
                v-model="processForm.comment"
                type="textarea"
                :rows="3"
                placeholder="请输入处理备注"
              />
            </el-form-item>
          </el-form>
        </el-card>
      </div>
      <div slot="footer" class="dialog-footer">
        <el-button @click="detailDialogVisible = false">关闭</el-button>
        <el-button 
          v-if="currentAlert && currentAlert.status === 'unprocessed'" 
          type="primary" 
          @click="submitProcess"
        >
          确认处理
        </el-button>
        <el-button 
          v-if="currentAlert && currentAlert.status === 'processed'" 
          type="success" 
          @click="submitConfirm"
        >
          确认完成
        </el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script>
import { mapActions, mapState } from 'vuex';

export default {
  name: 'AlertManagement',
  data() {
    return {
      loading: false,
      searchQuery: '',
      alertTypeFilter: '',
      statusFilter: '',
      dateRange: [],
      currentPage: 1,
      pageSize: 10,
      selectedAlerts: [],
      detailDialogVisible: false,
      currentAlert: null,
      processForm: {
        comment: ''
      },
      processRules: {
        comment: [{ required: true, message: '请输入处理备注', trigger: 'blur' }]
      }
    };
  },
  computed: {
    ...mapState(['alerts']),
    filteredAlerts() {
      let filtered = this.alerts.filter(alert => {
        const matchesSearch = alert.id.toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                           alert.description.toLowerCase().includes(this.searchQuery.toLowerCase());
        const matchesType = !this.alertTypeFilter || alert.type === this.alertTypeFilter;
        const matchesStatus = !this.statusFilter || alert.status === this.statusFilter;
        
        // 日期范围过滤
        let matchesDate = true;
        if (this.dateRange && this.dateRange.length === 2) {
          const alertDate = new Date(alert.created_at).toISOString().split('T')[0];
          const startDate = this.dateRange[0];
          const endDate = this.dateRange[1];
          matchesDate = alertDate >= startDate && alertDate <= endDate;
        }
        
        return matchesSearch && matchesType && matchesStatus && matchesDate;
      });
      
      // 排序：未处理的告警优先，最新的告警优先
      filtered.sort((a, b) => {
        // 先按状态排序
        if (a.status !== b.status) {
          const statusOrder = { 'unprocessed': 0, 'processed': 1, 'confirmed': 2 };
          return statusOrder[a.status] - statusOrder[b.status];
        }
        // 再按创建时间排序（降序）
        return new Date(b.created_at) - new Date(a.created_at);
      });
      
      return filtered;
    },
    totalAlerts() {
      return this.alerts.length;
    },
    unprocessedCount() {
      return this.alerts.filter(alert => alert.status === 'unprocessed').length;
    },
    processedCount() {
      return this.alerts.filter(alert => alert.status === 'processed').length;
    },
    confirmedCount() {
      return this.alerts.filter(alert => alert.status === 'confirmed').length;
    },
    paginatedAlerts() {
      const startIndex = (this.currentPage - 1) * this.pageSize;
      const endIndex = startIndex + this.pageSize;
      return this.filteredAlerts.slice(startIndex, endIndex);
    }
  },
  created() {
    this.loadAlerts();
  },
  methods: {
    ...mapActions(['fetchAlerts', 'processAlertAPI', 'confirmAlertAPI', 'deleteAlertAPI', 'getAlertDetails']),
    
    // 加载告警数据
    async loadAlerts() {
      this.loading = true;
      try {
        await this.fetchAlerts();
      } catch (error) {
        this.$message.error('加载告警失败');
      } finally {
        this.loading = false;
      }
    },
    
    // 格式化日期时间
    formatDateTime(timestamp) {
      const date = new Date(timestamp);
      return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
      });
    },
    
    // 获取告警级别标签
    getLevelTag(level) {
      const levelMap = {
        'critical': 'danger',
        'high': 'warning',
        'medium': 'info',
        'low': 'success'
      };
      return levelMap[level] || 'info';
    },
    
    // 获取告警级别名称
    getLevelName(level) {
      const levelMap = {
        'critical': '严重',
        'high': '高危',
        'medium': '中危',
        'low': '低危'
      };
      return levelMap[level] || level;
    },
    
    // 获取告警类型标签
    getAlertTypeTag(type) {
      const typeMap = {
        'object_detection': 'primary',
        'action_recognition': 'success',
        'anomaly_detection': 'warning',
        'system_error': 'danger'
      };
      return typeMap[type] || 'info';
    },
    
    // 获取告警类型名称
    getAlertTypeName(type) {
      const typeMap = {
        'object_detection': '目标检测',
        'action_recognition': '行为识别',
        'anomaly_detection': '异常检测',
        'system_error': '系统异常'
      };
      return typeMap[type] || type;
    },
    
    // 获取状态标签
    getStatusTag(status) {
      const statusMap = {
        'unprocessed': 'danger',
        'processed': 'warning',
        'confirmed': 'success'
      };
      return statusMap[status] || 'info';
    },
    
    // 获取状态名称
    getStatusName(status) {
      const statusMap = {
        'unprocessed': '未处理',
        'processed': '已处理',
        'confirmed': '已确认'
      };
      return statusMap[status] || status;
    },
    
    // 获取目标类型标签
    getObjectTypeTag(type) {
      const typeMap = {
        'person': 'primary',
        'vehicle': 'success',
        'object': 'info',
        'anomaly': 'warning',
        'error': 'danger'
      };
      return typeMap[type] || 'info';
    },
    
    // 获取日志标题
    getLogTitle(type) {
      return type === 'process' ? '告警处理' : '告警确认';
    },
    
    // 处理日期范围变化
    handleDateRangeChange() {
      this.currentPage = 1;
    },
    
    // 处理选择变化
    handleSelectionChange(selection) {
      this.selectedAlerts = selection;
    },
    
    // 处理分页变化
    handleCurrentChange(val) {
      this.currentPage = val;
    },
    
    // 批量处理
    async batchProcess() {
      if (this.selectedAlerts.length === 0) {
        this.$message.warning('请选择要处理的告警');
        return;
      }
      
      const unprocessedAlerts = this.selectedAlerts.filter(alert => alert.status === 'unprocessed');
      if (unprocessedAlerts.length === 0) {
        this.$message.warning('只能处理未处理状态的告警');
        return;
      }
      
      this.$prompt('请输入批量处理备注', '批量处理告警', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputPlaceholder: '请输入处理备注',
        inputType: 'textarea',
        inputRows: 3
      }).then(async ({ value }) => {
        this.loading = true;
        try {
          // 实际应用中，应该调用批量处理API
          // 这里模拟逐个处理
          for (const alert of unprocessedAlerts) {
            await this.processAlertAPI({
              id: alert.id,
              comment: value
            });
          }
          this.$message.success('批量处理成功');
          this.loadAlerts();
          this.selectedAlerts = [];
        } catch (error) {
          this.$message.error('批量处理失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 处理单个告警
    async processAlert(alert) {
      await this.viewAlertDetails(alert);
    },
    
    // 查看告警详情
    async viewAlertDetails(alert) {
      this.loading = true;
      try {
        const details = await this.getAlertDetails(alert.id);
        this.currentAlert = details;
        this.processForm = { comment: '' };
        this.detailDialogVisible = true;
      } catch (error) {
        this.$message.error('获取告警详情失败');
      } finally {
        this.loading = false;
      }
    },
    
    // 提交处理
    async submitProcess() {
      this.$refs.processFormRef.validate(async (valid) => {
        if (valid && this.currentAlert) {
          this.loading = true;
          try {
            await this.processAlertAPI({
              id: this.currentAlert.id,
              comment: this.processForm.comment
            });
            this.$message.success('处理成功');
            this.detailDialogVisible = false;
            this.loadAlerts();
          } catch (error) {
            this.$message.error('处理失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 提交确认
    async submitConfirm() {
      if (!this.currentAlert) return;
      
      this.$confirm('确定要确认此告警已完成处理吗？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'info'
      }).then(async () => {
        this.loading = true;
        try {
          await this.confirmAlertAPI(this.currentAlert.id);
          this.$message.success('确认成功');
          this.detailDialogVisible = false;
          this.loadAlerts();
        } catch (error) {
          this.$message.error('确认失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 删除告警
    async deleteAlert(alert) {
      this.$confirm(`确定要删除告警「${alert.id}」吗？此操作不可恢复。`, '警告', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      }).then(async () => {
        this.loading = true;
        try {
          await this.deleteAlertAPI(alert.id);
          this.$message.success('删除成功');
          this.loadAlerts();
        } catch (error) {
          this.$message.error('删除失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    }
  }
};
</script>

<style scoped>
.alert-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.stat-card {
  position: relative;
  overflow: hidden;
  transition: all 0.3s ease;
}

.stat-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 10px 20px rgba(0, 0, 0, 0.1);
}

.stat-content {
  position: relative;
  z-index: 2;
  padding: 20px;
}

.stat-number {
  font-size: 32px;
  font-weight: 500;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #606266;
  margin-top: 8px;
}

.stat-icon {
  position: absolute;
  top: 10px;
  right: 10px;
  font-size: 48px;
  opacity: 0.1;
  color: #303133;
}

.stat-danger .stat-number,
.stat-danger .stat-label {
  color: #f56c6c;
}

.stat-success .stat-number,
.stat-success .stat-label {
  color: #67c23a;
}

.stat-info .stat-number,
.stat-info .stat-label {
  color: #409eff;
}

.alert-description {
  padding: 4px 0;
}

.alert-description.unprocessed {
  font-weight: 500;
  color: #f56c6c;
}

.pagination-container {
  margin-top: 20px;
  text-align: right;
}

.card-header-title {
  font-weight: 500;
  font-size: 16px;
}

.alert-details {
  max-height: 600px;
  overflow-y: auto;
}

.alert-content {
  padding: 10px 0;
}

.detection-details h4,
.system-error-details h4,
.snapshot-container h4 {
  margin-bottom: 12px;
  font-weight: 500;
  color: #303133;
}

.detection-objects {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 16px;
}

.mr-1 {
  margin-right: 4px;
}

.mb-1 {
  margin-bottom: 4px;
}

.snapshot-container {
  margin-top: 16px;
}

.system-error-details pre {
  background: #f5f7fa;
  padding: 12px;
  border-radius: 4px;
  overflow-x: auto;
  color: #606266;
  font-size: 14px;
}

.log-content {
  padding: 8px 0;
}

.log-title {
  font-weight: 500;
  color: #303133;
}

.log-operator,
.log-comment {
  color: #606266;
  font-size: 14px;
  margin-top: 4px;
}
</style>