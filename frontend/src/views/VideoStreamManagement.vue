<template>
  <div class="video-stream-management">
    <el-page-header :title="'视频流管理'" :subtitle="'管理接入的视频流源'" />
    
    <!-- 操作栏 -->
    <el-card class="mb-4">
      <el-row :gutter="20" class="align-items-center">
        <el-col :xs="24" :sm="24" :md="8" :lg="8" :xl="8">
          <el-input
            v-model="searchQuery"
            placeholder="搜索视频流名称或URL"
            prefix-icon="el-icon-search"
            clearable
          />
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="streamTypeFilter" placeholder="按类型筛选" clearable>
            <el-option label="RTSP" value="rtsp" />
            <el-option label="RTMP" value="rtmp" />
            <el-option label="HTTP-FLV" value="http-flv" />
            <el-option label="HLS" value="hls" />
            <el-option label="本地视频" value="local" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="statusFilter" placeholder="按状态筛选" clearable>
            <el-option label="在线" value="online" />
            <el-option label="离线" value="offline" />
            <el-option label="异常" value="error" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="24" :md="4" :lg="6" :xl="6" class="text-right">
          <el-button type="primary" @click="openAddStreamDialog">
            <i class="el-icon-plus"></i> 添加视频流
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 视频流列表 -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>视频流列表</span>
          <span class="stream-count">共 {{ filteredStreams.length }} 个视频流</span>
        </div>
      </template>
      
      <el-table
        v-loading="loading"
        :data="filteredStreams"
        style="width: 100%"
        border
      >
        <el-table-column type="selection" width="55" />
        <el-table-column prop="id" label="ID" width="80" align="center" />
        <el-table-column prop="name" label="视频流名称" min-width="180">
          <template #default="scope">
            <div class="stream-name">
              <span class="name">{{ scope.row.name }}</span>
              <el-tag v-if="scope.row.is_default" size="mini" type="success">默认</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="type" label="类型" width="100" align="center">
          <template #default="scope">
            <el-tag :type="getStreamTypeTag(scope.row.type)">
              {{ scope.row.type.toUpperCase() }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="url" label="源地址" min-width="200" show-overflow-tooltip />
        <el-table-column prop="resolution" label="分辨率" width="120" align="center">
          <template #default="scope">
            {{ scope.row.resolution || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="fps" label="FPS" width="80" align="center">
          <template #default="scope">
            {{ scope.row.fps || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="scope">
            <div class="status-container">
              <el-badge :value="getStatusIcon(scope.row.status)" class="status-icon" />
              <span>{{ getStatusName(scope.row.status) }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" align="center">
          <template #default="scope">
            {{ formatDateTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="last_online" label="最后在线" width="180" align="center">
          <template #default="scope">
            {{ scope.row.last_online ? formatDateTime(scope.row.last_online) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right" align="center">
          <template #default="scope">
            <el-button size="small" @click="viewStream(scope.row)">
              <i class="el-icon-video-camera"></i> 预览
            </el-button>
            <el-button size="small" @click="editStream(scope.row)">编辑</el-button>
            <el-button size="small" @click="deleteStream(scope.row)" type="text" style="color: #f56c6c">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 添加视频流对话框 -->
    <el-dialog
      v-model="addDialogVisible"
      title="添加视频流"
      width="600px"
    >
      <el-form :model="addForm" :rules="formRules" ref="addFormRef" label-width="100px">
        <el-form-item label="视频流名称" prop="name">
          <el-input v-model="addForm.name" placeholder="请输入视频流名称" />
        </el-form-item>
        <el-form-item label="视频流类型" prop="type">
          <el-select v-model="addForm.type" placeholder="请选择视频流类型">
            <el-option label="RTSP" value="rtsp" />
            <el-option label="RTMP" value="rtmp" />
            <el-option label="HTTP-FLV" value="http-flv" />
            <el-option label="HLS" value="hls" />
            <el-option label="本地视频" value="local" />
          </el-select>
        </el-form-item>
        <el-form-item label="源地址" prop="url">
          <el-input v-model="addForm.url" placeholder="请输入视频流URL或本地路径" />
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="addForm.username" placeholder="可选，如需要认证" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="addForm.password" type="password" placeholder="可选，如需要认证" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="addForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入视频流描述"
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="addForm.auto_start">自动启动</el-checkbox>
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="addForm.is_default">设为默认视频流</el-checkbox>
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="addDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitAdd">添加</el-button>
      </div>
    </el-dialog>

    <!-- 编辑视频流对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      title="编辑视频流"
      width="600px"
    >
      <el-form :model="editForm" :rules="formRules" ref="editFormRef" label-width="100px">
        <el-form-item label="视频流名称" prop="name">
          <el-input v-model="editForm.name" placeholder="请输入视频流名称" />
        </el-form-item>
        <el-form-item label="视频流类型" prop="type">
          <el-select v-model="editForm.type" placeholder="请选择视频流类型" disabled>
            <el-option label="RTSP" value="rtsp" />
            <el-option label="RTMP" value="rtmp" />
            <el-option label="HTTP-FLV" value="http-flv" />
            <el-option label="HLS" value="hls" />
            <el-option label="本地视频" value="local" />
          </el-select>
        </el-form-item>
        <el-form-item label="源地址" prop="url">
          <el-input v-model="editForm.url" placeholder="请输入视频流URL或本地路径" />
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="editForm.username" placeholder="可选，如需要认证" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="editForm.password" type="password" placeholder="可选，如需要认证" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入视频流描述"
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="editForm.auto_start">自动启动</el-checkbox>
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="editForm.is_default">设为默认视频流</el-checkbox>
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEdit">保存</el-button>
      </div>
    </el-dialog>

    <!-- 视频预览对话框 -->
    <el-dialog
      v-model="previewDialogVisible"
      :title="`视频预览 - ${previewStream?.name || ''}`"
      width="800px"
      :close-on-click-modal="false"
    >
      <div class="preview-container">
        <div v-if="previewStream && previewStream.status === 'online'" class="video-preview">
          <video ref="videoPlayer" controls autoplay width="100%" height="auto">
            <source :src="getPreviewUrl(previewStream)" :type="getPreviewType(previewStream.type)" />
            您的浏览器不支持视频播放。
          </video>
        </div>
        <div v-else class="offline-placeholder">
          <el-empty description="视频流当前不可用" />
          <p v-if="previewStream && previewStream.status === 'offline'" class="offline-tip">
            视频流当前处于离线状态，请检查源地址是否正确或重新启动视频流。
          </p>
          <p v-if="previewStream && previewStream.status === 'error'" class="error-tip">
            视频流出现错误，请检查配置或联系管理员。
          </p>
        </div>
        
        <!-- 视频流信息 -->
        <div v-if="previewStream" class="stream-info mt-4">
          <h3>视频流信息</h3>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="ID">{{ previewStream.id }}</el-descriptions-item>
            <el-descriptions-item label="类型">{{ previewStream.type.toUpperCase() }}</el-descriptions-item>
            <el-descriptions-item label="分辨率" :span="2">{{ previewStream.resolution || '-' }}</el-descriptions-item>
            <el-descriptions-item label="FPS">{{ previewStream.fps || '-' }}</el-descriptions-item>
            <el-descriptions-item label="状态">{{ getStatusName(previewStream.status) }}</el-descriptions-item>
            <el-descriptions-item label="创建时间" :span="2">{{ formatDateTime(previewStream.created_at) }}</el-descriptions-item>
            <el-descriptions-item label="最后在线" :span="2">
              {{ previewStream.last_online ? formatDateTime(previewStream.last_online) : '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="描述" :span="2">{{ previewStream.description || '-' }}</el-descriptions-item>
          </el-descriptions>
        </div>
      </div>
      <div slot="footer" class="dialog-footer">
        <el-button @click="previewDialogVisible = false">关闭</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script>
import { mapActions } from 'vuex';

export default {
  name: 'VideoStreamManagement',
  data() {
    return {
      loading: false,
      searchQuery: '',
      streamTypeFilter: '',
      statusFilter: '',
      addDialogVisible: false,
      editDialogVisible: false,
      previewDialogVisible: false,
      currentStreamId: null,
      previewStream: null,
      addForm: {
        name: '',
        type: '',
        url: '',
        username: '',
        password: '',
        description: '',
        auto_start: true,
        is_default: false
      },
      editForm: {
        name: '',
        type: '',
        url: '',
        username: '',
        password: '',
        description: '',
        auto_start: true,
        is_default: false
      },
      formRules: {
        name: [{ required: true, message: '请输入视频流名称', trigger: 'blur' }],
        type: [{ required: true, message: '请选择视频流类型', trigger: 'change' }],
        url: [{ required: true, message: '请输入视频流URL', trigger: 'blur' }]
      }
    };
  },
  computed: {
    streams() {
      return this.$store.state.streams || [];
    },
    filteredStreams() {
      return this.streams.filter(stream => {
        const matchesSearch = stream.name.toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                           stream.url.toLowerCase().includes(this.searchQuery.toLowerCase());
        const matchesType = !this.streamTypeFilter || stream.type === this.streamTypeFilter;
        const matchesStatus = !this.statusFilter || stream.status === this.statusFilter;
        return matchesSearch && matchesType && matchesStatus;
      });
    }
  },
  created() {
    this.loadStreams();
  },
  methods: {
    ...mapActions(['fetchStreams', 'addStreamAPI', 'updateStreamAPI', 'deleteStreamAPI']),
    
    // 加载视频流数据
    async loadStreams() {
      this.loading = true;
      try {
        await this.fetchStreams();
      } catch (error) {
        this.$message.error('加载视频流失败');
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
    
    // 获取视频流类型标签
    getStreamTypeTag(type) {
      const typeMap = {
        'rtsp': 'primary',
        'rtmp': 'success',
        'http-flv': 'warning',
        'hls': 'info',
        'local': 'danger'
      };
      return typeMap[type] || 'info';
    },
    
    // 获取状态图标
    getStatusIcon(status) {
      const iconMap = {
        'online': 'el-icon-circle-check',
        'offline': 'el-icon-circle-close',
        'error': 'el-icon-circle-close'
      };
      return iconMap[status] || 'el-icon-question';
    },
    
    // 获取状态名称
    getStatusName(status) {
      const statusMap = {
        'online': '在线',
        'offline': '离线',
        'error': '异常'
      };
      return statusMap[status] || status;
    },
    
    // 获取预览URL
    getPreviewUrl(stream) {
      // 实际应用中，这里应该返回处理后的预览URL
      // 例如通过后端转换为前端可播放的格式
      return stream.url;
    },
    
    // 获取预览类型
    getPreviewType(type) {
      const typeMap = {
        'rtsp': 'video/mp4', // 需要后端转换
        'rtmp': 'video/mp4', // 需要后端转换
        'http-flv': 'video/mp4', // 需要后端转换
        'hls': 'application/x-mpegURL',
        'local': 'video/mp4'
      };
      return typeMap[type] || 'video/mp4';
    },
    
    // 打开添加视频流对话框
    openAddStreamDialog() {
      this.addForm = {
        name: '',
        type: '',
        url: '',
        username: '',
        password: '',
        description: '',
        auto_start: true,
        is_default: false
      };
      this.$refs.addFormRef && this.$refs.addFormRef.resetFields();
      this.addDialogVisible = true;
    },
    
    // 提交添加
    async submitAdd() {
      this.$refs.addFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            await this.addStreamAPI(this.addForm);
            this.$message.success('添加成功');
            this.addDialogVisible = false;
            this.loadStreams();
          } catch (error) {
            this.$message.error('添加失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 编辑视频流
    editStream(stream) {
      this.currentStreamId = stream.id;
      this.editForm = {
        name: stream.name,
        type: stream.type,
        url: stream.url,
        username: stream.username || '',
        password: '', // 不显示密码
        description: stream.description || '',
        auto_start: stream.auto_start,
        is_default: stream.is_default
      };
      this.editDialogVisible = true;
    },
    
    // 提交编辑
    async submitEdit() {
      this.$refs.editFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            // 只有在输入了新密码时才更新密码
            const updateData = { ...this.editForm };
            if (!updateData.password) {
              delete updateData.password;
            }
            
            await this.updateStreamAPI({
              id: this.currentStreamId,
              ...updateData
            });
            this.$message.success('保存成功');
            this.editDialogVisible = false;
            this.loadStreams();
          } catch (error) {
            this.$message.error('保存失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 查看视频流
    viewStream(stream) {
      this.previewStream = stream;
      this.previewDialogVisible = true;
    },
    
    // 删除视频流
    async deleteStream(stream) {
      this.$confirm(`确定要删除视频流「${stream.name}」吗？此操作不可恢复。`, '警告', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      }).then(async () => {
        this.loading = true;
        try {
          await this.deleteStreamAPI(stream.id);
          this.$message.success('删除成功');
          this.loadStreams();
        } catch (error) {
          this.$message.error('删除失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    }
  },
  beforeUnmount() {
    // 停止视频播放
    if (this.$refs.videoPlayer) {
      this.$refs.videoPlayer.pause();
    }
  }
};
</script>

<style scoped>
.video-stream-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.stream-count {
  color: #606266;
  font-size: 14px;
}

.stream-name {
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

.preview-container {
  max-height: 600px;
  overflow-y: auto;
}

.video-preview {
  text-align: center;
}

.offline-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 0;
}

.offline-tip,
.error-tip {
  margin-top: 16px;
  color: #606266;
}

.stream-info h3 {
  margin-bottom: 16px;
  font-size: 16px;
  font-weight: 500;
}
</style>