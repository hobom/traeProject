<template>
  <div class="user-management">
    <el-page-header :title="'用户管理'" :subtitle="'管理系统用户和权限'" />
    
    <!-- 操作栏 -->
    <el-card class="mb-4">
      <el-row :gutter="20" class="align-items-center">
        <el-col :xs="24" :sm="24" :md="8" :lg="8" :xl="8">
          <el-input
            v-model="searchQuery"
            placeholder="搜索用户名或邮箱"
            prefix-icon="el-icon-search"
            clearable
          />
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="roleFilter" placeholder="按角色筛选" clearable>
            <el-option label="超级管理员" value="super_admin" />
            <el-option label="管理员" value="admin" />
            <el-option label="操作员" value="operator" />
            <el-option label="查看者" value="viewer" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="5" :xl="5">
          <el-select v-model="statusFilter" placeholder="按状态筛选" clearable>
            <el-option label="活跃" value="active" />
            <el-option label="禁用" value="inactive" />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="24" :md="4" :lg="6" :xl="6" class="text-right">
          <el-button type="primary" @click="showAddUserDialog">
            <i class="el-icon-plus"></i> 添加用户
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 用户列表 -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>用户列表</span>
          <div class="header-actions">
            <el-button 
              size="small" 
              type="primary" 
              @click="exportUsers" 
              :disabled="filteredUsers.length === 0"
            >
              <i class="el-icon-download"></i> 导出
            </el-button>
            <el-button 
              size="small" 
              type="danger" 
              @click="batchDelete" 
              :disabled="selectedUsers.length === 0"
            >
              <i class="el-icon-delete"></i> 批量删除
            </el-button>
          </div>
        </div>
      </template>
      
      <el-table
        v-loading="loading"
        :data="paginatedUsers"
        style="width: 100%"
        border
        @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" width="55" />
        <el-table-column prop="id" label="用户ID" width="80" align="center" />
        <el-table-column prop="username" label="用户名" width="120" align="center" />
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column prop="role" label="角色" width="120" align="center">
          <template #default="scope">
            <el-tag v-if="scope.row.role === 'super_admin'" type="danger">超级管理员</el-tag>
            <el-tag v-else-if="scope.row.role === 'admin'" type="primary">管理员</el-tag>
            <el-tag v-else-if="scope.row.role === 'operator'" type="info">操作员</el-tag>
            <el-tag v-else type="success">查看者</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="scope">
            <el-tag :type="scope.row.status === 'active' ? 'success' : 'danger'">
              {{ scope.row.status === 'active' ? '活跃' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" align="center">
          <template #default="scope">
            {{ formatDateTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="last_login" label="最后登录时间" width="180" align="center">
          <template #default="scope">
            {{ scope.row.last_login ? formatDateTime(scope.row.last_login) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="280" fixed="right" align="center">
          <template #default="scope">
            <el-button size="small" @click="showEditUserDialog(scope.row)">编辑</el-button>
            <el-button 
              size="small" 
              @click="toggleUserStatus(scope.row)" 
              :type="scope.row.status === 'active' ? 'danger' : 'success'"
            >
              {{ scope.row.status === 'active' ? '禁用' : '启用' }}
            </el-button>
            <el-button 
              size="small" 
              @click="manageApiKeys(scope.row)"
              type="warning"
            >
              API密钥
            </el-button>
            <el-button 
              v-if="!isCurrentUser(scope.row.id)" 
              size="small" 
              @click="deleteUser(scope.row)" 
              type="text" 
              style="color: #f56c6c"
            >
              删除
            </el-button>
            <el-button 
              v-else 
              size="small" 
              disabled 
              type="text"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-container">
        <el-pagination
          background
          layout="prev, pager, next, jumper, total"
          :total="filteredUsers.length"
          :page-size="pageSize"
          v-model="currentPage"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 添加用户对话框 -->
    <el-dialog
      v-model="addDialogVisible"
      title="添加用户"
      width="600px"
      :close-on-click-modal="false"
    >
      <el-form :model="addUserForm" :rules="addUserRules" ref="addUserFormRef" label-width="100px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="addUserForm.username" placeholder="请输入用户名" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="addUserForm.email" placeholder="请输入邮箱" type="email" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input v-model="addUserForm.password" placeholder="请输入密码" type="password" show-password />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="addUserForm.confirmPassword" placeholder="请确认密码" type="password" show-password />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="addUserForm.role" placeholder="请选择角色">
            <el-option label="超级管理员" value="super_admin" />
            <el-option label="管理员" value="admin" />
            <el-option label="操作员" value="operator" />
            <el-option label="查看者" value="viewer" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-switch v-model="addUserForm.status" active-value="active" inactive-value="inactive" />
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="addDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitAddUser">确定</el-button>
      </div>
    </el-dialog>

    <!-- 编辑用户对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      title="编辑用户"
      width="600px"
      :close-on-click-modal="false"
    >
      <el-form :model="editUserForm" :rules="editUserRules" ref="editUserFormRef" label-width="100px">
        <el-form-item label="用户名">
          <el-input v-model="editUserForm.username" disabled />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="editUserForm.email" placeholder="请输入邮箱" type="email" />
        </el-form-item>
        <el-form-item label="新密码" prop="password">
          <el-input v-model="editUserForm.password" placeholder="不修改请留空" type="password" show-password />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="editUserForm.confirmPassword" placeholder="不修改请留空" type="password" show-password />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="editUserForm.role" placeholder="请选择角色">
            <el-option label="超级管理员" value="super_admin" />
            <el-option label="管理员" value="admin" />
            <el-option label="操作员" value="operator" />
            <el-option label="查看者" value="viewer" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-switch 
            v-model="editUserForm.status" 
            active-value="active" 
            inactive-value="inactive" 
            :disabled="isCurrentUser(editUserForm.id)"
          />
          <span v-if="isCurrentUser(editUserForm.id)" class="status-tip">当前用户状态不可修改</span>
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEditUser">确定</el-button>
      </div>
    </el-dialog>
    <!-- API密钥管理对话框 -->
    <el-dialog
      v-model="apiKeysDialogVisible"
      title="API密钥管理"
      width="700px"
      :close-on-click-modal="false"
    >
      <div class="api-keys-header">
        <el-button type="primary" @click="showCreateApiKeyDialog">
          <i class="el-icon-plus"></i> 创建API密钥
        </el-button>
      </div>
      
      <el-table
        v-loading="loadingApiKeys"
        :data="apiKeys"
        style="width: 100%"
        border
      >
        <el-table-column prop="id" label="ID" width="80" align="center" />
        <el-table-column prop="name" label="密钥名称" width="180" />
        <el-table-column prop="key" label="API密钥" min-width="300">
          <template #default="scope">
            <el-input
              v-model="scope.row.key"
              readonly
              show-password
              style="width: 100%;"
            />
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" align="center">
          <template #default="scope">
            {{ formatDateTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="last_used" label="最后使用" width="180" align="center">
          <template #default="scope">
            {{ scope.row.last_used ? formatDateTime(scope.row.last_used) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right" align="center">
          <template #default="scope">
            <el-button 
              size="small" 
              @click="deleteApiKey(scope.row)" 
              type="danger"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      
      <div slot="footer" class="dialog-footer">
        <el-button @click="apiKeysDialogVisible = false">关闭</el-button>
      </div>
    </el-dialog>
    
    <!-- 创建API密钥对话框 -->
    <el-dialog
      v-model="createApiKeyDialogVisible"
      title="创建API密钥"
      width="500px"
      :close-on-click-modal="false"
    >
      <el-form :model="apiKeyForm" :rules="apiKeyRules" ref="apiKeyFormRef" label-width="100px">
        <el-form-item label="密钥名称" prop="name">
          <el-input v-model="apiKeyForm.name" placeholder="请输入密钥名称" />
        </el-form-item>
      </el-form>
      <div slot="footer" class="dialog-footer">
        <el-button @click="createApiKeyDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCreateApiKey">确定</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script>
import { mapActions, mapState } from 'vuex';

export default {
  name: 'UserManagement',
  data() {
    return {
      loading: false,
      searchQuery: '',
      roleFilter: '',
      statusFilter: '',
      currentPage: 1,
      pageSize: 10,
      selectedUsers: [],
      addDialogVisible: false,
      editDialogVisible: false,
      addUserForm: {
        username: '',
        email: '',
        password: '',
        confirmPassword: '',
        role: 'viewer',
        status: 'active'
      },
      editUserForm: {
        id: '',
        username: '',
        email: '',
        password: '',
        confirmPassword: '',
        role: 'viewer',
        status: 'active'
      },
      // API密钥相关
      apiKeysDialogVisible: false,
      createApiKeyDialogVisible: false,
      loadingApiKeys: false,
      currentUserId: null,
      apiKeys: [],
      apiKeyForm: {
        name: ''
      },
      apiKeyRules: {
        name: [
          { required: true, message: '请输入密钥名称', trigger: 'blur' },
          { min: 1, max: 50, message: '密钥名称长度在 1 到 50 个字符', trigger: 'blur' }
        ]
      },
      addUserRules: {
        username: [
          { required: true, message: '请输入用户名', trigger: 'blur' },
          { min: 3, max: 20, message: '用户名长度在 3 到 20 个字符', trigger: 'blur' },
          { validator: this.validateUsername, trigger: 'blur' }
        ],
        email: [
          { required: true, message: '请输入邮箱', trigger: 'blur' },
          { type: 'email', message: '邮箱格式不正确', trigger: 'blur' },
          { validator: this.validateEmail, trigger: 'blur' }
        ],
        password: [
          { required: true, message: '请输入密码', trigger: 'blur' },
          { min: 6, message: '密码长度不能少于 6 个字符', trigger: 'blur' }
        ],
        confirmPassword: [
          { required: true, message: '请确认密码', trigger: 'blur' },
          { validator: this.validateConfirmPassword, trigger: 'blur' }
        ]
      },
      editUserRules: {
        email: [
          { required: true, message: '请输入邮箱', trigger: 'blur' },
          { type: 'email', message: '邮箱格式不正确', trigger: 'blur' },
          { validator: this.validateEmailEdit, trigger: 'blur' }
        ],
        password: [
          { min: 6, message: '密码长度不能少于 6 个字符', trigger: 'blur' }
        ],
        confirmPassword: [
          { validator: this.validateConfirmPasswordEdit, trigger: 'blur' }
        ]
      }
    };
  },
  computed: {
    ...mapState(['users', 'user']),
    filteredUsers() {
      return this.users.filter(user => {
        const matchesSearch = user.username.toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                           user.email.toLowerCase().includes(this.searchQuery.toLowerCase());
        const matchesRole = !this.roleFilter || user.role === this.roleFilter;
        const matchesStatus = !this.statusFilter || user.status === this.statusFilter;
        
        return matchesSearch && matchesRole && matchesStatus;
      });
    },
    paginatedUsers() {
      const startIndex = (this.currentPage - 1) * this.pageSize;
      const endIndex = startIndex + this.pageSize;
      return this.filteredUsers.slice(startIndex, endIndex);
    }
  },
  created() {
    this.loadUsers();
  },
  methods: {
    ...mapActions(['fetchUsers', 'createUser', 'updateUser', 'deleteUserAPI', 'toggleUserStatusAPI', 'fetchApiKeys', 'createApiKey', 'deleteApiKey']),
    
    // 加载用户数据
    async loadUsers() {
      this.loading = true;
      try {
        await this.fetchUsers();
      } catch (error) {
        this.$message.error('加载用户列表失败');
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
    
    // 检查是否是当前用户
    isCurrentUser(userId) {
      return this.user && this.user.id === userId;
    },
    
    // 处理选择变化
    handleSelectionChange(selection) {
      this.selectedUsers = selection;
    },
    
    // 处理分页变化
    handleCurrentChange(val) {
      this.currentPage = val;
    },
    
    // 显示添加用户对话框
    showAddUserDialog() {
      this.addUserForm = {
        username: '',
        email: '',
        password: '',
        confirmPassword: '',
        role: 'user',
        status: 'active'
      };
      this.$refs.addUserFormRef && this.$refs.addUserFormRef.resetFields();
      this.addDialogVisible = true;
    },
    
    // 显示编辑用户对话框
    showEditUserDialog(user) {
      this.editUserForm = {
        id: user.id,
        username: user.username,
        email: user.email,
        password: '',
        confirmPassword: '',
        role: user.role,
        status: user.status
      };
      this.$refs.editUserFormRef && this.$refs.editUserFormRef.resetFields();
      this.editDialogVisible = true;
    },
    
    // 验证用户名（添加时）
    validateUsername(rule, value, callback) {
      const existingUser = this.users.find(user => user.username === value);
      if (existingUser) {
        callback(new Error('用户名已存在'));
      } else {
        callback();
      }
    },
    
    // 验证邮箱（添加时）
    validateEmail(rule, value, callback) {
      const existingUser = this.users.find(user => user.email === value);
      if (existingUser) {
        callback(new Error('邮箱已存在'));
      } else {
        callback();
      }
    },
    
    // 验证邮箱（编辑时）
    validateEmailEdit(rule, value, callback) {
      const existingUser = this.users.find(user => 
        user.email === value && user.id !== this.editUserForm.id
      );
      if (existingUser) {
        callback(new Error('邮箱已存在'));
      } else {
        callback();
      }
    },
    
    // 验证确认密码（添加时）
    validateConfirmPassword(rule, value, callback) {
      if (value !== this.addUserForm.password) {
        callback(new Error('两次输入的密码不一致'));
      } else {
        callback();
      }
    },
    
    // 验证确认密码（编辑时）
    validateConfirmPasswordEdit(rule, value, callback) {
      if (this.editUserForm.password && value !== this.editUserForm.password) {
        callback(new Error('两次输入的密码不一致'));
      } else {
        callback();
      }
    },
    
    // 提交添加用户
    async submitAddUser() {
      this.$refs.addUserFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            await this.createUser({
              username: this.addUserForm.username,
              email: this.addUserForm.email,
              password: this.addUserForm.password,
              role: this.addUserForm.role,
              status: this.addUserForm.status
            });
            this.$message.success('添加用户成功');
            this.addDialogVisible = false;
            this.loadUsers();
          } catch (error) {
            this.$message.error('添加用户失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 提交编辑用户
    async submitEditUser() {
      this.$refs.editUserFormRef.validate(async (valid) => {
        if (valid) {
          this.loading = true;
          try {
            const updateData = {
              id: this.editUserForm.id,
              email: this.editUserForm.email,
              role: this.editUserForm.role,
              status: this.editUserForm.status
            };
            
            // 如果填写了密码，则更新密码
            if (this.editUserForm.password) {
              updateData.password = this.editUserForm.password;
            }
            
            await this.updateUser(updateData);
            this.$message.success('更新用户成功');
            this.editDialogVisible = false;
            this.loadUsers();
          } catch (error) {
            this.$message.error('更新用户失败');
          } finally {
            this.loading = false;
          }
        }
      });
    },
    
    // 切换用户状态
    async toggleUserStatus(user) {
      if (this.isCurrentUser(user.id)) {
        this.$message.warning('不能修改当前用户的状态');
        return;
      }
      
      const newStatus = user.status === 'active' ? 'inactive' : 'active';
      const actionText = newStatus === 'active' ? '启用' : '禁用';
      
      this.$confirm(`确定要${actionText}用户「${user.username}」吗？`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: newStatus === 'active' ? 'success' : 'warning'
      }).then(async () => {
        this.loading = true;
        try {
          await this.toggleUserStatusAPI({
            id: user.id,
            status: newStatus
          });
          this.$message.success(`${actionText}成功`);
          this.loadUsers();
        } catch (error) {
          this.$message.error(`${actionText}失败`);
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 删除用户
    async deleteUser(user) {
      if (this.isCurrentUser(user.id)) {
        this.$message.warning('不能删除当前用户');
        return;
      }
      
      this.$confirm(`确定要删除用户「${user.username}」吗？此操作不可恢复。`, '警告', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      }).then(async () => {
        this.loading = true;
        try {
          await this.deleteUserAPI(user.id);
          this.$message.success('删除成功');
          this.loadUsers();
        } catch (error) {
          this.$message.error('删除失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 批量删除
    async batchDelete() {
      if (this.selectedUsers.length === 0) {
        this.$message.warning('请选择要删除的用户');
        return;
      }
      
      // 检查是否包含当前用户
      const currentUser = this.selectedUsers.find(user => this.isCurrentUser(user.id));
      if (currentUser) {
        this.$message.warning('不能删除当前用户');
        return;
      }
      
      this.$confirm(`确定要删除选中的 ${this.selectedUsers.length} 个用户吗？此操作不可恢复。`, '警告', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      }).then(async () => {
        this.loading = true;
        try {
          // 实际应用中，应该调用批量删除API
          // 这里模拟逐个删除
          for (const user of this.selectedUsers) {
            await this.deleteUserAPI(user.id);
          }
          this.$message.success('批量删除成功');
          this.loadUsers();
          this.selectedUsers = [];
        } catch (error) {
          this.$message.error('批量删除失败');
        } finally {
          this.loading = false;
        }
      }).catch(() => {});
    },
    
    // 管理API密钥
    manageApiKeys(user) {
      this.currentUserId = user.id;
      this.apiKeysDialogVisible = true;
      this.fetchUserApiKeys();
    },
    
    // 获取用户API密钥
    async fetchUserApiKeys() {
      this.loadingApiKeys = true;
      try {
        this.apiKeys = await this.fetchApiKeys(this.currentUserId);
      } catch (error) {
        this.$message.error('加载API密钥失败');
      } finally {
        this.loadingApiKeys = false;
      }
    },
    
    // 显示创建API密钥对话框
    showCreateApiKeyDialog() {
      this.apiKeyForm = { name: '' };
      this.$refs.apiKeyFormRef && this.$refs.apiKeyFormRef.resetFields();
      this.createApiKeyDialogVisible = true;
    },
    
    // 提交创建API密钥
    async submitCreateApiKey() {
      this.$refs.apiKeyFormRef.validate(async (valid) => {
        if (valid) {
          this.loadingApiKeys = true;
          try {
            await this.createApiKey({
              user_id: this.currentUserId,
              name: this.apiKeyForm.name
            });
            this.$message.success('创建API密钥成功');
            this.createApiKeyDialogVisible = false;
            this.fetchUserApiKeys();
          } catch (error) {
            this.$message.error('创建API密钥失败');
          } finally {
            this.loadingApiKeys = false;
          }
        }
      });
    },
    
    // 删除API密钥
    async deleteApiKey(apiKey) {
      this.$confirm(`确定要删除API密钥「${apiKey.name}」吗？`, '警告', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }).then(async () => {
        this.loadingApiKeys = true;
        try {
          await this.deleteApiKey(apiKey.id);
          this.$message.success('删除API密钥成功');
          this.fetchUserApiKeys();
        } catch (error) {
          this.$message.error('删除API密钥失败');
        } finally {
          this.loadingApiKeys = false;
        }
      }).catch(() => {});
    },
    
    // 导出用户数据
    exportUsers() {
      // 这里实现简单的导出功能，实际项目中可能需要更复杂的处理
      const getRoleLabel = (role) => {
        const roles = {
          super_admin: '超级管理员',
          admin: '管理员',
          operator: '操作员',
          viewer: '查看者'
        };
        return roles[role] || role;
      };
      
      const csvContent = [
        ['用户ID', '用户名', '邮箱', '角色', '状态', '创建时间', '最后登录时间'],
        ...this.filteredUsers.map(user => [
          user.id,
          user.username,
          user.email,
          getRoleLabel(user.role),
          user.status === 'active' ? '活跃' : '禁用',
          user.created_at,
          user.last_login || ''
        ])
      ].map(row => row.join(',')).join('\n');
      
      const blob = new Blob([`\uFEFF${csvContent}`], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.setAttribute('href', url);
      link.setAttribute('download', `users_${new Date().toISOString().split('T')[0]}.csv`);
      link.style.visibility = 'hidden';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      
      this.$message.success('导出成功');
    }
  }
};
</script>

<style scoped>
.user-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.pagination-container {
  margin-top: 20px;
  text-align: right;
}

.status-tip {
  color: #909399;
  font-size: 12px;
  margin-left: 8px;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.api-keys-header {
  margin-bottom: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>