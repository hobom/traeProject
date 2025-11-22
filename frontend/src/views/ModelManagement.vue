<template>
  <div class="model-management">
    <el-page-header :title="'模型管理'" :subtitle="'管理AI模型的部署与配置'" />
    
    <!-- 操作栏 -->
    <el-card class="mb-4">
      <el-row :gutter="20" class="align-items-center">
        <el-col :xs="24" :sm="24" :md="8" :lg="8" :xl="8">
          <el-input
            v-model="searchQuery"
            placeholder="搜索模型名称或标签"
            prefix-icon="el-icon-search"
            clearable
          />
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="modelTypeFilter" placeholder="按类型筛选" clearable>
            <el-option label="目标检测" value="object_detection" />
            <el-option label="行为识别" value="action_recognition" />
            <el-option label="人脸识别" value="face_recognition" />
            <el-option label="异常检测" value="anomaly_detection" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="statusFilter" placeholder="按状态筛选" clearable>
            <el-option label="已部署" value="deployed" />
            <el-option label="待部署" value="pending" />
            <el-option label="已停止" value="stopped" />
            <el-option label="异常" value="error" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="24" :md="4" :lg="6" :xl="6" class="text-right">
          <el-button type="primary" @click="openUploadModelDialog">
            <i class="el-icon-upload2"></i> 上传模型
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 模型列表 -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>模型列表</span>
          <span class="model-count">共 {{ filteredModels.length }} 个模型</span>
        </div>
      </template>
      
      <el-table
        v-loading="loading"
        :data="filteredModels"
        style="width: 100%"
        border
      >
        <el-table-column prop="id" label="模型ID" width="100" align="center" />
        <el-table-column prop="name" label="模型名称" min-width="180">
          <template #default="scope">
            <div class="model-name">
              <span class="name">{{ scope.row.name }}</span>
              <el-tag v-if="scope.row.is_default" size="mini" type="success">默认</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="type" label="模型类型" width="120" align="center">
          <template #default="scope">
            <el-tag :type="getModelTypeTag(scope.row.type)">
              {{ getModelTypeName(scope.row.type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="version" label="版本" width="80" align="center" />
        <el-table-column prop="size" label="大小" width="100" align="center" show-overflow-tooltip>
          <template #default="scope">
            {{ formatFileSize(scope.row.size) }}
          </template>
        </el-table-column>
        <el-table-column prop="accuracy" label="精度" width="100" align="center">
          <template #default="scope">
            <div class="accuracy-info">
              <span>{{ (scope.row.accuracy * 100).toFixed(2) }}%</span>
              <el-progress 
                :percentage="(scope.row.accuracy * 100).toFixed(2)" 
                :stroke-width="4" 
                :show-text="false"
                class="accuracy-progress"
              />
            </div>
          </template>
        </el-table-column>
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
        <el-table-column label="操作" width="180" fixed="right" align="center">
          <template #default="scope">
            <el-button 
              v-if="scope.row.status === 'deployed'" 
              size="small" 
              @click="stopModel(scope.row)"
              type="danger"
            >
              停止
            </el-button>
            <el-button 
              v-else 
              size="small" 
              @click="deployModel(scope.row)"
              type="primary"
            >
              部署
            </el-button>
            <el-button size="small" @click="editModel(scope.row)">编辑</el-button>
            <el-button size="small" @click="deleteModel(scope.row)" type="text" style="color: #f56c6c">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 上传模型对话框 -->
    <el-dialog
      v-model="uploadDialogVisible"
      title="上传新模型"
      width="600px"
    >
      <el-form :model="uploadForm" :rules="uploadRules" ref="uploadFormRef" label-width="100px">
        <el-form-item label="模型名称" prop="name">
          <el-input v-model="uploadForm.name" placeholder="请输入模型名称" />
        </el-form-item>
        <el-form-item label="模型类型" prop="type">
          <el-select v-model="uploadForm.type" placeholder="请选择模型类型">
            <el-option label="目标检测" value="object_detection" />
            <el-option label="行为识别" value="action_recognition" />
            <el-option label="人脸识别" value="face_recognition" />
            <el-option label="异常检测" value="anomaly_detection" />
          </el-select>
        </el-form-item>
        <el-form-item label="模型文件" prop="modelFile">
          <el-upload
            ref="upload"
            action=""
            :auto-upload="false"
            :on-change="handleFileChange"
            :file-list="fileList"
            accept=".onnx,.pt,.pth,.h5"
            class="upload-demo"
          >
            <el-button slot="trigger" size="small" type="primary">选取文件</el-button>
            <div slot="tip" class="el-upload__tip">
              支持 .onnx、.pt、.pth、.h5 格式的模型文件
            </div>
          </el-upload>
        </el-form-item>
        <el-form-item label="版本" prop="version">
          <el-input v-model="uploadForm.version" placeholder="如 1.0.0" />
        </el-form-item>
        <el-form-item label="精度" prop="accuracy">
          <el-input-number
            v-model="uploadForm.accuracy"
            :min="0"
            :max="1"
            :step="0.01"
            :precision="4"
          />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="uploadForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入模型描述"
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="uploadForm.is_default">设为默认模型</el-checkbox>
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="uploadDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitUpload">上传</el-button>
      </div>
    </el-dialog>

    <!-- 编辑模型对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      title="编辑模型"
      width="600px"
    >
      <el-form :model="editForm" :rules="editRules" ref="editFormRef" label-width="100px">
        <el-form-item label="模型名称" prop="name">
          <el-input v-model="editForm.name" placeholder="请输入模型名称" />
        </el-form-item>
        <el-form-item label="模型类型" prop="type">
          <el-select v-model="editForm.type" placeholder="请选择模型类型" disabled>
            <el-option label="目标检测" value="object_detection" />
            <el-option label="行为识别" value="action_recognition" />
            <el-option label="人脸识别" value="face_recognition" />
            <el-option label="异常检测" value="anomaly_detection" />
          </el-select>
        </el-form-item>
        <el-form-item label="版本" prop="version">
          <el-input v-model="editForm.version" placeholder="如 1.0.0" />
        </el-form-item>
        <el-form-item label="精度" prop="accuracy">
          <el-input-number
            v-model="editForm.accuracy"
            :min="0"
            :max="1"
            :step="0.01"
            :precision="4"
          />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入模型描述"
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="editForm.is_default">设为默认模型</el-checkbox>
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEdit">保存</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script>
import { mapActions } from 'vuex';

export default {
  name: 'ModelManagement',
  data() {
    return {
      loading: false,
      searchQuery: '',
      modelTypeFilter: '',
      statusFilter: '',
      uploadDialogVisible: false,
      editDialogVisible: false,
      currentModelId: null,
      fileList: [],
      uploadForm: {
        name: '',
        type: '',
        version: '1.0.0',
        accuracy: 0.9,
        description: '',
        is_default: false
      },
      editForm: {
        name: '',
        type: '',
        version: '',
        accuracy: 0,
        description: '',
        is_default: false
      },
      uploadRules: {
        name: [{ required: true, message: '请输入模型名称', trigger: 'blur' }],
        type: [{ required: true, message: '请选择模型类型', trigger: 'change' }],
        modelFile: [{ required: true, message: '请选择模型文件', trigger: 'change' }],
        version: [{ required: true, message: '请输入版本号', trigger: 'blur' }],
        accuracy: [{ required: true, message: '请输入精度', trigger: 'blur' }]
      },
      editRules: {
        name: [{ required: true, message: '请输入模型名称', trigger: 'blur' }],
        version: [{ required: true, message: '请输入版本号', trigger: 'blur' }],
        accuracy: [{ required: true, message: '请输入精度', trigger: 'blur' }]
      }
    };
  },
  computed: {
    models() {
      return this.$store.state.models || [];
    },
    filteredModels() {
      return this.models.filter(model => {
        const matchesSearch = model.name.toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                            (model.description && model.description.toLowerCase().includes(this.searchQuery.toLowerCase()));
        const matchesType = !this.modelTypeFilter || model.type === this.modelTypeFilter;
        const matchesStatus = !this.statusFilter || model.status === this.statusFilter;
        return matchesSearch && matchesType && matchesStatus;
      });
    }
  },
  created() {
    this.loadModels();
  },
  methods: {
    ...mapActions(['fetchModels', 'deployModelAPI', 'stopModelAPI', 'deleteModelAPI', 'updateModelAPI', 'uploadModelAPI']),
    
    // 加载模型数据
    async loadModels() {
      this.loading = true;
      try {
        await this.fetchModels();
      } catch (error) {
        this.$message.error('加载模型失败');
      } finally {
        this.loading = false;
      }
    },
    
    // 格式化文件大小
    formatFileSize(bytes) {
      if (bytes === 0) return '0 B';
      const k = 1024;
      const sizes = ['B', 'KB', 'MB', 'GB'];
      const i = Math.floor(Math.log(bytes) / Math.log(k));
      return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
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
    
    // 获取模型类型标签
    getModelTypeTag(type) {
      const typeMap = {
        'object_detection': 'primary',
        'action_recognition': 'success',
        'face_recognition': 'warning',
        'anomaly_detection': 'danger'
      };
      return typeMap[type] || 'info';
    },
    
    // 获取模型类型名称
    getModelTypeName(type) {
      const typeMap = {
        'object_detection': '目标检测',
        'action_recognition': '行为识别',
        'face_recognition': '人脸识别',
        'anomaly_detection': '异常检测'
      };
      return typeMap[type] || type;
    },
    
    // 获取状态标签
    getStatusTag(status) {
      const statusMap = {
        'deployed': 'success',
        'pending': 'warning',
        'stopped': 'info',
        'error': 'danger'
      };
      return statusMap[status] || 'info';
    },
    
    // 获取状态名称
    getStatusName(status) {
      const statusMap = {
        'deployed': '已部署',
        'pending': '待部署',
        'stopped': '已停止',
        'error': '异常'
      };
      return statusMap[status] || status;
    },
    
    // 打开上传模型对话框
    openUploadModelDialog() {
      this.uploadForm = {
        name: '',
        type: '',
        version: '1.0.0',
        accuracy: 0.9,
        description: '',
        is_default: false
      };
      this.fileList = [];
      this.$refs.uploadFormRef && this.$refs.uploadFormRef.resetFields();
      this.uploadDialogVisible = true;
    },
    
    // 处理文件变化
    handleFileChange(file, fileList) {
      this.fileList = fileList.slice(-1);
    },
    
    // 提交上传
    async submitUpload() {
      this.$refs.uploadFormRef.validate(async (valid) => {
        if (valid) {
          if (this.fileList.length === 0) {
            this.$message.error('请选择模型文件');
            return;
          }
          
          this.loading = true;
          try {
            const formData = new FormData();
            formData.append('file', this.fileList[0].raw);
            formData.append('name', this.uploadForm.name);
            formData.append('type', this.uploadForm.type);
            formData.append('version', this.uploadForm.version);
            formData.append('accuracy', this.uploadForm.accuracy);
            formData.append('description', this.uploadForm.description);
            formData.append('is_default', this.uploadForm.is_default);
            
            await this.uploadModelAPI(formData);
            this.$message.success('上传成功');
            this.uploadDialogVisible = false;
            this.loadModels();
          } catch (error) {
            this.$message.error('上传失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 编辑模型
    editModel(model) {
      this.currentModelId = model.id;
      this.editForm = {
        name: model.name,
        type: model.type,
        version: model.version,
        accuracy: model.accuracy,
        description: model.description || '',
        is_default: model.is_default
      };
      this.editDialogVisible = true;
    },
    
    // 提交编辑
    async submitEdit() {
      this.$refs.editFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            await this.updateModelAPI({
              id: this.currentModelId,
              ...this.editForm
            });
            this.$message.success('保存成功');
            this.editDialogVisible = false;
            this.loadModels();
          } catch (error) {
            this.$message.error('保存失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 部署模型
    async deployModel(model) {
      this.$confirm(`确定要部署模型「${model.name}」吗？`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }).then(async () => {
        this.loading = true;
        try {
          await this.deployModelAPI(model.id);
          this.$message.success('部署成功');
          this.loadModels();
        } catch (error) {
          this.$message.error('部署失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 停止模型
    async stopModel(model) {
      this.$confirm(`确定要停止模型「${model.name}」吗？`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }).then(async () => {
        this.loading = true;
        try {
          await this.stopModelAPI(model.id);
          this.$message.success('停止成功');
          this.loadModels();
        } catch (error) {
          this.$message.error('停止失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 删除模型
    async deleteModel(model) {
      this.$confirm(`确定要删除模型「${model.name}」吗？此操作不可恢复。`, '警告', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      }).then(async () => {
        this.loading = true;
        try {
          await this.deleteModelAPI(model.id);
          this.$message.success('删除成功');
          this.loadModels();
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
.model-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.model-count {
  color: #606266;
  font-size: 14px;
}

.model-name {
  display: flex;
  align-items: center;
  gap: 8px;
}

.name {
  font-weight: 500;
}

.accuracy-info {
  width: 100%;
}

.accuracy-progress {
  margin-top: 4px;
}
</style>