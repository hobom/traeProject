<template>
  <div class="system-settings">
    <el-page-header :title="'系统设置'" :subtitle="'管理系统全局配置'" />
    
    <!-- 设置选项卡 -->
    <el-card class="mt-4">
      <el-tabs v-model="activeTab" type="border-card">
        <!-- 基础设置 -->
        <el-tab-pane label="基础设置" name="basic">
          <el-form :model="basicSettings" :rules="basicRules" ref="basicFormRef" label-width="150px">
            <el-form-item label="系统名称" prop="systemName">
              <el-input v-model="basicSettings.systemName" placeholder="请输入系统名称" />
            </el-form-item>
            <el-form-item label="系统描述" prop="systemDescription">
              <el-input
                v-model="basicSettings.systemDescription"
                type="textarea"
                :rows="3"
                placeholder="请输入系统描述"
              />
            </el-form-item>
            <el-form-item label="默认语言" prop="defaultLanguage">
              <el-select v-model="basicSettings.defaultLanguage" placeholder="请选择默认语言">
                <el-option label="中文" value="zh-CN" />
                <el-option label="English" value="en-US" />
              </el-select>
            </el-form-item>
            <el-form-item label="自动清除日志(天)" prop="logRetentionDays">
              <el-input-number
                v-model="basicSettings.logRetentionDays"
                :min="1"
                :max="365"
                label="天数"
              />
              <div class="form-tip">设置为0表示不自动清除</div>
            </el-form-item>
            <el-form-item label="会话超时(分钟)" prop="sessionTimeout">
              <el-input-number
                v-model="basicSettings.sessionTimeout"
                :min="5"
                :max="1440"
                label="分钟"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveBasicSettings">保存设置</el-button>
              <el-button @click="resetBasicSettings">重置</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 视频流设置 -->
        <el-tab-pane label="视频流设置" name="video">
          <el-form :model="videoSettings" :rules="videoRules" ref="videoFormRef" label-width="150px">
            <el-form-item label="默认FPS" prop="defaultFps">
              <el-input-number
                v-model="videoSettings.defaultFps"
                :min="1"
                :max="60"
                label="帧率"
              />
              <div class="form-tip">视频流默认处理帧率</div>
            </el-form-item>
            <el-form-item label="默认分辨率" prop="defaultResolution">
              <el-select v-model="videoSettings.defaultResolution" placeholder="请选择默认分辨率">
                <el-option label="480p (640x480)" value="480p" />
                <el-option label="720p (1280x720)" value="720p" />
                <el-option label="1080p (1920x1080)" value="1080p" />
              </el-select>
            </el-form-item>
            <el-form-item label="缓冲区大小(MB)" prop="bufferSize">
              <el-input-number
                v-model="videoSettings.bufferSize"
                :min="10"
                :max="1024"
                label="MB"
              />
            </el-form-item>
            <el-form-item label="最大并发流数" prop="maxConcurrentStreams">
              <el-input-number
                v-model="videoSettings.maxConcurrentStreams"
                :min="1"
                :max="100"
                label="个"
              />
            </el-form-item>
            <el-form-item label="连接超时(秒)" prop="connectionTimeout">
              <el-input-number
                v-model="videoSettings.connectionTimeout"
                :min="5"
                :max="120"
                label="秒"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveVideoSettings">保存设置</el-button>
              <el-button @click="resetVideoSettings">重置</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 告警设置 -->
        <el-tab-pane label="告警设置" name="alert">
          <el-form :model="alertSettings" :rules="alertRules" ref="alertFormRef" label-width="150px">
            <el-form-item label="告警通知" prop="alertNotification">
              <el-switch v-model="alertSettings.alertNotification" />
              <div class="form-tip">是否启用告警通知</div>
            </el-form-item>
            <el-form-item label="告警邮件" prop="alertEmail" v-if="alertSettings.alertNotification">
              <el-input v-model="alertSettings.alertEmail" placeholder="请输入告警接收邮箱" type="email" />
              <div class="form-tip">多个邮箱请用逗号分隔</div>
            </el-form-item>
            <el-form-item label="告警阈值设置">
              <el-table :data="alertThresholds" style="width: 100%" border>
                <el-table-column prop="type" label="告警类型" width="180">
                  <template #default="scope">
                    <el-select v-model="scope.row.type" placeholder="请选择">
                      <el-option label="目标检测" value="object_detection" />
                      <el-option label="行为识别" value="action_recognition" />
                      <el-option label="异常检测" value="anomaly_detection" />
                      <el-option label="系统异常" value="system_error" />
                    </el-select>
                  </template>
                </el-table-column>
                <el-table-column prop="level" label="告警级别" width="120">
                  <template #default="scope">
                    <el-select v-model="scope.row.level" placeholder="请选择">
                      <el-option label="严重" value="critical" />
                      <el-option label="高危" value="high" />
                      <el-option label="中危" value="medium" />
                      <el-option label="低危" value="low" />
                    </el-select>
                  </template>
                </el-table-column>
                <el-table-column prop="threshold" label="阈值" width="100">
                  <template #default="scope">
                    <el-input-number
                      v-model="scope.row.threshold"
                      :min="0"
                      :max="1000"
                      label="数值"
                    />
                  </template>
                </el-table-column>
                <el-table-column prop="unit" label="单位" width="100">
                  <template #default="scope">
                    <el-input v-model="scope.row.unit" placeholder="如：次/分钟" />
                  </template>
                </el-table-column>
                <el-table-column label="操作" width="80" align="center">
                  <template #default="scope">
                    <el-button
                      size="small"
                      type="danger"
                      @click="deleteThreshold(scope.row, scope.$index)"
                    >
                      删除
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
              <el-button type="primary" size="small" @click="addThreshold" class="mt-2">
                <i class="el-icon-plus"></i> 添加阈值
              </el-button>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveAlertSettings">保存设置</el-button>
              <el-button @click="resetAlertSettings">重置</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 存储设置 -->
        <el-tab-pane label="存储设置" name="storage">
          <el-form :model="storageSettings" :rules="storageRules" ref="storageFormRef" label-width="150px">
            <el-form-item label="存储类型" prop="storageType">
              <el-select v-model="storageSettings.storageType" placeholder="请选择存储类型">
                <el-option label="本地存储" value="local" />
                <el-option label="云存储" value="cloud" />
              </el-select>
            </el-form-item>
            <el-form-item label="本地存储路径" prop="localPath" v-if="storageSettings.storageType === 'local'">
              <el-input v-model="storageSettings.localPath" placeholder="请输入本地存储路径" />
            </el-form-item>
            <el-form-item label="云存储配置" v-if="storageSettings.storageType === 'cloud'">
              <el-tabs type="border-card">
                <el-tab-pane label="通用配置">
                  <el-form-item label="访问密钥" prop="accessKey">
                    <el-input v-model="storageSettings.accessKey" placeholder="请输入访问密钥" />
                  </el-form-item>
                  <el-form-item label="密钥" prop="secretKey">
                    <el-input v-model="storageSettings.secretKey" placeholder="请输入密钥" show-password />
                  </el-form-item>
                  <el-form-item label="区域" prop="region">
                    <el-input v-model="storageSettings.region" placeholder="请输入区域" />
                  </el-form-item>
                  <el-form-item label="存储桶" prop="bucket">
                    <el-input v-model="storageSettings.bucket" placeholder="请输入存储桶名称" />
                  </el-form-item>
                </el-tab-pane>
              </el-tabs>
            </el-form-item>
            <el-form-item label="最大存储容量(GB)" prop="maxStorage">
              <el-input-number
                v-model="storageSettings.maxStorage"
                :min="1"
                :max="10000"
                label="GB"
              />
              <div class="form-tip">设置为0表示不限制</div>
            </el-form-item>
            <el-form-item label="清理策略" prop="cleanupStrategy">
              <el-radio-group v-model="storageSettings.cleanupStrategy">
                <el-radio label="auto">自动清理</el-radio>
                <el-radio label="manual">手动清理</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="清理阈值(%)" prop="cleanupThreshold" v-if="storageSettings.cleanupStrategy === 'auto'">
              <el-input-number
                v-model="storageSettings.cleanupThreshold"
                :min="50"
                :max="95"
                label="%"
              />
              <div class="form-tip">当存储使用率超过此阈值时自动清理</div>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveStorageSettings">保存设置</el-button>
              <el-button @click="resetStorageSettings">重置</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 关于系统 -->
        <el-tab-pane label="关于系统" name="about">
          <el-card>
            <el-descriptions :column="2" border>
              <el-descriptions-item label="系统名称">{{ systemInfo.name }}</el-descriptions-item>
              <el-descriptions-item label="版本号">{{ systemInfo.version }}</el-descriptions-item>
              <el-descriptions-item label="构建日期">{{ systemInfo.buildDate }}</el-descriptions-item>
              <el-descriptions-item label="开发团队">{{ systemInfo.developer }}</el-descriptions-item>
              <el-descriptions-item label="项目地址">{{ systemInfo.repository }}</el-descriptions-item>
              <el-descriptions-item label="文档地址">{{ systemInfo.documentation }}</el-descriptions-item>
              <el-descriptions-item label="许可证" :span="2">{{ systemInfo.license }}</el-descriptions-item>
            </el-descriptions>
            
            <div class="system-info">
              <h3 class="info-title">系统信息</h3>
              <div class="info-content">
                <div class="info-item">
                  <span class="info-label">浏览器版本：</span>
                  <span class="info-value">{{ browserInfo.name }} {{ browserInfo.version }}</span>
                </div>
                <div class="info-item">
                  <span class="info-label">操作系统：</span>
                  <span class="info-value">{{ browserInfo.os }}</span>
                </div>
                <div class="info-item">
                  <span class="info-label">屏幕分辨率：</span>
                  <span class="info-value">{{ screenInfo.width }} x {{ screenInfo.height }}</span>
                </div>
              </div>
            </div>
            
            <div class="action-buttons">
              <el-button type="primary" @click="checkForUpdates">检查更新</el-button>
              <el-button @click="exportSystemInfo">导出系统信息</el-button>
            </div>
          </el-card>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script>
