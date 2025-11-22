<template>
  <div class="alert-rules-container">
    <el-page-header
      :title="$t('alertRules.title')"
      :content="$t('alertRules.subtitle')"
      @back="handleBack"
    />

    <el-card class="alert-rules-card">
      <!-- 操作栏 -->
      <div class="action-bar">
        <el-button 
          type="primary" 
          icon="el-icon-plus" 
          @click="showCreateDialog"
        >
          {{ $t('alertRules.actions.createRule') }}
        </el-button>
        <el-button 
          type="success" 
          icon="el-icon-setting" 
          @click="showNotificationSettings"
        >
          {{ $t('alertRules.actions.notificationSettings') }}
        </el-button>
      </div>

      <!-- 搜索和筛选 -->
      <div class="search-filter-section">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-input
              v-model="searchQuery"
              placeholder="" :clearable="true"
              prefix-icon="el-icon-search"
              @input="handleSearch"
            >
              <template #placeholder>{{ $t('alertRules.searchPlaceholder') }}</template>
            </el-input>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="ruleLevel"
              placeholder="" :clearable="true"
              @change="handleFilter"
            >
              <template #placeholder>{{ $t('alertRules.levelFilter') }}</template>
              <el-option :label="$t('alertRules.level.HIGH')" :value="'HIGH'" />
              <el-option :label="$t('alertRules.level.MEDIUM')" :value="'MEDIUM'" />
              <el-option :label="$t('alertRules.level.LOW')" :value="'LOW'" />
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="ruleStatus"
              placeholder="" :clearable="true"
              @change="handleFilter"
            >
              <template #placeholder>{{ $t('alertRules.statusFilter') }}</template>
              <el-option :label="$t('alertRules.status.ENABLED')" :value="true" />
              <el-option :label="$t('alertRules.status.DISABLED')" :value="false" />
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="ruleType"
              placeholder="" :clearable="true"
              @change="handleFilter"
            >
              <template #placeholder>{{ $t('alertRules.typeFilter') }}</template>
              <el-option 
                v-for="type in ruleTypes" 
                :key="type.value" 
                :label="type.label" 
                :value="type.value"
              />
            </el-select>
          </el-col>
        </el-row>
      </div>

      <!-- 告警规则表格 -->
      <div class="rules-table-section">
        <el-table
          ref="rulesTable"
          v-loading="loading"
          :data="paginatedRules.items"
          style="width: 100%"
          @selection-change="handleSelectionChange"
        >
          <el-table-column type="selection" width="55" />
          
          <el-table-column prop="id" label="" width="80" align="center">
            <template #label>{{ $t('alertRules.table.id') }}</template>
          </el-table-column>
          
          <el-table-column prop="name" label="" min-width="200">
            <template #label>{{ $t('alertRules.table.name') }}</template>
            <template #default="{ row }">
              <div class="rule-name">
                <el-tag 
                  :type="getRuleLevelType(row.level)"
                  size="mini"
                  class="rule-level-tag"
                >
                  {{ $t(`alertRules.level.${row.level}`) }}
                </el-tag>
                <span class="name-text">{{ row.name }}</span>
              </div>
            </template>
          </el-table-column>
          
          <el-table-column prop="description" label="" min-width="300">
            <template #label>{{ $t('alertRules.table.description') }}</template>
            <template #default="{ row }">
              <div class="rule-description">
                {{ truncateText(row.description, 100) }}
              </div>
            </template>
          </el-table-column>
          
          <el-table-column prop="rule_type" label="" width="150" align="center">
            <template #label>{{ $t('alertRules.table.type') }}</template>
            <template #default="{ row }">
              <el-tag type="info" size="small">
                {{ getRuleTypeLabel(row.rule_type) }}
              </el-tag>
            </template>
          </el-table-column>
          
          <el-table-column prop="is_enabled" label="" width="100" align="center">
            <template #label>{{ $t('alertRules.table.status') }}</template>
            <template #default="{ row }">
              <el-switch
                v-model="row.is_enabled"
                active-color="#67c23a"
                inactive-color="#dcdfe6"
                @change="toggleRuleStatus(row)"
              />
            </template>
          </el-table-column>
          
          <el-table-column prop="created_at" label="" width="180" align="center">
            <template #label>{{ $t('alertRules.table.createdAt') }}</template>
            <template #default="{ row }">
              {{ formatDateTime(row.created_at) }}
            </template>
          </el-table-column>
          
          <el-table-column label="" width="180" fixed="right">
            <template #label>{{ $t('common.actions') }}</template>
            <template #default="{ row }">
              <el-dropdown trigger="click">
                <span class="el-dropdown-link">
                  {{ $t('common.actions') }}
                  <i class="el-icon-arrow-down el-icon--right"></i>
                </span>
                <el-dropdown-menu slot="dropdown">
                  <el-dropdown-item @click="showEditDialog(row)">
                    {{ $t('alertRules.actions.edit') }}
                  </el-dropdown-item>
                  <el-dropdown-item @click="showRuleDetails(row)">
                    {{ $t('alertRules.actions.viewDetails') }}
                  </el-dropdown-item>
                  <el-dropdown-item @click="testRule(row)">
                    {{ $t('alertRules.actions.test') }}
                  </el-dropdown-item>
                  <el-dropdown-item divided @click="deleteRule(row)">
                    {{ $t('alertRules.actions.delete') }}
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
          :total="paginatedRules.total"
          :page-size="pageSize"
          :current-page.sync="currentPage"
          @current-change="handleCurrentChange"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <!-- 创建/编辑告警规则对话框 -->
    <el-dialog
      :title="editingRule.id ? $t('alertRules.editDialog.title') : $t('alertRules.createDialog.title')"
      :visible.sync="showRuleDialog"
      width="70%"
      :close-on-click-modal="false"
    >
      <el-form
        ref="ruleForm"
        :model="editingRule"
        :rules="ruleFormRules"
        label-width="120px"
      >
        <el-form-item label="" prop="name">
          <template #label>{{ $t('alertRules.form.name') }}</template>
          <el-input v-model="editingRule.name" placeholder="" :maxlength="100">
            <template #placeholder>{{ $t('alertRules.form.namePlaceholder') }}</template>
          </el-input>
        </el-form-item>

        <el-form-item label="" prop="description">
          <template #label>{{ $t('alertRules.form.description') }}</template>
          <el-input
            v-model="editingRule.description"
            type="textarea"
            :rows="3"
            placeholder=""
            :maxlength="500"
          >
            <template #placeholder>{{ $t('alertRules.form.descriptionPlaceholder') }}</template>
          </el-input>
        </el-form-item>

        <el-form-item label="" prop="rule_type">
          <template #label>{{ $t('alertRules.form.type') }}</template>
          <el-select v-model="editingRule.rule_type" placeholder="" @change="handleRuleTypeChange">
            <template #placeholder>{{ $t('alertRules.form.typePlaceholder') }}</template>
            <el-option
              v-for="type in ruleTypes"
              :key="type.value"
              :label="type.label"
              :value="type.value"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="" prop="level">
          <template #label>{{ $t('alertRules.form.level') }}</template>
          <el-select v-model="editingRule.level" placeholder="">
            <template #placeholder>{{ $t('alertRules.form.levelPlaceholder') }}</template>
            <el-option :label="$t('alertRules.level.HIGH')" :value="'HIGH'" />
            <el-option :label="$t('alertRules.level.MEDIUM')" :value="'MEDIUM'" />
            <el-option :label="$t('alertRules.level.LOW')" :value="'LOW'" />
          </el-select>
        </el-form-item>

        <!-- 规则配置区域 -->
        <el-form-item label="" prop="config">
          <template #label>{{ $t('alertRules.form.configuration') }}</template>
          <div class="rule-config-section">
            <!-- 任务运行时间规则配置 -->
            <div v-if="editingRule.rule_type === 'TASK_RUNTIME'">
              <el-form-item label="" class="config-item">
                <template #label>{{ $t('alertRules.form.maxRuntime') }}</template>
                <el-input-number
                  v-model="editingRule.config.max_runtime_hours"
                  :min="1"
                  :max="168"
                  :step="1"
                  size="large"
                >
                </el-input-number>
                <span class="config-unit">{{ $t('alertRules.form.hours') }}</span>
              </el-form-item>
            </div>

            <!-- 任务失败规则配置 -->
            <div v-if="editingRule.rule_type === 'TASK_FAILURE'">
              <el-form-item label="" class="config-item">
                <template #label>{{ $t('alertRules.form.failureThreshold') }}</template>
                <el-input-number
                  v-model="editingRule.config.failure_threshold"
                  :min="1"
                  :max="100"
                  :step="1"
                  size="large"
                >
                </el-input-number>
                <span class="config-unit">{{ $t('alertRules.form.failures') }}</span>
              </el-form-item>
              <el-form-item label="" class="config-item">
                <template #label>{{ $t('alertRules.form.timeWindow') }}</template>
                <el-input-number
                  v-model="editingRule.config.time_window_minutes"
                  :min="1"
                  :max="1440"
                  :step="5"
                  size="large"
                >
                </el-input-number>
                <span class="config-unit">{{ $t('alertRules.form.minutes') }}</span>
              </el-form-item>
            </div>

            <!-- 系统资源规则配置 -->
            <div v-if="editingRule.rule_type === 'SYSTEM_RESOURCE'">
              <el-form-item label="" class="config-item">
                <template #label>{{ $t('alertRules.form.resourceType') }}</template>
                <el-select v-model="editingRule.config.resource_type">
                  <el-option label="CPU" value="CPU" />
                  <el-option label="内存" value="MEMORY" />
                  <el-option label="磁盘" value="DISK" />
                  <el-option label="GPU" value="GPU" />
                </el-select>
              </el-form-item>
              <el-form-item label="" class="config-item">
                <template #label>{{ $t('alertRules.form.threshold') }}</template>
                <el-input-number
                  v-model="editingRule.config.threshold_percent"
                  :min="1"
                  :max="100"
                  :step="1"
                  size="large"
                >
                </el-input-number>
                <span class="config-unit">%</span>
              </el-form-item>
              <el-form-item label="" class="config-item">
                <template #label>{{ $t('alertRules.form.duration') }}</template>
                <el-input-number
                  v-model="editingRule.config.duration_minutes"
                  :min="1"
                  :max="60"
                  :step="1"
                  size="large"
                >
                </el-input-number>
                <span class="config-unit">{{ $t('alertRules.form.minutes') }}</span>
              </el-form-item>
            </div>

            <!-- 自定义表达式规则配置 -->
            <div v-if="editingRule.rule_type === 'CUSTOM_EXPRESSION'">
              <el-form-item label="" class="config-item">
                <template #label>{{ $t('alertRules.form.expression') }}</template>
                <el-input
                  v-model="editingRule.config.expression"
                  type="textarea"
                  :rows="3"
                  placeholder="{{ $t('alertRules.form.expressionPlaceholder') }}"
                />
                <div class="expression-help">
                  {{ $t('alertRules.form.expressionHelp') }}
                </div>
              </el-form-item>
            </div>
          </div>
        </el-form-item>

        <el-form-item label="" prop="notification_methods">
          <template #label>{{ $t('alertRules.form.notificationMethods') }}</template>
          <el-checkbox-group v-model="editingRule.notification_methods">
            <el-checkbox 
              v-for="method in notificationMethods" 
              :key="method.value" 
              :label="method.value"
            >
              {{ method.label }}
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item label="" prop="recipients">
          <template #label>{{ $t('alertRules.form.recipients') }}</template>
          <el-input
            v-model="editingRule.recipients"
            type="textarea"
            :rows="2"
            placeholder="{{ $t('alertRules.form.recipientsPlaceholder') }}"
          />
          <div class="recipients-help">
            {{ $t('alertRules.form.recipientsHelp') }}
          </div>
        </el-form-item>

        <el-form-item label="" prop="throttling_minutes">
          <template #label>{{ $t('alertRules.form.throttling') }}</template>
          <el-input-number
            v-model="editingRule.throttling_minutes"
            :min="0"
            :max="1440"
            :step="5"
            size="large"
          >
          </el-input-number>
          <span class="config-unit">{{ $t('alertRules.form.minutes') }}</span>
          <div class="throttling-help">
            {{ $t('alertRules.form.throttlingHelp') }}
          </div>
        </el-form-item>

        <el-form-item label="" prop="is_enabled">
          <template #label>{{ $t('alertRules.form.enabled') }}</template>
          <el-switch
            v-model="editingRule.is_enabled"
            active-color="#67c23a"
            inactive-color="#dcdfe6"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showRuleDialog = false">{{ $t('common.cancel') }}</el-button>
          <el-button type="primary" @click="submitRule">
            {{ $t('common.submit') }}
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 规则详情对话框 -->
    <el-dialog
      :title="$t('alertRules.detailDialog.title')"
      :visible.sync="showDetailDialog"
      width="60%"
      :close-on-click-modal="false"
    >
      <el-descriptions :column="1" border>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.id') }}</template>
          {{ ruleDetail.id }}
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.name') }}</template>
          {{ ruleDetail.name }}
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.description') }}</template>
          <div class="detail-description">{{ ruleDetail.description }}</div>
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.type') }}</template>
          <el-tag type="info">
            {{ getRuleTypeLabel(ruleDetail.rule_type) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.level') }}</template>
          <el-tag :type="getRuleLevelType(ruleDetail.level)">
            {{ $t(`alertRules.level.${ruleDetail.level}`) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.configuration') }}</template>
          <div class="config-detail">
            <pre>{{ JSON.stringify(ruleDetail.config, null, 2) }}</pre>
          </div>
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.notificationMethods') }}</template>
          <div>
            <el-tag 
              v-for="method in ruleDetail.notification_methods" 
              :key="method" 
              type="primary" 
              size="small"
              style="margin-right: 8px; margin-bottom: 8px;"
            >
              {{ getNotificationMethodLabel(method) }}
            </el-tag>
          </div>
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.recipients') }}</template>
          <div class="detail-recipients">{{ ruleDetail.recipients || '-' }}</div>
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.throttling') }}</template>
          {{ ruleDetail.throttling_minutes }} {{ $t('alertRules.form.minutes') }}
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.enabled') }}</template>
          <el-tag :type="ruleDetail.is_enabled ? 'success' : 'info'">
            {{ ruleDetail.is_enabled ? $t('alertRules.status.ENABLED') : $t('alertRules.status.DISABLED') }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.createdAt') }}</template>
          {{ formatDateTime(ruleDetail.created_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="">
          <template #label>{{ $t('alertRules.detail.updatedAt') }}</template>
          {{ formatDateTime(ruleDetail.updated_at) }}
        </el-descriptions-item>
      </el-descriptions>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showDetailDialog = false">{{ $t('common.close') }}</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 通知设置对话框 -->
    <el-dialog
      :title="$t('alertRules.notificationSettings.title')"
      :visible.sync="showNotificationDialog"
      width="70%"
      :close-on-click-modal="false"
    >
      <el-form
        ref="notificationForm"
        :model="notificationSettings"
        :rules="notificationFormRules"
        label-width="150px"
      >
        <!-- 邮件设置 -->
        <el-collapse v-model="notificationCollapse">
          <el-collapse-item title="Email 设置" name="email">
            <el-form-item label="" prop="email.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.enabled') }}</template>
              <el-switch
                v-model="notificationSettings.email.enabled"
                active-color="#67c23a"
                inactive-color="#dcdfe6"
              />
            </el-form-item>
            <el-form-item label="" prop="email.smtp_server" v-if="notificationSettings.email.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.smtpServer') }}</template>
              <el-input v-model="notificationSettings.email.smtp_server" />
            </el-form-item>
            <el-form-item label="" prop="email.smtp_port" v-if="notificationSettings.email.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.smtpPort') }}</template>
              <el-input-number v-model="notificationSettings.email.smtp_port" :min="1" :max="65535" />
            </el-form-item>
            <el-form-item label="" prop="email.use_ssl" v-if="notificationSettings.email.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.useSSL') }}</template>
              <el-switch
                v-model="notificationSettings.email.use_ssl"
                active-color="#67c23a"
                inactive-color="#dcdfe6"
              />
            </el-form-item>
            <el-form-item label="" prop="email.username" v-if="notificationSettings.email.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.username') }}</template>
              <el-input v-model="notificationSettings.email.username" />
            </el-form-item>
            <el-form-item label="" prop="email.password" v-if="notificationSettings.email.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.password') }}</template>
              <el-input v-model="notificationSettings.email.password" type="password" show-password />
            </el-form-item>
            <el-form-item label="" prop="email.from_address" v-if="notificationSettings.email.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.fromAddress') }}</template>
              <el-input v-model="notificationSettings.email.from_address" />
            </el-form-item>
          </el-collapse-item>

          <!-- SMS 设置 -->
          <el-collapse-item title="SMS 设置" name="sms">
            <el-form-item label="" prop="sms.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.enabled') }}</template>
              <el-switch
                v-model="notificationSettings.sms.enabled"
                active-color="#67c23a"
                inactive-color="#dcdfe6"
              />
            </el-form-item>
            <el-form-item label="" prop="sms.api_key" v-if="notificationSettings.sms.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.apiKey') }}</template>
              <el-input v-model="notificationSettings.sms.api_key" type="password" show-password />
            </el-form-item>
            <el-form-item label="" prop="sms.api_secret" v-if="notificationSettings.sms.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.apiSecret') }}</template>
              <el-input v-model="notificationSettings.sms.api_secret" type="password" show-password />
            </el-form-item>
            <el-form-item label="" prop="sms.template_id" v-if="notificationSettings.sms.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.templateId') }}</template>
              <el-input v-model="notificationSettings.sms.template_id" />
            </el-form-item>
          </el-collapse-item>

          <!-- Webhook 设置 -->
          <el-collapse-item title="Webhook 设置" name="webhook">
            <el-form-item label="" prop="webhook.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.enabled') }}</template>
              <el-switch
                v-model="notificationSettings.webhook.enabled"
                active-color="#67c23a"
                inactive-color="#dcdfe6"
              />
            </el-form-item>
            <el-form-item label="" prop="webhook.url" v-if="notificationSettings.webhook.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.webhookUrl') }}</template>
              <el-input v-model="notificationSettings.webhook.url" />
            </el-form-item>
            <el-form-item label="" prop="webhook.secret" v-if="notificationSettings.webhook.enabled">
              <template #label>{{ $t('alertRules.notificationSettings.webhookSecret') }}</template>
              <el-input v-model="notificationSettings.webhook.secret" type="password" show-password />
            </el-form-item>
          </el-collapse-item>
        </el-collapse>
      </el-form>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showNotificationDialog = false">{{ $t('common.cancel') }}</el-button>
          <el-button type="primary" @click="saveNotificationSettings">
            {{ $t('common.save') }}
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script>
export default {
  name: 'AlertRules',
  data() {
    return {
      loading: false,
      rules: [],
      searchQuery: '',
      ruleLevel: '',
      ruleStatus: '',
      ruleType: '',
      currentPage: 1,
      pageSize: 10,
      selectedRules: [],
      showRuleDialog: false,
      showDetailDialog: false,
      showNotificationDialog: false,
      editingRule: {
        id: null,
        name: '',
        description: '',
        rule_type: 'TASK_RUNTIME',
        level: 'MEDIUM',
        config: {},
        notification_methods: ['EMAIL'],
        recipients: 'admin@example.com',
        throttling_minutes: 30,
        is_enabled: true
      },
      ruleDetail: {},
      notificationSettings: {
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
      },
      notificationCollapse: ['email'],
      ruleTypes: [
        { value: 'TASK_RUNTIME', label: this.$t('alertRules.types.taskRuntime') },
        { value: 'TASK_FAILURE', label: this.$t('alertRules.types.taskFailure') },
        { value: 'SYSTEM_RESOURCE', label: this.$t('alertRules.types.systemResource') },
        { value: 'CUSTOM_EXPRESSION', label: this.$t('alertRules.types.customExpression') }
      ],
      notificationMethods: [
        { value: 'EMAIL', label: this.$t('alertRules.notificationMethods.EMAIL') },
        { value: 'SMS', label: this.$t('alertRules.notificationMethods.SMS') },
        { value: 'WEBHOOK', label: this.$t('alertRules.notificationMethods.WEBHOOK') },
        { value: 'WECHAT', label: this.$t('alertRules.notificationMethods.WECHAT') }
      ],
      ruleFormRules: {
        name: [
          { required: true, message: this.$t('alertRules.form.errors.nameRequired'), trigger: 'blur' },
          { max: 100, message: this.$t('alertRules.form.errors.nameTooLong'), trigger: 'blur' }
        ],
        rule_type: [
          { required: true, message: this.$t('alertRules.form.errors.typeRequired'), trigger: 'change' }
        ],
        level: [
          { required: true, message: this.$t('alertRules.form.errors.levelRequired'), trigger: 'change' }
        ],
        notification_methods: [
          { required: true, message: this.$t('alertRules.form.errors.methodsRequired'), trigger: 'change' }
        ],
        recipients: [
          { required: true, message: this.$t('alertRules.form.errors.recipientsRequired'), trigger: 'blur' }
        ]
      },
      notificationFormRules: {
        'email.smtp_server': [
          { required: true, message: this.$t('alertRules.form.errors.smtpServerRequired'), trigger: 'blur' }
        ],
        'email.smtp_port': [
          { required: true, message: this.$t('alertRules.form.errors.smtpPortRequired'), trigger: 'blur' }
        ],
        'email.username': [
          { required: true, message: this.$t('alertRules.form.errors.usernameRequired'), trigger: 'blur' }
        ],
        'email.password': [
          { required: true, message: this.$t('alertRules.form.errors.passwordRequired'), trigger: 'blur' }
        ],
        'email.from_address': [
          { required: true, message: this.$t('alertRules.form.errors.fromAddressRequired'), trigger: 'blur' },
          { type: 'email', message: this.$t('alertRules.form.errors.invalidEmail'), trigger: 'blur' }
        ]
      }
    }
  },
  computed: {
    // 过滤后的规则列表
    filteredRules() {
      let filtered = [...this.rules]
      
      // 搜索过滤
      if (this.searchQuery) {
        const query = this.searchQuery.toLowerCase()
        filtered = filtered.filter(rule => 
          rule.name.toLowerCase().includes(query) ||
          rule.description.toLowerCase().includes(query) ||
          rule.id.toString().includes(query)
        )
      }
      
      // 级别过滤
      if (this.ruleLevel) {
        filtered = filtered.filter(rule => rule.level === this.ruleLevel)
      }
      
      // 状态过滤
      if (this.ruleStatus !== '') {
        filtered = filtered.filter(rule => rule.is_enabled === this.ruleStatus)
      }
      
      // 类型过滤
      if (this.ruleType) {
        filtered = filtered.filter(rule => rule.rule_type === this.ruleType)
      }
      
      return filtered
    },
    
    // 分页后的规则列表
    paginatedRules() {
      const total = this.filteredRules.length
      const startIndex = (this.currentPage - 1) * this.pageSize
      const endIndex = startIndex + this.pageSize
      const items = this.filteredRules.slice(startIndex, endIndex)
      
      return { total, items }
    }
  },
  created() {
    this.fetchRules()
  },
  methods: {
    // 获取规则列表
    async fetchRules() {
      this.loading = true
      try {
        // 在实际项目中，这里应该调用API获取规则数据
        // 这里使用模拟数据
        const response = await this.$store.dispatch('alert/fetchAlertRules')
        this.rules = response || []
      } catch (error) {
        this.$message.error(this.$t('common.error.fetchFailed'))
        console.error('Failed to fetch alert rules:', error)
      } finally {
        this.loading = false
      }
    },
    
    // 搜索处理
    handleSearch() {
      this.currentPage = 1
    },
    
    // 筛选处理
    handleFilter() {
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
    
    // 选择规则
    handleSelectionChange(selection) {
      this.selectedRules = selection
    },
    
    // 显示创建对话框
    showCreateDialog() {
      this.editingRule = {
        id: null,
        name: '',
        description: '',
        rule_type: 'TASK_RUNTIME',
        level: 'MEDIUM',
        config: this.getDefaultConfig('TASK_RUNTIME'),
        notification_methods: ['EMAIL'],
        recipients: 'admin@example.com',
        throttling_minutes: 30,
        is_enabled: true
      }
      this.showRuleDialog = true
    },
    
    // 显示编辑对话框
    showEditDialog(rule) {
      this.editingRule = { ...rule }
      // 确保config是对象
      if (!this.editingRule.config) {
        this.editingRule.config = this.getDefaultConfig(this.editingRule.rule_type)
      }
      this.showRuleDialog = true
    },
    
    // 显示规则详情
    showRuleDetails(rule) {
      this.ruleDetail = { ...rule }
      this.showDetailDialog = true
    },
    
    // 显示通知设置
    showNotificationSettings() {
      this.fetchNotificationSettings()
      this.showNotificationDialog = true
    },
    
    // 提交规则
    async submitRule() {
      this.$refs.ruleForm.validate(async (valid) => {
        if (valid) {
          try {
            let response
            if (this.editingRule.id) {
              // 更新规则
              response = await this.$store.dispatch('alert/updateAlertRule', this.editingRule)
              this.$message.success(this.$t('alertRules.messages.updateSuccess'))
            } else {
              // 创建规则
              response = await this.$store.dispatch('alert/createAlertRule', this.editingRule)
              this.$message.success(this.$t('alertRules.messages.createSuccess'))
            }
            
            // 重新获取规则列表
            this.fetchRules()
            this.showRuleDialog = false
          } catch (error) {
            this.$message.error(this.$t('common.error.operationFailed'))
            console.error('Failed to submit rule:', error)
          }
        }
      })
    },
    
    // 删除规则
    deleteRule(rule) {
      this.$confirm(
        this.$t('alertRules.confirm.delete'),
        this.$t('common.confirm'),
        {
          confirmButtonText: this.$t('common.confirm'),
          cancelButtonText: this.$t('common.cancel'),
          type: 'warning'
        }
      ).then(async () => {
        try {
          await this.$store.dispatch('alert/deleteAlertRule', rule.id)
          this.$message.success(this.$t('alertRules.messages.deleteSuccess'))
          // 重新获取规则列表
          this.fetchRules()
        } catch (error) {
          this.$message.error(this.$t('common.error.operationFailed'))
          console.error('Failed to delete rule:', error)
        }
      }).catch(() => {
        // 取消操作
      })
    },
    
    // 切换规则状态
    async toggleRuleStatus(rule) {
      try {
        await this.$store.dispatch('alert/updateAlertRuleStatus', {
          id: rule.id,
          is_enabled: rule.is_enabled
        })
        this.$message.success(
          rule.is_enabled 
            ? this.$t('alertRules.messages.enabledSuccess') 
            : this.$t('alertRules.messages.disabledSuccess')
        )
      } catch (error) {
        // 恢复原来的状态
        rule.is_enabled = !rule.is_enabled
        this.$message.error(this.$t('common.error.operationFailed'))
        console.error('Failed to toggle rule status:', error)
      }
    },
    
    // 测试规则
    async testRule(rule) {
      try {
        const result = await this.$store.dispatch('alert/testAlertRule', rule.id)
        this.$message.success(this.$t('alertRules.messages.testSuccess'))
        
        // 显示测试结果
        this.$notify({
          title: this.$t('alertRules.testResult.title'),
          message: result.message || this.$t('alertRules.testResult.success'),
          type: 'success',
          duration: 5000
        })
      } catch (error) {
        this.$message.error(this.$t('alertRules.messages.testFailed'))
        console.error('Failed to test rule:', error)
      }
    },
    
    // 保存通知设置
    async saveNotificationSettings() {
      this.$refs.notificationForm.validate(async (valid) => {
        if (valid) {
          try {
            await this.$store.dispatch('alert/updateNotificationSettings', this.notificationSettings)
            this.$message.success(this.$t('alertRules.messages.settingsSaved'))
            this.showNotificationDialog = false
          } catch (error) {
            this.$message.error(this.$t('common.error.operationFailed'))
            console.error('Failed to save notification settings:', error)
          }
        }
      })
    },
    
    // 获取通知设置
    async fetchNotificationSettings() {
      try {
        const settings = await this.$store.dispatch('alert/fetchNotificationSettings')
        if (settings) {
          this.notificationSettings = settings
        }
      } catch (error) {
        console.error('Failed to fetch notification settings:', error)
      }
    },
    
    // 规则类型变化处理
    handleRuleTypeChange() {
      this.editingRule.config = this.getDefaultConfig(this.editingRule.rule_type)
    },
    
    // 获取默认配置
    getDefaultConfig(ruleType) {
      switch (ruleType) {
        case 'TASK_RUNTIME':
          return { max_runtime_hours: 4 }
        case 'TASK_FAILURE':
          return { failure_threshold: 3, time_window_minutes: 60 }
        case 'SYSTEM_RESOURCE':
          return { resource_type: 'CPU', threshold_percent: 90, duration_minutes: 10 }
        case 'CUSTOM_EXPRESSION':
          return { expression: '' }
        default:
          return {}
      }
    },
    
    // 返回上一页
    handleBack() {
      this.$router.back()
    },
    
    // 辅助方法
    getRuleLevelType(level) {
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
    
    getRuleTypeLabel(ruleType) {
      const type = this.ruleTypes.find(t => t.value === ruleType)
      return type ? type.label : ruleType
    },
    
    getNotificationMethodLabel(method) {
      const methodObj = this.notificationMethods.find(m => m.value === method)
      return methodObj ? methodObj.label : method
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
.alert-rules-container {
  padding: 20px;
}

.alert-rules-card {
  margin-top: 20px;
}

.action-bar {
  margin-bottom: 20px;
}

.search-filter-section {
  margin-bottom: 20px;
}

.rules-table-section {
  margin-bottom: 20px;
}

.rule-name {
  display: flex;
  align-items: center;
}

.rule-level-tag {
  margin-right: 8px;
}

.name-text {
  font-weight: 500;
}

.rule-description {
  color: #606266;
  line-height: 1.5;
}

.pagination-section {
  text-align: right;
}

.rule-config-section {
  background-color: #f5f7fa;
  padding: 15px;
  border-radius: 4px;
}

.config-item {
  margin-bottom: 15px;
}

.config-unit {
  margin-left: 10px;
  color: #606266;
}

.expression-help,
.recipients-help,
.throttling-help {
  margin-top: 5px;
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
}

.detail-description,
.detail-recipients {
  line-height: 1.6;
}

.config-detail pre {
  background-color: #f5f7fa;
  padding: 10px;
  border-radius: 4px;
  overflow-x: auto;
  font-size: 12px;
}

.el-collapse-item__header {
  font-weight: 500;
}
</style>