<template>
  <div class="task-management">
    <el-page-header :title="'任务管理'" :subtitle="'管理视频分析推理任务'" />
    
    <!-- 操作栏 -->
    <el-card class="mb-4">
      <el-row :gutter="20" class="align-items-center">
        <el-col :xs="24" :sm="24" :md="8" :lg="8" :xl="8">
          <el-input
            v-model="searchQuery"
            placeholder="搜索任务名称或视频流ID"
            prefix-icon="el-icon-search"
            clearable
          />
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="taskTypeFilter" placeholder="按类型筛选" clearable>
            <el-option label="实时分析" value="realtime" />
            <el-option label="批量分析" value="batch" />
            <el-option label="定时分析" value="scheduled" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="statusFilter" placeholder="按状态筛选" clearable>
            <el-option label="运行中" value="running" />
            <el-option label="已完成" value="completed" />
            <el-option label="已停止" value="stopped" />
            <el-option label="异常" value="error" />
            <el-option label="等待中" value="pending" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="24" :md="4" :lg="6" :xl="6" class="text-right">
          <el-button type="primary" @click="openCreateTaskDialog">
            <i class="el-icon-plus"></i> 创建任务
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 任务列表 -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>任务列表</span>
          <div class="task-stats">
            <el-tag type="success" class="mr-2">运行中: {{ runningCount }}</el-tag>
            <el-tag type="info" class="mr-2">已完成: {{ completedCount }}</el-tag>
            <el-tag type="warning" class="mr-2">等待中: {{ pendingCount }}</el-tag>
            <el-tag type="danger">异常: {{ errorCount }}</el-tag>
          </div>
        </div>
      </template>
      
      <el-table
        v-loading="loading"
        :data="filteredTasks"
        style="width: 100%"
        border
      >
        <el-table-column prop="id" label="任务ID" width="120" align="center" />
        <el-table-column prop="name" label="任务名称" min-width="180">
          <template #default="scope">
            <div class="task-name">
              <span class="name">{{ scope.row.name }}</span>
              <el-tag v-if="scope.row.is_priority" size="mini" type="warning">优先级</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="type" label="任务类型" width="120" align="center">
          <template #default="scope">
            <el-tag :type="getTaskTypeTag(scope.row.type)">
              {{ getTaskTypeName(scope.row.type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="video_stream_id" label="视频流ID" width="120" align="center" />
        <el-table-column prop="model_id" label="模型ID" width="120" align="center" />
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="scope">
            <div class="status-container">
              <el-badge :value="getStatusIcon(scope.row.status)" class="status-icon" />
              <span>{{ getStatusName(scope.row.status) }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="progress" label="进度" width="150" align="center">
          <template #default="scope">
            <div class="progress-container">
              <el-progress 
                :percentage="scope.row.progress || 0" 
                :stroke-width="6" 
                :show-text="true"
              />
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" align="center">
          <template #default="scope">
            {{ formatDateTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="180" align="center">
          <template #default="scope">
            {{ formatDateTime(scope.row.updated_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right" align="center">
          <template #default="scope">
            <el-button 
              v-if="scope.row.status === 'running'" 
              size="small" 
              @click="stopTask(scope.row)"
              type="danger"
            >
              停止
            </el-button>
            <el-button 
              v-else-if="['completed', 'stopped'].includes(scope.row.status)" 
              size="small" 
              @click="restartTask(scope.row)"
              type="primary"
            >
              重启
            </el-button>
            <el-button size="small" @click="viewTaskDetails(scope.row)">详情</el-button>
            <el-button size="small" @click="deleteTask(scope.row)" type="text" style="color: #f56c6c">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 创建任务对话框 -->
    <el-dialog
      v-model="createDialogVisible"
      title="创建任务"
      width="600px"
    >
      <el-form :model="createForm" :rules="createRules" ref="createFormRef" label-width="100px">
        <el-form-item label="任务名称" prop="name">
          <el-input v-model="createForm.name" placeholder="请输入任务名称" />
        </el-form-item>
        <el-form-item label="任务类型" prop="type">
          <el-select v-model="createForm.type" placeholder="请选择任务类型">
            <el-option label="实时分析" value="realtime" />
            <el-option label="批量分析" value="batch" />
            <el-option label="定时分析" value="scheduled" />
          </el-select>
        </el-form-item>
        <el-form-item label="视频流" prop="video_stream_id">
          <el-select v-model="createForm.video_stream_id" placeholder="请选择视频流">
            <el-option 
              v-for="stream in streams" 
              :key="stream.id" 
              :label="stream.name" 
              :value="stream.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="模型" prop="model_id">
          <el-select v-model="createForm.model_id" placeholder="请选择模型">
            <el-option 
              v-for="model in models" 
              :key="model.id" 
              :label="model.name + ' (v' + model.version + ')'" 
              :value="model.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="分析间隔" prop="interval" v-if="createForm.type !== 'batch'">
          <el-input-number
            v-model="createForm.interval"
            :min="1"
            :step="1"
            placeholder="分析间隔（秒）"
          />
          <span class="form-unit">秒</span>
        </el-form-item>
        <el-form-item label="定时表达式" prop="schedule_expression" v-if="createForm.type === 'scheduled'">
          <el-input v-model="createForm.schedule_expression" placeholder="Cron表达式，如：0 * * * *" />
          <div class="form-tip">格式: 分 时 日 月 周，如 0 * * * * 表示每小时执行一次</div>
        </el-form-item>
        <el-form-item label="开始时间" prop="start_time" v-if="createForm.type === 'batch'">
          <el-date-picker
            v-model="createForm.start_time"
            type="datetime"
            placeholder="选择开始时间"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="结束时间" prop="end_time" v-if="createForm.type === 'batch'">
          <el-date-picker
            v-model="createForm.end_time"
            type="datetime"
            placeholder="选择结束时间"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="createForm.is_priority">优先级任务</el-checkbox>
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="createForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入任务描述"
          />
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCreate">创建</el-button>
      </div>
    </el-dialog>

    <!-- 任务详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="`任务详情 - ${currentTask?.name || ''}`"
      width="800px"
      :close-on-click-modal="false"
    >
      <div v-if="currentTask" class="task-details">
        <!-- 基本信息 -->
        <el-card class="mb-4">
          <template #header>
            <div class="card-header-title">基本信息</div>
          </template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="任务ID">{{ currentTask.id }}</el-descriptions-item>
            <el-descriptions-item label="任务名称">{{ currentTask.name }}</el-descriptions-item>
            <el-descriptions-item label="任务类型">{{ getTaskTypeName(currentTask.type) }}</el-descriptions-item>
            <el-descriptions-item label="状态">{{ getStatusName(currentTask.status) }}</el-descriptions-item>
            <el-descriptions-item label="视频流ID">{{ currentTask.video_stream_id }}</el-descriptions-item>
            <el-descriptions-item label="模型ID">{{ currentTask.model_id }}</el-descriptions-item>
            <el-descriptions-item label="创建时间" :span="2">{{ formatDateTime(currentTask.created_at) }}</el-descriptions-item>
            <el-descriptions-item label="更新时间" :span="2">{{ formatDateTime(currentTask.updated_at) }}</el-descriptions-item>
            <el-descriptions-item label="开始时间" :span="2">{{ currentTask.start_time ? formatDateTime(currentTask.start_time) : '-' }}</el-descriptions-item>
            <el-descriptions-item label="结束时间" :span="2">{{ currentTask.end_time ? formatDateTime(currentTask.end_time) : '-' }}</el-descriptions-item>
            <el-descriptions-item label="描述" :span="2">{{ currentTask.description || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- 执行统计 -->
        <el-card v-if="currentTask.stats" class="mb-4">
          <template #header>
            <div class="card-header-title">执行统计</div>
          </template>
          <el-row :gutter="20">
            <el-col :xs="24" :sm="12" :md="8">
              <div class="stat-card">
                <div class="stat-number">{{ currentTask.stats.total_frames || 0 }}</div>
                <div class="stat-label">处理帧数</div>
              </div>
            </el-col>
            <el-col :xs="24" :sm="12" :md="8">
              <div class="stat-card">
                <div class="stat-number">{{ currentTask.stats.detected_objects || 0 }}</div>
                <div class="stat-label">检测目标数</div>
              </div>
            </el-col>
            <el-col :xs="24" :sm="12" :md="8">
              <div class="stat-card">
                <div class="stat-number">{{ currentTask.stats.average_fps?.toFixed(2) || '0.00' }}</div>
                <div class="stat-label">平均FPS</div>
              </div>
            </el-col>
          </el-row>
        </el-card>

        <!-- 最近检测结果 -->
        <el-card v-if="currentTask.recent_results && currentTask.recent_results.length > 0">
          <template #header>
            <div class="card-header-title">最近检测结果</div>
          </template>
          <el-table :data="currentTask.recent_results" style="width: 100%">
            <el-table-column prop="frame_id" label="帧ID" width="100" align="center" />
            <el-table-column prop="timestamp" label="时间戳" width="180" align="center">
              <template #default="scope">
                {{ formatDateTime(scope.row.timestamp) }}
              </template>
            </el-table-column>
            <el-table-column prop="objects" label="检测目标" min-width="180">
              <template #default="scope">
                <div class="detection-objects">
                  <el-tag 
                    v-for="(obj, index) in scope.row.objects.slice(0, 5)" 
                    :key="index" 
                    class="mr-1 mb-1"
                  >
                    {{ obj.type }} ({{ obj.confidence.toFixed(2) }})
                  </el-tag>
                  <span v-if="scope.row.objects.length > 5" class="more-objects">
                    +{{ scope.row.objects.length - 5 }}
                  </span>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="processing_time" label="处理时间(ms)" width="120" align="center" />
          </el-table>
        </el-card>
      </div>
      <div slot="footer" class="dialog-footer">
        <el-button @click="detailDialogVisible = false">关闭</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script>
import { mapActions, mapState } from 'vuex';

export default {
  name: 'TaskManagement',
  data() {
    return {
      loading: false,
      searchQuery: '',
      taskTypeFilter: '',
      statusFilter: '',
      createDialogVisible: false,
      detailDialogVisible: false,
      currentTask: null,
      createForm: {
        name: '',
        type: 'realtime',
        video_stream_id: '',
        model_id: '',
        interval: 1,
        schedule_expression: '',
        start_time: '',
        end_time: '',
        is_priority: false,
        description: ''
      },
      createRules: {
        name: [{ required: true, message: '请输入任务名称', trigger: 'blur' }],
        type: [{ required: true, message: '请选择任务类型', trigger: 'change' }],
        video_stream_id: [{ required: true, message: '请选择视频流', trigger: 'change' }],
        model_id: [{ required: true, message: '请选择模型', trigger: 'change' }],
        interval: [{ required: true, message: '请输入分析间隔', trigger: 'blur' }],
        schedule_expression: [
          { 
            required: function() { return this.createForm.type === 'scheduled'; }, 
            message: '请输入定时表达式', 
            trigger: 'blur' 
          }
        ],
        start_time: [
          { 
            required: function() { return this.createForm.type === 'batch'; }, 
            message: '请选择开始时间', 
            trigger: 'change' 
          }
        ],
        end_time: [
          { 
            required: function() { return this.createForm.type === 'batch'; }, 
            message: '请选择结束时间', 
            trigger: 'change' 
          }
        ]
      }
    };
  },
  computed: {
    ...mapState(['tasks', 'streams', 'models']),
    filteredTasks() {
      return this.tasks.filter(task => {
        const matchesSearch = task.name.toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                           task.id.toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                           task.video_stream_id.toLowerCase().includes(this.searchQuery.toLowerCase());
        const matchesType = !this.taskTypeFilter || task.type === this.taskTypeFilter;
        const matchesStatus = !this.statusFilter || task.status === this.statusFilter;
        return matchesSearch && matchesType && matchesStatus;
      });
    },
    runningCount() {
      return this.tasks.filter(task => task.status === 'running').length;
    },
    completedCount() {
      return this.tasks.filter(task => task.status === 'completed').length;
    },
    pendingCount() {
      return this.tasks.filter(task => task.status === 'pending').length;
    },
    errorCount() {
      return this.tasks.filter(task => task.status === 'error').length;
    }
  },
  created() {
    this.loadTasks();
    this.loadStreamsAndModels();
  },
  methods: {
    ...mapActions(['fetchTasks', 'fetchStreams', 'fetchModels', 'createTaskAPI', 'stopTaskAPI', 'restartTaskAPI', 'deleteTaskAPI', 'getTaskDetails']),
    
    // 加载任务数据
    async loadTasks() {
      this.loading = true;
      try {
        await this.fetchTasks();
      } catch (error) {
        this.$message.error('加载任务失败');
      } finally {
        this.loading = false;
      }
    },
    
    // 加载视频流和模型数据
    async loadStreamsAndModels() {
      try {
        await Promise.all([
          this.fetchStreams(),
          this.fetchModels()
        ]);
      } catch (error) {
        console.error('加载视频流或模型数据失败');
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
    
    // 获取任务类型标签
    getTaskTypeTag(type) {
      const typeMap = {
        'realtime': 'primary',
        'batch': 'success',
        'scheduled': 'warning'
      };
      return typeMap[type] || 'info';
    },
    
    // 获取任务类型名称
    getTaskTypeName(type) {
      const typeMap = {
        'realtime': '实时分析',
        'batch': '批量分析',
        'scheduled': '定时分析'
      };
      return typeMap[type] || type;
    },
    
    // 获取状态图标
    getStatusIcon(status) {
      const iconMap = {
        'running': 'el-icon-circle-check',
        'completed': 'el-icon-check',
        'stopped': 'el-icon-circle-close',
        'error': 'el-icon-circle-close',
        'pending': 'el-icon-loading'
      };
      return iconMap[status] || 'el-icon-question';
    },
    
    // 获取状态名称
    getStatusName(status) {
      const statusMap = {
        'running': '运行中',
        'completed': '已完成',
        'stopped': '已停止',
        'error': '异常',
        'pending': '等待中'
      };
      return statusMap[status] || status;
    },
    
    // 打开创建任务对话框
    openCreateTaskDialog() {
      this.createForm = {
        name: '',
        type: 'realtime',
        video_stream_id: '',
        model_id: '',
        interval: 1,
        schedule_expression: '',
        start_time: '',
        end_time: '',
        is_priority: false,
        description: ''
      };
      this.$refs.createFormRef && this.$refs.createFormRef.resetFields();
      this.createDialogVisible = true;
    },
    
    // 提交创建
    async submitCreate() {
      this.$refs.createFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            await this.createTaskAPI(this.createForm);
            this.$message.success('任务创建成功');
            this.createDialogVisible = false;
            this.loadTasks();
          } catch (error) {
            this.$message.error('任务创建失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 查看任务详情
    async viewTaskDetails(task) {
      this.loading = true;
      try {
        const details = await this.getTaskDetails(task.id);
        this.currentTask = details;
        this.detailDialogVisible = true;
      } catch (error) {
        this.$message.error('获取任务详情失败');
      } finally {
        this.loading = false;
      }
    },
    
    // 停止任务
    async stopTask(task) {
      this.$confirm(`确定要停止任务「${task.name}」吗？`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }).then(async () => {
        this.loading = true;
        try {
          await this.stopTaskAPI(task.id);
          this.$message.success('任务已停止');
          this.loadTasks();
        } catch (error) {
          this.$message.error('停止任务失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 重启任务
    async restartTask(task) {
      this.$confirm(`确定要重启任务「${task.name}」吗？`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }).then(async () => {
        this.loading = true;
        try {
          await this.restartTaskAPI(task.id);
          this.$message.success('任务已重启');
          this.loadTasks();
        } catch (error) {
          this.$message.error('重启任务失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 删除任务
    async deleteTask(task) {
      this.$confirm(`确定要删除任务「${task.name}」吗？此操作不可恢复。`, '警告', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      }).then(async () => {
        this.loading = true;
        try {
          await this.deleteTaskAPI(task.id);
          this.$message.success('任务已删除');
          this.loadTasks();
        } catch (error) {
          this.$message.error('删除任务失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    }
  }
};
</script>

<style scoped>
.task-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.task-stats {
  display: flex;
  align-items: center;
}

.mr-2 {
  margin-right: 8px;
}

.task-name {
  display: flex;
  align-items: center;
  gap: 8px;
}

.name {
  font-weight: 500;
}

.status-container {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.status-icon {
  vertical-align: middle;
}

.progress-container {
  padding: 4px 0;
}

.form-unit {
  margin-left: 8px;
  color: #909399;
}

.form-tip {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
}

.card-header-title {
  font-weight: 500;
  font-size: 16px;
}

.task-details {
  max-height: 600px;
  overflow-y: auto;
}

.stat-card {
  text-align: center;
  padding: 16px;
  background: #f5f7fa;
  border-radius: 4px;
}

.stat-number {
  font-size: 24px;
  font-weight: 500;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #606266;
  margin-top: 8px;
}

.detection-objects {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.mr-1 {
  margin-right: 4px;
}

.mb-1 {
  margin-bottom: 4px;
}

.more-objects {
  color: #909399;
  font-size: 12px;
}
</style>