export default {
  name: 'SystemSettings',
  data() {
    return {
      activeTab: 'basic',
      loading: false,
      
      // 基础设置
      basicSettings: {
        systemName: 'Trae AI',
        systemDescription: '智能视频分析平台',
        defaultLanguage: 'zh-CN',
        logRetentionDays: 30,
        sessionTimeout: 30
      },
      
      // 视频流设置
      videoSettings: {
        defaultFps: 15,
        defaultResolution: '720p',
        bufferSize: 100,
        maxConcurrentStreams: 20,
        connectionTimeout: 30
      },
      
      // 告警设置
      alertSettings: {
        alertNotification: true,
        alertEmail: 'admin@example.com'
      },
      alertThresholds: [
        {
          type: 'object_detection',
          level: 'high',
          threshold: 5,
          unit: '次/分钟'
        },
        {
          type: 'system_error',
          level: 'critical',
          threshold: 1,
          unit: '次/分钟'
        }
      ],
      
      // 存储设置
      storageSettings: {
        storageType: 'local',
        localPath: '/data/trae-storage',
        accessKey: '',
        secretKey: '',
        region: '',
        bucket: '',
        maxStorage: 500,
        cleanupStrategy: 'auto',
        cleanupThreshold: 80
      },
      
      // 系统信息
      systemInfo: {
        name: 'Trae AI',
        version: '1.0.0',
        buildDate: '2023-07-01',
        developer: 'Trae AI Team',
        repository: 'https://github.com/trae-ai',
        documentation: 'https://docs.trae.ai',
        license: 'MIT License'
      },
      
      // 浏览器信息
      browserInfo: {
        name: 'Unknown',
        version: 'Unknown',
        os: 'Unknown'
      },
      
      // 屏幕信息
      screenInfo: {
        width: window.screen.width,
        height: window.screen.height
      },
      
      // 表单验证规则
      basicRules: {
        systemName: [
          { required: true, message: '请输入系统名称', trigger: 'blur' },
          { max: 50, message: '系统名称不能超过50个字符', trigger: 'blur' }
        ],
        systemDescription: [
          { max: 200, message: '系统描述不能超过200个字符', trigger: 'blur' }
        ],
        defaultLanguage: [
          { required: true, message: '请选择默认语言', trigger: 'change' }
        ],
        logRetentionDays: [
          { type: 'number', min: 0, message: '保留天数不能小于0', trigger: 'change' }
        ],
        sessionTimeout: [
          { type: 'number', min: 5, message: '会话超时不能小于5分钟', trigger: 'change' }
        ]
      },
      
      videoRules: {
        defaultFps: [
          { type: 'number', required: true, min: 1, max: 60, message: 'FPS必须在1-60之间', trigger: 'change' }
        ],
        defaultResolution: [
          { required: true, message: '请选择默认分辨率', trigger: 'change' }
        ],
        bufferSize: [
          { type: 'number', required: true, min: 10, message: '缓冲区大小不能小于10MB', trigger: 'change' }
        ],
        maxConcurrentStreams: [
          { type: 'number', required: true, min: 1, message: '最大并发流数不能小于1', trigger: 'change' }
        ],
        connectionTimeout: [
          { type: 'number', required: true, min: 5, max: 120, message: '连接超时必须在5-120秒之间', trigger: 'change' }
        ]
      },
      
      alertRules: {
        alertEmail: [
          { 
            validator: (rule, value, callback) => {
              if (!this.alertSettings.alertNotification) {
                callback();
                return;
              }
              if (!value) {
                callback(new Error('请输入告警接收邮箱'));
                return;
              }
              // 简单的邮箱格式验证，支持多个邮箱用逗号分隔
              const emailRegex = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
              const emails = value.split(',').map(email => email.trim());
              const invalidEmails = emails.filter(email => !emailRegex.test(email));
              if (invalidEmails.length > 0) {
                callback(new Error('邮箱格式不正确'));
              } else {
                callback();
              }
            }, 
            trigger: 'blur'
          }
        ]
      },
      
      storageRules: {
        storageType: [
          { required: true, message: '请选择存储类型', trigger: 'change' }
        ],
        localPath: [
          { 
            validator: (rule, value, callback) => {
              if (this.storageSettings.storageType === 'local' && !value) {
                callback(new Error('请输入本地存储路径'));
              } else {
                callback();
              }
            }, 
            trigger: 'blur'
          }
        ],
        accessKey: [
          { 
            validator: (rule, value, callback) => {
              if (this.storageSettings.storageType === 'cloud' && !value) {
                callback(new Error('请输入访问密钥'));
              } else {
                callback();
              }
            }, 
            trigger: 'blur'
          }
        ],
        secretKey: [
          { 
            validator: (rule, value, callback) => {
              if (this.storageSettings.storageType === 'cloud' && !value) {
                callback(new Error('请输入密钥'));
              } else {
                callback();
              }
            }, 
            trigger: 'blur'
          }
        ],
        bucket: [
          { 
            validator: (rule, value, callback) => {
              if (this.storageSettings.storageType === 'cloud' && !value) {
                callback(new Error('请输入存储桶名称'));
              } else {
                callback();
              }
            }, 
            trigger: 'blur'
          }
        ],
        maxStorage: [
          { type: 'number', min: 0, message: '最大存储容量不能小于0', trigger: 'change' }
        ],
        cleanupStrategy: [
          { required: true, message: '请选择清理策略', trigger: 'change' }
        ],
        cleanupThreshold: [
          { 
            validator: (rule, value, callback) => {
              if (this.storageSettings.cleanupStrategy === 'auto' && (!value || value < 50 || value > 95)) {
                callback(new Error('清理阈值必须在50-95之间'));
              } else {
                callback();
              }
            }, 
            trigger: 'change'
          }
        ]
      }
    };
  },
  created() {
    this.loadBrowserInfo();
    this.loadSettings();
  },
  methods: {
    // 加载浏览器信息
    loadBrowserInfo() {
      const userAgent = navigator.userAgent;
      let name = 'Unknown';
      let version = 'Unknown';
      let os = 'Unknown';

      // 检测浏览器
      if (userAgent.indexOf('Firefox') !== -1) {
        name = 'Firefox';
        version = userAgent.match(/Firefox\/(\d+\.\d+)/)[1];
      } else if (userAgent.indexOf('Chrome') !== -1 && userAgent.indexOf('Edg') === -1) {
        name = 'Chrome';
        version = userAgent.match(/Chrome\/(\d+\.\d+)/)[1];
      } else if (userAgent.indexOf('Safari') !== -1 && userAgent.indexOf('Chrome') === -1) {
        name = 'Safari';
        version = userAgent.match(/Version\/(\d+\.\d+)/)[1];
      } else if (userAgent.indexOf('Edg') !== -1) {
        name = 'Edge';
        version = userAgent.match(/Edg\/(\d+\.\d+)/)[1];
      }

      // 检测操作系统
      if (userAgent.indexOf('Windows') !== -1) {
        os = 'Windows';
      } else if (userAgent.indexOf('Macintosh') !== -1) {
        os = 'Mac OS';
      } else if (userAgent.indexOf('Linux') !== -1) {
        os = 'Linux';
      } else if (userAgent.indexOf('iPhone') !== -1 || userAgent.indexOf('iPad') !== -1) {
        os = 'iOS';
      } else if (userAgent.indexOf('Android') !== -1) {
        os = 'Android';
      }

      this.browserInfo = { name, version, os };
    },

    // 加载设置
    async loadSettings() {
      // 实际项目中，这里应该从后端API加载设置
      // 这里使用模拟数据
      this.loading = true;
      try {
        // 模拟API调用延迟
        await new Promise(resolve => setTimeout(resolve, 500));
        // 设置已经在data中初始化，实际项目中应该用API返回的数据覆盖
        console.log('加载设置完成');
      } catch (error) {
        this.$message.error('加载设置失败');
      } finally {
        this.loading = false;
      }
    },

    // 保存基础设置
    async saveBasicSettings() {
      this.$refs.basicFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            // 实际项目中，这里应该调用后端API保存设置
            await new Promise(resolve => setTimeout(resolve, 500));
            this.$message.success('基础设置保存成功');
          } catch (error) {
            this.$message.error('保存设置失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },

    // 重置基础设置
    resetBasicSettings() {
      this.$refs.basicFormRef.resetFields();
    },

    // 保存视频流设置
    async saveVideoSettings() {
      this.$refs.videoFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            // 实际项目中，这里应该调用后端API保存设置
            await new Promise(resolve => setTimeout(resolve, 500));
            this.$message.success('视频流设置保存成功');
          } catch (error) {
            this.$message.error('保存设置失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },

    // 重置视频流设置
    resetVideoSettings() {
      this.$refs.videoFormRef.resetFields();
    },

    // 添加告警阈值
    addThreshold() {
      this.alertThresholds.push({
        type: 'object_detection',
        level: 'medium',
        threshold: 1,
        unit: '次/分钟'
      });
    },

    // 删除告警阈值
    deleteThreshold(row, index) {
      this.alertThresholds.splice(index, 1);
    },

    // 保存告警设置
    async saveAlertSettings() {
      this.$refs.alertFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            // 实际项目中，这里应该调用后端API保存设置
            await new Promise(resolve => setTimeout(resolve, 500));
            this.$message.success('告警设置保存成功');
          } catch (error) {
            this.$message.error('保存设置失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },

    // 重置告警设置
    resetAlertSettings() {
      this.$refs.alertFormRef.resetFields();
      // 恢复默认阈值配置
      this.alertThresholds = [
        {
          type: 'object_detection',
          level: 'high',
          threshold: 5,
          unit: '次/分钟'
        },
        {
          type: 'system_error',
          level: 'critical',
          threshold: 1,
          unit: '次/分钟'
        }
      ];
    },

    // 保存存储设置
    async saveStorageSettings() {
      this.$refs.storageFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            // 实际项目中，这里应该调用后端API保存设置
            await new Promise(resolve => setTimeout(resolve, 500));
            this.$message.success('存储设置保存成功');
          } catch (error) {
            this.$message.error('保存设置失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },

    // 重置存储设置
    resetStorageSettings() {
      this.$refs.storageFormRef.resetFields();
    },

    // 检查更新
    async checkForUpdates() {
      this.loading = true;
      try {
        // 实际项目中，这里应该调用后端API检查更新
        await new Promise(resolve => setTimeout(resolve, 1000));
        this.$message.success('您当前使用的是最新版本');
      } catch (error) {
        this.$message.error('检查更新失败');
      } finally {
        this.loading = false;
      }
    },

    // 导出系统信息
    exportSystemInfo() {
      const systemInfoData = {
        system: this.systemInfo,
        browser: this.browserInfo,
        screen: this.screenInfo,
        timestamp: new Date().toISOString()
      };
      
      const jsonContent = JSON.stringify(systemInfoData, null, 2);
      const blob = new Blob([jsonContent], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.setAttribute('href', url);
      link.setAttribute('download', `system-info-${new Date().toISOString().split('T')[0]}.json`);
      link.style.visibility = 'hidden';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      
      this.$message.success('系统信息导出成功');
    }
  }
};
</script>

<style scoped>
.system-settings {
  padding: 20px;
}

.form-tip {
  color: #909399;
  font-size: 12px;
  margin-top: 4px;
}

.system-info {
  margin-top: 20px;
}

.info-title {
  font-size: 16px;
  font-weight: 500;
  margin-bottom: 12px;
  color: #303133;
}

.info-content {
  background: #f5f7fa;
  padding: 16px;
  border-radius: 4px;
}

.info-item {
  margin-bottom: 10px;
}

.info-label {
  color: #606266;
  font-weight: 500;
  margin-right: 8px;
}

.info-value {
  color: #303133;
}

.action-buttons {
  margin-top: 20px;
  display: flex;
  gap: 10px;
}
</style>